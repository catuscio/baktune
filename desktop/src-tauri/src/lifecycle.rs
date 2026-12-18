//! One installation owns the profile. Each executable inode has a separate
//! launch broker so a replacement can finish its hidden startup handshake.
use crate::{setup, setup_menu as menu};
use serde_json::{Value, json};
use std::{
    env,
    fs::{self, File, OpenOptions},
    io::{self, Read, Write},
    os::unix::{
        fs::{DirBuilderExt, FileTypeExt, MetadataExt, OpenOptionsExt},
        io::AsRawFd,
        net::{UnixListener, UnixStream},
    },
    path::{Path, PathBuf},
    process::Command,
    sync::{
        Mutex, OnceLock,
        atomic::{AtomicBool, AtomicU64, Ordering},
    },
    time::{Duration, Instant},
};
use tauri::{AppHandle, Manager, WebviewWindowBuilder};

#[derive(Clone, Debug, PartialEq)]
struct Pair {
    runtime: String,
    scope: String,
    connection: Option<String>,
    view: Option<&'static str>,
}
static PLAYER: Mutex<Option<Pair>> = Mutex::new(None);
static GENERATION: AtomicU64 = AtomicU64::new(0);
pub fn generation() -> u64 {
    GENERATION.load(Ordering::Acquire)
}
pub static IDLE: AtomicBool = AtomicBool::new(false);
static READY: AtomicBool = AtomicBool::new(false);
static OWNER: OnceLock<(File, UnixListener, File)> = OnceLock::new();
fn invalid() -> io::Error {
    io::Error::other("Invalid BakTune launch or changed pairing")
}

impl Pair {
    fn validate(&self, home: &Path) -> io::Result<()> {
        let route = setup::route_for(
            true,
            Some(&self.scope),
            Some(Path::new(&self.runtime)),
            home,
            self.connection.as_deref(),
        );
        if route == Ok(setup::Launch::Player) {
            Ok(())
        } else {
            Err(invalid())
        }
    }
    fn from_message(v: &Value) -> io::Result<Self> {
        let connection = match &v["connection"] {
            Value::Null => None,
            Value::String(c) => Some(c.clone()),
            _ => return Err(invalid()),
        };
        Ok(Self {
            runtime: v["runtime"].as_str().ok_or_else(invalid)?.into(),
            scope: v["scope"].as_str().ok_or_else(invalid)?.into(),
            connection,
            view: None,
        })
    }
}

pub fn configure(command: &mut Command) -> io::Result<()> {
    let p = PLAYER
        .lock()
        .map_err(|_| invalid())?
        .clone()
        .ok_or_else(invalid)?;
    p.validate(&env::home_dir().ok_or_else(invalid)?)?;
    command
        .env("BAKTUNE_AGENT_RUNTIME", &p.runtime)
        .env("BAKTUNE_AGENT_SCOPE", &p.scope)
        .env_remove("BAKTUNE_CONNECTION");
    if let Some(id) = &p.connection {
        command.env("BAKTUNE_CONNECTION", id);
    }
    Ok(())
}
pub fn connection() -> Option<String> {
    PLAYER.lock().ok()?.as_ref()?.connection.clone()
}
pub fn scope() -> Option<String> {
    let p = PLAYER.lock().ok()?.clone()?;
    Some(p.view.unwrap_or(&p.scope).to_owned())
}
pub fn ready() {
    READY.store(true, Ordering::Release);
}

fn authorize(s: &UnixStream) -> io::Result<()> {
    let mut pid = 0i32;
    let mut size = size_of_val(&pid) as u32;
    let mut uid = 0;
    let mut gid = 0;
    let mut path = [0u8; 4096];
    let fd = s.as_raw_fd();
    // Kernel peer credentials, never a PID supplied by a message.
    let len = unsafe {
        if libc::getpeereid(fd, &mut uid, &mut gid) != 0
            || uid != libc::geteuid()
            || libc::getsockopt(
                fd,
                libc::SOL_LOCAL,
                libc::LOCAL_PEERPID,
                (&mut pid as *mut i32).cast(),
                &mut size,
            ) != 0
            || pid <= 0
        {
            return Err(invalid());
        }
        libc::proc_pidpath(pid, path.as_mut_ptr().cast(), path.len() as u32)
    };
    if len <= 0
        || &path[..len as usize]
            != env::current_exe()?
                .canonicalize()?
                .as_os_str()
                .as_encoded_bytes()
    {
        return Err(invalid());
    }
    s.set_read_timeout(Some(Duration::from_secs(2)))?;
    s.set_write_timeout(Some(Duration::from_secs(2)))
}

