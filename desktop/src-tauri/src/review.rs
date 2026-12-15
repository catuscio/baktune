use serde_json::{Value, json};
use std::{
    fs::{self, File},
    io::{self, Write},
    path::Path,
};

fn private_options() -> fs::OpenOptions {
    let options = File::options();
    #[cfg(unix)]
    let options = {
        use std::os::unix::fs::OpenOptionsExt;
        let mut options = options;
        options.mode(0o600);
        options
    };
    options
}

fn invalid() -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, "invalid demo selection")
}

const PROJECT: &str = "drum-tighten:example:paper-v1";
const LIMIT: u64 = 4194304;
fn manifest() -> Value {
    serde_json::from_str(include_str!("../../../scripts/paper_v1.json")).unwrap()
}

fn valid(row: &Value, section: &str) -> bool {
    if row.is_null() {
        return true;
    }
    if !row["flag"].is_boolean()
        || row["unknown"] == true
        || row["invalid"] == true
        || !row["history"].is_array()
    {
        return false;
    }
    if row["approved"].is_null() {
        return row["sha256"].is_null() && row["drySha256"].is_null();
    }
    let Some(v) = row["approved"].as_str() else {
        return false;
    };
    let expected = &manifest()[section][v];
    expected.is_array() && row["sha256"] == expected[0] && row["drySha256"] == expected[1]
}

pub fn read(dir: &Path) -> io::Result<Value> {
    let file = dir.join("snapshot.json");
    if !file.try_exists()? {
        return Ok(
            json!({"project":PROJECT,"schema":2,"mode":"review","revision":0,"last":1,"saved":{"1":null,"2":null}}),
        );
    }
    let meta = file.symlink_metadata()?;
    if !meta.is_file() || meta.len() > LIMIT {
        return Err(invalid());
    }
    let state: Value = serde_json::from_reader(File::open(file)?)?;
    if state["schema"] != 2
        || state["project"] != PROJECT
        || state["mode"] != "review"
        || !state["revision"].is_u64()
        || !matches!(state["last"].as_u64(), Some(1 | 2))
        || !state["saved"].as_object().is_some_and(|s| {
            s.len() == 2
                && ["1", "2"]
                    .iter()
                    .all(|k| s.get(*k).is_some_and(|row| valid(row, k)))
        })
    {
        return Err(invalid());
    }
    Ok(state)
}

pub fn save(dir: &Path, revision: u64, section: u8, row: Value) -> io::Result<Value> {
    fs::create_dir_all(dir)?;
    let lock = private_options()
        .read(true)
        .write(true)
        .truncate(false)
        .create(true)
        .open(dir.join("write.lock"))?;
    lock.lock()?;
    let mut state = read(dir)?;
    let key = section.to_string();
    if state["revision"] != revision
        || !(1..=2).contains(&section)
        || !row.is_object()
        || !valid(&row, &key)
    {
        return Err(invalid());
    }
    let old = &state["saved"][&key];
    let history = row["history"].as_array().ok_or_else(invalid)?;
    let prev = old["history"].as_array().map_or(&[][..], Vec::as_slice);
    if history.len() != prev.len() + 1 || !history.starts_with(prev) {
        return Err(invalid());
    }
    let last = &history[prev.len()];
    if last["before"] != old["approved"]
        || last["beforeSha256"] != old["sha256"]
        || ["approved", "sha256", "drySha256", "flag"]
            .iter()
            .any(|k| last[*k] != row[*k])
    {
        return Err(invalid());
    }
    state["revision"] = json!(revision.checked_add(1).ok_or_else(invalid)?);
    state["last"] = json!(section);
    state["saved"][key] = row;
    let data = serde_json::to_vec(&state)?;
    if data.len() > LIMIT as usize {
        return Err(invalid());
    }
    let temp = dir.join(format!(".{}.tmp", std::process::id()));
    let mut f = private_options().create_new(true).write(true).open(&temp)?;
    let result = (|| {
        f.write_all(&data)?;
        f.sync_all()?;
        drop(f);
        fs::rename(&temp, dir.join("snapshot.json"))
    })();
    if result.is_err() {
        let _ = fs::remove_file(temp);
    }
    result?;
    Ok(state)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn stale_and_changed_requests_leave_approval_intact() {
        let dir = std::env::temp_dir().join(format!("bk-review-{}", std::process::id()));
        fs::create_dir(&dir).unwrap();
        let h = &manifest()["1"]["C"];
        let event = json!({"approved":"C","flag":false,"sha256":h[0],"drySha256":h[1]});
        let mut row = event.clone();
        row["history"] = json!([event]);
        let state = save(&dir, 0, 1, row.clone()).unwrap();
        assert!(save(&dir, 0, 2, row.clone()).is_err());
        row["sha256"] = json!("tamper");
        assert!(save(&dir, 1, 1, row).is_err());
        assert_eq!(read(&dir).unwrap(), state);
        fs::remove_dir_all(dir).unwrap();
    }
}
