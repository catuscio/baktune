//! A normal launch may rebind an existing local connection, never create one.
#[path = "../../updater/src/pairing.rs"]
mod pairing;

use std::{
    path::Path,
    process::{Command, Stdio},
};

pub(crate) fn repair() -> Result<(), &'static str> {
    let home = std::env::home_dir().ok_or("Missing home")?;
    let exe = std::env::current_exe().map_err(|_| "Missing app")?;
    repair_at(&home, &exe)
}

fn repair_at(home: &Path, exe: &Path) -> Result<(), &'static str> {
    if !pairing::paired(home).map_err(|_| "Invalid connection")? {
        return Ok(());
    }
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
        let exe = home.join("BakTune.app/Contents/MacOS/BakTune");
        let resources = home.join("BakTune.app/Contents/Resources");
        fs::create_dir_all(resources.join("runtime/bin")).unwrap();
        fs::write(resources.join("runtime/bin/python3"), "").unwrap();
        fs::write(
            resources.join("setup.sh"),
            r#"[[ $# = 1 && $1 = --repair ]] && echo repair >> "$HOME/attempts""#,
        )
        .unwrap();
        let dir = root.join("runtime.1234abcd");
        fs::create_dir_all(&dir).unwrap();
        repair_at(&home, &exe).unwrap();
        assert!(!home.join("attempts").exists());
        fs::write(root.join("launch"), "#!/bin/bash").unwrap();
        fs::write(root.join("folder.txt"), "").unwrap();
        let receipt = dir.join(".player.json");
        fs::write(&receipt, "{}").unwrap();
        let active = root.join("active");
        let activate = || fs::write(&active, dir.as_os_str().as_encoded_bytes()).unwrap();
        activate();
        repair_at(&home, &exe).unwrap();
        fs::write(root.join("folder.txt"), "/Volumes/Offline/Song").unwrap();
        repair_at(&home, &exe).unwrap();
        fs::write(root.join("web-only"), "").unwrap();
        repair_at(&home, &exe).unwrap();
        fs::remove_file(root.join("web-only")).unwrap();
        fs::write(&active, home.as_os_str().as_encoded_bytes()).unwrap();
        assert!(pairing::paired(&home).is_err());
        activate();
        fs::remove_file(&receipt).unwrap();
        assert!(pairing::paired(&home).is_err());
        symlink(root.join("launch"), &receipt).unwrap();
        assert!(pairing::paired(&home).is_err());
        fs::remove_file(&receipt).unwrap();
        fs::write(&receipt, "{}").unwrap();
        fs::remove_file(&active).unwrap();
        symlink(root.join("launch"), &active).unwrap();
        assert!(repair_at(&home, &exe).is_err());
        assert_eq!(
            fs::read_to_string(home.join("attempts")).unwrap(),
            "repair\nrepair\n"
        );
        fs::remove_dir_all(home).unwrap();
    }
}