fn endpoints(home: &Path) -> io::Result<(PathBuf, PathBuf)> {
    let dir = home.join(".baktune-run");
    match fs::DirBuilder::new().mode(0o700).create(&dir) {
        Err(e) if e.kind() != io::ErrorKind::AlreadyExists => return Err(e),
        _ => {}
    }
    let m = dir.symlink_metadata()?;
    if !m.is_dir() || m.mode() & 0o077 != 0 || m.uid() != unsafe { libc::geteuid() } {
        return Err(invalid());
    }
    let exe = env::current_exe()?.metadata()?;
    let base = dir.join(format!("{:x}-{:x}", exe.dev(), exe.ino()));
    Ok((base.with_extension("lock"), base.with_extension("sock")))
}

fn private_lock(path: &Path) -> io::Result<File> {
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .mode(0o600)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path)?;
    let m = file.metadata()?;
    if !m.is_file()
        || m.nlink() != 1
        || m.mode() & 0o077 != 0
        || m.uid() != unsafe { libc::geteuid() }
    {
        return Err(invalid());
    }
    Ok(file)
}

fn flock(file: &File, flags: libc::c_int) -> io::Result<()> {
    if unsafe { libc::flock(file.as_raw_fd(), flags) } == 0 {
        Ok(())
    } else {
        Err(io::Error::last_os_error())
    }
}

fn profile_lock(dir: &Path, exe: &Path, bootstrapping: bool) -> io::Result<File> {
    // Serialize only acquisition. A flock downgrade can momentarily release
    // the lock, so no competing copy may probe it while we publish the path.
    let gate = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_DIRECTORY | libc::O_NOFOLLOW)
        .open(dir)?;
    flock(&gate, libc::LOCK_EX)?;
    let mut file = private_lock(&dir.join("profile.lock"))?;
    let path = exe.as_os_str().as_encoded_bytes();
    match flock(&file, libc::LOCK_EX | libc::LOCK_NB) {
        Ok(()) => {
            file.set_len(0)?;
            file.write_all(path)?;
            flock(&file, libc::LOCK_SH | libc::LOCK_NB)?;
        }
        Err(e) if e.kind() == io::ErrorKind::WouldBlock => {
            let conflict = io::ErrorKind::AlreadyExists;
            if !bootstrapping {
                return Err(conflict.into());
            }
            flock(&file, libc::LOCK_SH | libc::LOCK_NB)?;
            let mut owner = Vec::new();
            (&file)
                .take(path.len() as u64 + 1)
                .read_to_end(&mut owner)?;
            if owner != path {
                return Err(conflict.into());
            }
        }
        Err(e) => return Err(e),
    }
    Ok(file)
}

fn draft_isolated(kind: &setup::Launch, updating: bool) -> io::Result<bool> {
    if *kind != setup::Launch::Setup || updating {
        return Err(invalid());
    }
    Ok(true)
}

// One authenticated request and one status byte per connection. On Darwin a
// peer may have sent the whole JSON value and still time out waiting for EOF
// while the sender waits for our reply. Both peers run the same executable.
const MAX_LAUNCH_BYTES: usize = 64 * 1024;

fn send_launch(mut writer: impl Write, value: &Value) -> io::Result<()> {
    let mut frame = vec![0; 4];
    serde_json::to_writer(&mut frame, value)?;
    let size = frame.len() - 4;
    if size > MAX_LAUNCH_BYTES {
        return Err(invalid());
    }
    frame[..4].copy_from_slice(&(size as u32).to_be_bytes());
    writer.write_all(&frame)
}

