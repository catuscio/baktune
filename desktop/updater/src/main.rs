//! Runs out of the installed bundle. There is no caller-supplied destination,
//! download URL, verification key or installation command.
mod pairing;

use ed25519_dalek::{Signature, VerifyingKey};
use std::{
    env,
    ffi::CString,
    fs::{self, File},
    io::{self, BufRead, Read, Write},
    os::unix::{ffi::OsStrExt, fs::PermissionsExt, io::AsRawFd},
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::mpsc,
    thread,
    time::Duration,
};
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const ZIP: &str = "BakTune-preview-arm64.zip";
const LIMIT: u64 = 256 * 1024 * 1024;
fn check(ok: bool, why: &'static str) -> Result<()> {
    if !ok {
        return Err(why.into());
    }
    Ok(())
}
fn public_key() -> Result<VerifyingKey> {
    let hex = include_str!("../public.hex").trim();
    check(hex.len() == 64 && hex.is_ascii(), "key")?;
    let mut key = [0u8; 32];
    for (i, b) in key.iter_mut().enumerate() {
        *b = u8::from_str_radix(&hex[2 * i..2 * i + 2], 16)?;
    }
    Ok(VerifyingKey::from_bytes(&key)?)
}
fn verify(bytes: &[u8], sig: &[u8]) -> Result<()> {
    public_key()?.verify_strict(bytes, &Signature::from_slice(sig)?)?;
    Ok(())
}
fn build(tag: &str) -> Result<u32> {
    let digits = tag
        .strip_prefix("v0.1.0-preview.")
        .ok_or("unsupported channel")?;
    let n = digits.parse::<u32>()?;
    check(n > 0 && digits == n.to_string(), "invalid build")?;
    Ok(n)
}
fn download(url: &str, limit: u64) -> Result<Vec<u8>> {
    let mut proc = Command::new("/usr/bin/curl")
        .env_clear()
        .args([
            "--disable",
            "--fail",
            "--silent",
            "--location",
            "--proto",
            "=https",
            "--proto-redir",
            "=https",
            "--max-redirs",
            "4",
            "--connect-timeout",
            "15",
            "--max-time",
            "240",
            "--max-filesize",
            &limit.to_string(),
            url,
        ])
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .spawn()?;
    let mut data = Vec::new();
    let mut stream = proc.stdout.take().ok_or("missing output")?.take(limit + 1);
    let mut buf = [0; 65536];
    let read = (|| -> io::Result<()> {
        loop {
            let n = stream.read(&mut buf)?;
            if n == 0 {
                break;
            }
            data.extend_from_slice(&buf[..n]);
            if limit == LIMIT && data.len() / 524288 != (data.len() - n) / 524288 {
                writeln!(io::stdout(), "{}", data.len())?;
            }
        }
        Ok(())
    })();
    drop(stream);
    let success = proc.wait()?.success();
    read?;
    check(
        success && !data.is_empty() && data.len() as u64 <= limit,
        "download failed",
    )?;
    Ok(data)
}
fn field(app: &Path, name: &str) -> Result<String> {
    let out = Command::new("/usr/bin/plutil")
        .args(["-extract", name, "raw", "-o", "-"])
        .arg(app.join("Contents/Info.plist"))
        .output()?;
    check(out.status.success(), "plist")?;
    Ok(String::from_utf8(out.stdout)?.trim().to_owned())
}
fn bundle(app: &Path) -> Result<u32> {
    check(
        app.symlink_metadata()?.is_dir()
            && field(app, "CFBundleIdentifier")? == "com.catuscio.baktune"
            && field(app, "CFBundleExecutable")? == "BakTune"
            && field(app, "CFBundleShortVersionString")? == "0.1.0"
            && field(app, "BakTunePreview")? == "true",
        "wrong app",
    )?;
    check(
        Command::new("/usr/bin/codesign")
            .args(["--verify", "--strict", "--deep"])
            .arg(app)
            .status()?
            .success(),
        "bundle verification",
    )?;
    Ok(field(app, "CFBundleVersion")?.parse()?)
}
fn unpack(tmp: &Path, bytes: &[u8], sig: &[u8], target: u32) -> Result<PathBuf> {
    // The release signer validates the archive layout before signing.
    verify(bytes, sig)?;
    let archive = tmp.join(ZIP);
    File::create_new(&archive)?.write_all(bytes)?;
    check(
        Command::new("/usr/bin/ditto")
            .args(["-x", "-k"])
            .arg(&archive)
            .arg(tmp)
            .status()?
            .success(),
        "extraction",
    )?;
    let next = tmp.join("BakTune/BakTune.app");
    check(
        next.canonicalize()? == next && bundle(&next)? == target,
        "version mismatch",
    )?;
    Ok(next)
}
fn swap(a: &Path, b: &Path) -> Result<()> {
    let a = CString::new(a.as_os_str().as_bytes())?;
    let b = CString::new(b.as_os_str().as_bytes())?;
    // Both NUL-terminated paths remain live through the atomic APFS exchange.
    if unsafe { libc::renamex_np(a.as_ptr(), b.as_ptr(), libc::RENAME_SWAP) } != 0 {
        return Err(io::Error::last_os_error().into());
    }
    Ok(())
}
fn wait_ready(child: &mut Child) -> Result<()> {
    let output = child.stdout.take().ok_or("no startup pipe")?;
    let (tx, rx) = mpsc::channel();
    thread::spawn(move || {
        let mut line = String::new();
        let mut reader = io::BufReader::new(output);
        if reader.read_line(&mut line).is_ok() && line.trim() == "BAKTUNE_MOUNTED" {
            let _ = tx.send(());
        }
    });
    rx.recv_timeout(Duration::from_secs(30))?;
    Ok(())
}
fn activate(app: &Path, home: &Path) -> Result<Child> {
    let mut child = Command::new(app.join("Contents/MacOS/BakTune"))
        .arg("--await-update")
        .env("HOME", home)
        .env("CFFIXED_USER_HOME", home)
        .current_dir(home)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()?;
    let result = (|| -> Result<()> {
        wait_ready(&mut child)?;
        if pairing::paired(home)? {
            // Reuse the normal transactional setup and its config lock.
            let resources = app.join("Contents/Resources");
            check(
                Command::new("/bin/bash")
                    .env_clear()
                    .env("HOME", home)
                    .env("PATH", "/usr/bin:/bin")
                    .env("LANG", "en_US.UTF-8")
                    .arg(resources.join("setup.sh"))
                    .arg("--update")
                    .current_dir(resources)
                    .stdin(Stdio::null())
                    .stdout(Stdio::null())
                    .stderr(Stdio::null())
                    .status()?
                    .success(),
                "plugin activation",
            )?;
        }
        Ok(())
    })();
    if let Err(e) = result {
        let _ = child.kill();
        let _ = child.wait();
        return Err(e);
    }
    // After plugin activation the runtime belongs to the new bundle.
    // Never revert just the app from this point on.
    if child
        .stdin
        .take()
        .is_none_or(|mut p| p.write_all(b"1").is_err())
    {
        let _ = Command::new("/usr/bin/open").arg("-n").arg(app).status();
    }
    Ok(child)
}
fn install(app: &Path, next: &Path, tmp: tempfile::TempDir, home: &Path) -> Result<Child> {
    swap(app, next)?;
    match activate(app, home) {
        Ok(child) => Ok(child),
        Err(err) => {
            if swap(app, next).is_err() {
                let _ = tmp.keep(); // Never delete the only copy of the old bundle.
                return Err("recovery required".into());
            }
            Err(err)
        }
    }
}
fn run() -> Result<()> {
    let args: Vec<_> = env::args().collect();
    if args.len() == 4 && args[1] == "--verify" {
        return verify(&fs::read(&args[2])?, &fs::read(&args[3])?);
    }
    check(args.len() == 2, "expected tag")?;
    let target = build(&args[1])?;
    let exe = env::current_exe()?.canonicalize()?;
    let app = exe.ancestors().nth(3).ok_or("bundle")?;
    check(
        app.extension().is_some_and(|x| x == "app")
            && exe == app.join("Contents/MacOS/BakTuneUpdate")
            && !app.starts_with("/Volumes")
            && !app
                .components()
                .any(|c| c.as_os_str() == "AppTranslocation"),
        "move to Applications",
    )?;
    let home = PathBuf::from(env::var_os("HOME").ok_or("home")?);
    apply(app, &home, &args[1], target, download)?;
    Ok(())
}
fn lock_bundle(app: &Path) -> Result<File> {
    let lock = File::open(app)?;
    check(
        unsafe { libc::flock(lock.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } == 0,
        "busy",
    )?;
    Ok(lock)
}
fn apply(
    app: &Path,
    home: &Path,
    tag: &str,
    target: u32,
    fetch: impl Fn(&str, u64) -> Result<Vec<u8>>,
) -> Result<Child> {
    let parent = app.parent().ok_or("parent")?;
    check(
        home.is_absolute() && parent.metadata()?.permissions().mode() & 0o002 == 0,
        "unsafe location",
    )?;
    let _current_lock = lock_bundle(app)?;
    let old = bundle(app)?;
    check(target > old, "downgrade")?;
    let tmp = tempfile::Builder::new()
        .prefix(".baktune-update-")
        .tempdir_in(parent)?;
    fs::set_permissions(tmp.path(), fs::Permissions::from_mode(0o700))?;
    let url = format!(
        "https://github.com/catuscio/baktune/releases/download/{}/{ZIP}",
        tag
    );
    let sig = fetch(&format!("{url}.sig"), 64)?;
    let bytes = fetch(&url, LIMIT)?;
    writeln!(io::stdout(), "verify")?;
    let next = unpack(tmp.path(), &bytes, &sig, target)?;
    // Locks follow directory inodes across RENAME_SWAP. Hold both through activation.
    let _next_lock = lock_bundle(&next)?;
    check(bundle(app)? == old, "app changed")?;
    // Failed progress delivery means the requesting app has gone away.
    // Abort here while the current bundle is still untouched.
    writeln!(io::stdout(), "install")?;
    install(app, &next, tmp, home)
}
fn main() {
    if let Err(err) = run() {
        let _ = writeln!(io::stderr(), "{err}");
        std::process::exit(1)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    #[ignore = "requires a local signed preview, prior app and GUI session"]
    fn local_roundtrip() -> Result<()> {
        let release = PathBuf::from(env::var("BAKTUNE_TEST_RELEASE")?);
        let old = env::var("BAKTUNE_TEST_OLD")?;
        let sandbox = tempfile::tempdir()?;
        let home = sandbox.path().canonicalize()?;
        let app = home.join("BakTune.app");
        check(
            Command::new("/usr/bin/ditto")
                .arg(old)
                .arg(&app)
                .status()?
                .success(),
            "copy",
        )?;
        let prior = bundle(&app)?;
        let root = home.join("Library/Application Support/BakTune");
        let active = root.join("active");
        let song = home.join("Test song");
        let connected = env::var("BAKTUNE_TEST_CONNECTED").as_deref() == Ok("1");
        let mut wave = b"RIFF\x24\x77\x01\x00WAVEfmt \x10\0\0\0\x01\0\x01\0\x80\xbb\0\0\0\x77\x01\0\x02\0\x10\0data\0\x77\x01\0".to_vec();
        wave.resize(96044, 0);
        if connected {
            fs::create_dir(&song)?;
            fs::write(song.join("Kick.wav"), &wave)?;
            fs::write(song.join("Snare.wav"), &wave)?;
            check(
                Command::new("/bin/bash")
                    .env_clear()
                    .env("HOME", &home)
                    .env("PATH", "/usr/bin:/bin")
                    .env("LANG", "en_US.UTF-8")
                    .arg(app.join("Contents/Resources/setup.sh"))
                    .arg(&song)
                    .args(["codex", "desktop", "claude"])
                    .status()?
                    .success(),
                "fixture setup",
            )?;
        }
        let original = fs::read_to_string(&active).ok();
        let target = bundle(&release.join("BakTune/BakTune.app"))?;
        let tag = format!("v0.1.0-preview.{target}");
        let attempt = |tamper: bool| {
            apply(&app, &home, &tag, target, |url, _| {
                let mut data = fs::read(release.join(url.rsplit('/').next().unwrap()))?;
                if tamper && url.ends_with(".zip") {
                    data[0] ^= 1;
                }
                Ok(data)
            })
        };
        assert!(attempt(true).is_err());
        assert_eq!(bundle(&app)?, prior);
        let mut child = attempt(false)?;
        thread::sleep(Duration::from_secs(2));
        let alive = child.try_wait()?.is_none();
        let _ = child.kill();
        child.wait()?;
        assert!(alive);
        assert_eq!(bundle(&app)?, target);
        if connected {
            assert_ne!(original.unwrap(), fs::read_to_string(active)?);
            assert_eq!(
                fs::read_to_string(root.join("folder.txt"))?.trim(),
                song.to_str().unwrap()
            );
            assert!(fs::read(song.join("Kick.wav"))? == wave);
            for config in [
                ".codex/config.toml",
                ".claude.json",
                "Library/Application Support/Claude/claude_desktop_config.json",
            ] {
                assert!(fs::read_to_string(home.join(config))?.contains("baktune"));
            }
        }
        assert!(apply(&app, &home, &tag, target, |_, _| panic!("replay")).is_err());
        Ok(())
    }
    #[test]
    fn concurrent_update_blocked_across_exchange() -> Result<()> {
        let root = tempfile::tempdir()?;
        let a = root.path().join("a");
        let b = root.path().join("b");
        fs::create_dir(&a)?;
        fs::create_dir(&b)?;
        let old = lock_bundle(&a)?;
        let new = lock_bundle(&b)?;
        assert!(lock_bundle(&a).is_err());
        swap(&a, &b)?;
        assert!(lock_bundle(&a).is_err());
        drop((old, new));
        lock_bundle(&a)?;
        Ok(())
    }
    #[test]
    fn canonical_preview_tags_only() {
        assert_eq!(build("v0.1.0-preview.11").unwrap(), 11);
        for s in [
            "v0.1.0-preview.0",
            "v0.1.0-preview.011",
            "v0.1.0-preview.11/../",
            "v0.1.1",
            "v0.1.0-preview.+11",
        ] {
            assert!(build(s).is_err());
        }
    }
    #[test]
    fn reject_before_extraction() {
        let scratch = tempfile::tempdir().unwrap();
        for sig in [vec![0; 64], vec![1; 63]] {
            assert!(unpack(scratch.path(), b"not a trusted update", &sig, 11).is_err());
            assert_eq!(scratch.path().read_dir().unwrap().count(), 0);
        }
    }
    #[test]
    fn replacement_and_rollback() {
        for (ready, plugin_ok, paired, damaged) in [
            (false, true, true, false),
            (true, false, true, false),
            (true, true, true, false),
            (true, false, false, false),
            (true, true, true, true),
        ] {
            let home = tempfile::tempdir().unwrap();
            let app = home.path().join("BakTune.app");
            fs::create_dir(&app).unwrap();
            fs::write(app.join("old"), "old").unwrap();
            let temp = tempfile::tempdir_in(home.path()).unwrap();
            let new = temp.path().join("BakTune.app");
            let exe = new.join("Contents/MacOS/BakTune");
            let setup = new.join("Contents/Resources/setup.sh");
            let root = home.path().join("Library/Application Support/BakTune");
            for dir in [exe.parent().unwrap(), setup.parent().unwrap(), &root] {
                fs::create_dir_all(dir).unwrap();
            }
            if paired {
                let runtime = root.join("runtime.1234abcd");
                fs::create_dir(&runtime).unwrap();
                fs::write(runtime.join(".player.json"), "{}").unwrap();
                fs::write(root.join("active"), runtime.as_os_str().as_bytes()).unwrap();
                fs::write(root.join("folder.txt"), "").unwrap();
                if !damaged {
                    fs::write(root.join("launch"), "#!/bin/bash").unwrap();
                }
            }
            fs::write(
                &exe,
                if ready {
                    "#!/bin/bash\necho BAKTUNE_MOUNTED\nread -n1 ok\n"
                } else {
                    "#!/bin/bash\nexit 1\n"
                },
            )
            .unwrap();
            fs::set_permissions(&exe, fs::Permissions::from_mode(0o700)).unwrap();
            fs::write(
                &setup,
                if plugin_ok {
                    "test \"$1\" = --update"
                } else {
                    "exit 1"
                },
            )
            .unwrap();
            let expected = ready && !damaged && (!paired || plugin_ok);
            let result = install(&app, &new, temp, home.path());
            assert_eq!(result.is_ok(), expected);
            if let Ok(mut child) = result {
                assert!(child.wait().unwrap().success());
            }
            assert_eq!(app.join("old").exists(), !expected);
            assert_eq!(root.join("active").exists(), paired);
        }
    }
}
