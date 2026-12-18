//! A normal launch may rebind an existing local connection, never create one.
use std::{
    path::Path,
    process::{Command, Stdio},
};

fn eligible(home: &Path) -> bool {
    let root = home.join("Library/Application Support/BakTune");
    if !root.symlink_metadata().is_ok_and(|m| m.is_dir())
        || !["active", "launch", "folder.txt"].iter().all(|name| {
            root.join(name)
                .symlink_metadata()
                .is_ok_and(|m| m.is_file() && m.len() <= 16384)
        })
    {
        return false;
    }
    let Ok(active) = std::fs::read_to_string(root.join("active")) else {
        return false;
    };
    let dir = Path::new(&active);
    dir.parent() == Some(&root)
        && dir
            .file_name()
            .and_then(|s| s.to_str())
            .and_then(|s| s.strip_prefix("runtime."))
            .is_some_and(|s| s.len() == 8 && s.bytes().all(|x| x.is_ascii_alphanumeric()))
        && dir.symlink_metadata().is_ok_and(|m| m.is_dir())
        && dir
            .join(".player.json")
            .symlink_metadata()
            .is_ok_and(|m| m.is_file())
}
pub(crate) fn repair() -> Result<(), &'static str> {
    let home = std::env::home_dir().ok_or("Missing home")?;
    if !eligible(&home) {
        return Ok(());
    }
    let exe = std::env::current_exe().map_err(|_| "Missing app")?;
    let resources = exe
        .parent()
        .and_then(Path::parent)
        .ok_or("Missing app")?
        .join("Resources");
    if !resources.join("runtime/bin/python3").is_file() {
        return Err("Missing runtime");
    }
    let ok = Command::new("/bin/bash")
        .env_clear()
        .env("HOME", home)
        .env("PATH", "/usr/bin:/bin")
        .env("LANG", "en_US.UTF-8")
        .arg(resources.join("setup.sh"))
        .arg("--repair")
        .current_dir(resources)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status()
        .is_ok_and(|s| s.success());
    if ok {
        Ok(())
    } else {
        Err("Connection refresh failed")
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{fs, os::unix::fs::symlink};
    #[test]
    fn repair_requires_owned_existing_pairing() {
        let home = std::env::temp_dir().join(format!("baktune-migration-{}", std::process::id()));
        fs::create_dir(&home).unwrap();
        let root = home.join("Library/Application Support/BakTune");
        let dir = root.join("runtime.1234abcd");
        fs::create_dir_all(&dir).unwrap();
        assert!(!eligible(&home));
        for name in ["launch", "folder.txt", "runtime.1234abcd/.player.json"] {
            fs::write(root.join(name), "").unwrap();
        }
        fs::write(root.join("active"), dir.as_os_str().as_encoded_bytes()).unwrap();
        assert!(eligible(&home));
        fs::remove_file(root.join("active")).unwrap();
        symlink(root.join("launch"), root.join("active")).unwrap();
        assert!(!eligible(&home));
        fs::remove_dir_all(home).unwrap();
    }
}