fn receive_launch(mut reader: impl Read) -> io::Result<Value> {
    let mut header = [0; 4];
    reader.read_exact(&mut header)?;
    let size = u32::from_be_bytes(header) as usize;
    if !(1..=MAX_LAUNCH_BYTES).contains(&size) {
        return Err(invalid());
    }
    let mut body = vec![0; size];
    reader.read_exact(&mut body)?;
    Ok(serde_json::from_slice(&body)?)
}

pub fn claim(kind: &setup::Launch) -> io::Result<bool> {
    // A draft owns a private stdin/stdout exchange and cannot activate a player.
    if setup::draft_only() {
        return draft_isolated(kind, env::args_os().any(|a| a == "--await-update"));
    }
    let home = env::home_dir().ok_or_else(invalid)?;
    let (file, socket) = endpoints(&home)?;
    let lock = private_lock(&file)?;
    let updating = env::args_os().any(|a| a == "--await-update");
    if updating && *kind != setup::Launch::Setup {
        return Err(invalid());
    }
    let msg = if *kind == setup::Launch::Player {
        json!({"runtime":env::var("BAKTUNE_AGENT_RUNTIME").ok(),"scope":env::var("BAKTUNE_AGENT_SCOPE").ok(),"connection":env::var("BAKTUNE_CONNECTION").ok()})
    } else {
        Value::Null
    };
    if let Err(e) = flock(&lock, libc::LOCK_NB | libc::LOCK_EX) {
        if e.kind() != io::ErrorKind::WouldBlock || updating {
            return Err(invalid());
        }
        let start = Instant::now();
        let mut stream = loop {
            match UnixStream::connect(&socket) {
                Ok(s) => break s,
                Err(_) if start.elapsed() < Duration::from_secs(2) => {
                    std::thread::sleep(Duration::from_millis(40))
                }
                Err(e) => return Err(e),
            }
        };
        authorize(&stream)?;
        stream.set_read_timeout(Some(Duration::from_secs(14)))?;
        send_launch(&mut stream, &msg)?;
        let mut response = [0u8];
        stream.read_exact(&mut response)?;
        if response != [1] {
            return Err(invalid());
        }
        if !msg.is_null() {
            // The owning player is already visible even if its caller quit.
            let _ = writeln!(io::stdout(), "BAKTUNE_READY");
        }
        return Ok(false);
    }
    let profile = profile_lock(
        file.parent().ok_or_else(invalid)?,
        &env::current_exe()?.canonicalize()?,
        updating,
    )?;
    if socket
        .symlink_metadata()
        .is_ok_and(|m| m.file_type().is_socket())
    {
        fs::remove_file(&socket)?;
    }
    let listener = UnixListener::bind(socket)?;
    OWNER
        .set((lock, listener, profile))
        .map_err(|_| invalid())?;
    if !msg.is_null() {
        let pair = Pair::from_message(&msg)?;
        pair.validate(&home)?;
        *PLAYER.lock().map_err(|_| invalid())? = Some(pair);
    }
    Ok(true)
}

pub fn listen(app: &AppHandle) {
    let Some((_, listener, _)) = OWNER.get() else {
        return;
    };
    let app = app.clone();
    std::thread::spawn(move || {
        for mut stream in listener.incoming().flatten() {
            let ok = forward(&app, &stream).is_ok();
            let _ = stream.write_all(&[u8::from(ok)]);
        }
    });
}

fn forward(app: &AppHandle, s: &UnixStream) -> io::Result<()> {
    authorize(s)?;
    let value = receive_launch(s)?;
    if value.is_null() {
        let view = app
            .get_webview_window("main")
            .or_else(|| app.get_webview_window("setup"))
            .ok_or_else(invalid)?;
        if !view.is_visible().unwrap_or(false) {
            return Err(invalid());
        }
        let _ = view.unminimize();
        return view.set_focus().map_err(|_| invalid());
    }
    let pair = Pair::from_message(&value)?;
    open(app, pair.clone()).map_err(|_| invalid())?;
    let start = Instant::now();
    while !READY.load(Ordering::Acquire) {
        if start.elapsed() > Duration::from_secs(12) {
            return Err(invalid());
        }
        std::thread::sleep(Duration::from_millis(40));
    }
    pair.validate(&env::home_dir().ok_or_else(invalid)?)
}

