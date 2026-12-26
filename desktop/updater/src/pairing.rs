//! Shared preflight for ordinary startup and the bundle replacement handshake.
//! Only the bundled installer may refresh an existing connection, under its lock.
use std::{fs, io, os::unix::fs::MetadataExt, path::Path};

fn missing(path: &Path) -> io::Result<bool> {
    match path.symlink_metadata() {
        Ok(_) => Ok(false),
        Err(e) if e.kind() == io::ErrorKind::NotFound => Ok(true),
        Err(e) => Err(e),
    }
}

pub(crate) fn paired(home: &Path) -> io::Result<bool> {
    let root = home.join("Library/Application Support/BakTune");
    if missing(&root)? {
        return Ok(false);
    }

    // An existing but damaged pairing must not become a fresh connection.
    // Fail the update while the old app can still be restored.
    let invalid = || io::Error::new(io::ErrorKind::InvalidData, "Invalid BakTune pairing");
    let owner = home.metadata()?.uid();
    let regular = |path: &Path, min| -> io::Result<()> {
        let m = path.symlink_metadata()?;
        if !m.is_file() || m.uid() != owner || m.nlink() != 1 || !(min..=16384).contains(&m.len()) {
            return Err(invalid());
        }
        Ok(())
    };
    let dir = |path: &Path| -> io::Result<()> {
        let m = path.symlink_metadata()?;
        if !m.is_dir() || m.uid() != owner {
            return Err(invalid());
        }
        Ok(())
    };
    dir(&root)?;
    let pointer = root.join("active");
    if missing(&pointer)? {
        return Ok(false);
    }
    let legacy = root.join("web-only");
    if !missing(&legacy)? {
        regular(&legacy, 0)?;
        return Ok(false);
    }
    regular(&pointer, 1)?;
    regular(&root.join("launch"), 1)?;
    // Chat-only scopes are empty. A recording drive may be offline.
    regular(&root.join("folder.txt"), 0)?;
    let active = fs::read_to_string(pointer)?;
    let name = Path::new(&active)
        .file_name()
        .and_then(|s| s.to_str())
        .ok_or_else(invalid)?;
    let runtime = root.join(name);
    if runtime.as_os_str() != active.as_str()
        || !name.strip_prefix("runtime.").is_some_and(|suffix| {
            suffix.len() == 8 && suffix.bytes().all(|x| x.is_ascii_alphanumeric())
        })
    {
        return Err(invalid());
    }
    dir(&runtime)?;
    // Older paired releases predate the .embedded marker.
    regular(&runtime.join(".player.json"), 1)?;
    Ok(true)
}