pub fn library(
    app: &AppHandle,
    runtime: String,
    scope: String,
    recent: bool,
) -> Result<(), &'static str> {
    open(
        app,
        Pair {
            runtime,
            scope,
            connection: None,
            view: Some(if recent { "recent" } else { "sessions" }),
        },
    )
}

fn open(app: &AppHandle, pair: Pair) -> Result<(), &'static str> {
    const FAIL: &str = "Cannot open this session";
    let state = app.state::<setup::Shared>();
    {
        let mut session = state.lock().map_err(|_| FAIL)?;
        if session.updating || session.opening || session.job.is_some() {
            return Err(FAIL);
        }
        session.opening = true;
    }
    let result = (|| {
        pair.validate(&env::home_dir().ok_or(FAIL)?)
            .map_err(|_| FAIL)?;
        if let Some(window) = app.get_webview_window("main") {
            let previous = PLAYER.lock().map_err(|_| FAIL)?.clone();
            if previous.as_ref() != Some(&pair) {
                if app.get_webview("setup").is_some()
                    || crate::EDITOR_OPEN.load(Ordering::Acquire)
                    || !IDLE.swap(false, Ordering::AcqRel)
                {
                    return Err(FAIL);
                }
                if !crate::worker::reset_if_idle(|| {
                    GENERATION.fetch_add(1, Ordering::AcqRel);
                    READY.store(false, Ordering::Release);
                    *PLAYER.lock().unwrap() = Some(pair);
                }) {
                    IDLE.store(true, Ordering::Release);
                    return Err(FAIL);
                }
                window.reload().map_err(|_| FAIL)?;
            }
            let _ = window.unminimize();
            return window.set_focus().map_err(|_| FAIL);
        }
        let home = app.get_webview_window("setup").ok_or(FAIL)?;
        if !home.is_visible().unwrap_or(false) {
            return Err(FAIL);
        }
        let en = menu::language() == "en";
        let lang = if en { "en" } else { "ko" };
        let mode = menu::theme();
        let palette = menu::orb_palette();
        let builder=WebviewWindowBuilder::from_config(app,&app.config().app.windows[0]).map_err(|_|FAIL)?
            .center().initialization_script(format!("window.bakLanguage='{lang}';window.bakTheme='{mode}';window.bakOrbPalette='{palette}';"));
        *PLAYER.lock().map_err(|_| FAIL)? = Some(pair);
        let main = builder.build().map_err(|_| FAIL)?;
        let _ = home.destroy();
        if let Ok(menu) = crate::player_menu::create(app) {
            let _ = app.set_menu(menu);
        }
        let _ = main.set_focus();
        Ok(())
    })();
    let mut session = state.lock().map_err(|_| FAIL)?;
    if result.is_ok() {
        session.opened_player();
    }
    session.opening = false;
    result
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn launch_does_not_wait_for_the_sender_to_close() {
        let (client, server) = UnixStream::pair().unwrap();
        server
            .set_read_timeout(Some(Duration::from_secs(1)))
            .unwrap();
        for value in [
            Value::Null,
            json!({"scope":"/곡/드럼", "runtime":"/example"}),
        ] {
            send_launch(&client, &value).unwrap();
            assert_eq!(receive_launch(&server).unwrap(), value);
        }
    }

    #[test]
    fn launch_checks_size_before_reading_and_requires_complete_json() {
        for bad in [
            &b"\0\0\0"[..],
            b"\0\0\0\0",
            b"\xff\xff\xff\xff",
            b"\0\0\0\x04nul",
            b"\0\0\0\x05null!",
        ] {
            assert!(receive_launch(bad).is_err());
        }
        let mut frame = Vec::new();
        let exact = Value::String("a".repeat(MAX_LAUNCH_BYTES - 2));
        send_launch(&mut frame, &exact).unwrap();
        assert_eq!(receive_launch(&frame[..]).unwrap(), exact);
        frame.clear();
        let oversized = Value::String("a".repeat(MAX_LAUNCH_BYTES - 1));
        assert!(send_launch(&mut frame, &oversized).is_err());
        assert!(frame.is_empty());
    }

    #[test]
    fn draft_cannot_boot_an_updater_or_player() {
        use setup::Launch::{Player, Setup};
        assert!(draft_isolated(&Setup, false).unwrap());
        for (kind, updating) in [(Player, false), (Player, true), (Setup, true)] {
            assert!(draft_isolated(&kind, updating).is_err());
        }
    }

    #[test]
    fn forwarded_scope_is_checked_against_active_connection() {
        let dir = env::temp_dir().join(format!("bt-pair-{}", std::process::id()));
        fs::create_dir(&dir).unwrap();
        let home = dir.canonicalize().unwrap();
        let root = home.join("Library/Application Support/BakTune");
        let runtime = root.join("runtime.12345678");
        let connection = "1a".repeat(16);
        let link = root.join("Connections").join(&connection);
        fs::create_dir_all(&link).unwrap();
        fs::create_dir(&runtime).unwrap();
        fs::write(root.join("active"), runtime.as_os_str().as_encoded_bytes()).unwrap();
        fs::write(link.join("folder.txt"), "/Track A").unwrap();
        fs::write(root.join("folder.txt"), "/Track B").unwrap();
        let mut pair = Pair::from_message(
            &json!({"connection":connection, "runtime":runtime,"scope":"/Track A"}),
        )
        .unwrap();
        assert!(pair.validate(&home).is_ok());
        fs::write(link.join("folder.txt"), "/Track B").unwrap();
        assert!(pair.validate(&home).is_err());
        pair.scope = "/Track B".into();
        pair.connection = Some("../".into());
        assert!(pair.validate(&home).is_err());
        pair.connection = None;
        assert!(pair.validate(&home).is_ok());
        fs::write(root.join("active"), "/tmp/stale").unwrap();
        assert!(pair.validate(&home).is_err());
        fs::remove_dir_all(&home).unwrap();
    }

    #[test]
    fn profile_handoff_excludes_other_installations_until_last_exit() {
        let dir = env::temp_dir().join(format!("bt-profile-{}", std::process::id()));
        fs::DirBuilder::new().mode(0o700).create(&dir).unwrap();
        let a = Path::new("/Applications/BakTune");
        let b = Path::new("/Downloads/BakTune");
        let claim = |path, boot| profile_lock(&dir, path, boot);
        let owner = claim(a, false).unwrap();
        for (path, boot) in [(a, false), (b, false), (b, true)] {
            assert_eq!(
                claim(path, boot).unwrap_err().kind(),
                io::ErrorKind::AlreadyExists
            );
        }
        let successor = claim(a, true).unwrap();
        drop(owner);
        assert_eq!(
            claim(b, false).unwrap_err().kind(),
            io::ErrorKind::AlreadyExists
        );
        drop(successor);
        drop(claim(b, false).unwrap());
        // Older versions do not hold a profile lock during the update.
        drop(claim(a, true).unwrap());
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn profile_lock_never_truncates_linked_files() {
        let dir = env::temp_dir().join(format!("bt-profile-links-{}", std::process::id()));
        fs::DirBuilder::new().mode(0o700).create(&dir).unwrap();
        let victim = dir.join("victim");
        let lock = dir.join("profile.lock");
        private_lock(&victim)
            .unwrap()
            .write_all(b"original")
            .unwrap();
        fs::hard_link(&victim, &lock).unwrap();
        assert!(profile_lock(&dir, Path::new("/app"), false).is_err());
        fs::remove_file(&lock).unwrap();
        std::os::unix::fs::symlink(&victim, &lock).unwrap();
        assert!(profile_lock(&dir, Path::new("/app"), false).is_err());
        assert_eq!(fs::read(victim).unwrap(), b"original");
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn unsafe_socket_parent_fails_closed() {
        use std::os::unix::fs::symlink;
        let home = env::temp_dir().join(format!("bt-owner-{}", std::process::id()));
        fs::create_dir(&home).unwrap();
        symlink(&home, home.join(".baktune-run")).unwrap();
        assert!(endpoints(&home).is_err());
        fs::remove_dir_all(&home).unwrap();
    }
}
