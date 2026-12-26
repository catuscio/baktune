//! macOS setup work that runs off the UI thread. Only the native picker supplies a song.
use serde_json::{Value, json};
use std::{
    fs::{self, File},
    hash::{BuildHasher, RandomState},
    io::{self, Read},
    os::unix::fs::{DirBuilderExt, MetadataExt},
    path::{Path, PathBuf},
    process::{Command, Stdio},
    sync::{
        Mutex,
        atomic::{AtomicBool, Ordering},
    },
    time::{Duration, SystemTime},
};

const SUPPORT: &str = "Library/Application Support/BakTune";

#[derive(Default)]
pub struct Job {
    stopped: AtomicBool,
    cancel: Mutex<Option<PathBuf>>,
}

impl Job {
    pub fn stop(&self) {
        self.stopped.store(true, Ordering::SeqCst);
        if let Ok(cancel) = self.cancel.lock()
            && let Some(path) = cancel.as_ref()
        {
            // setup.sh checks this between staging steps, before changing settings.
            // Never kill a process in the middle of activation or rollback.
            let _ = File::create_new(path);
        }
    }

    pub fn stopped(&self) -> bool {
        self.stopped.load(Ordering::SeqCst)
    }
}

#[derive(Debug)]
pub struct Song {
    pub path: PathBuf,
    pub count: usize,
    pub identity: String,
}

fn package(path: &Path) -> bool {
    path.file_name().is_some_and(|name| {
        let name = name.to_ascii_lowercase();
        [".app", ".logicx", ".baktune"]
            .iter()
            .any(|suffix| name.as_encoded_bytes().ends_with(suffix.as_bytes()))
    })
}

// Like scripts/track_index.py, skip invisible entries, packages, and links.
// Only tools/mac/probe.py reads audio headers, after explicit consent.
pub fn inspect(path: &Path, home: &Path, job: &Job) -> Result<Song, &'static str> {
    if job.stopped() {
        return Err("stopped");
    }
    if !path.is_absolute() || !home.is_absolute() {
        return Err("scope");
    }
    let stamp = path.symlink_metadata().map_err(|_| "unreadable")?;
    if !stamp.is_dir() {
        return Err("scope");
    }
    let path = path.canonicalize().map_err(|_| "unreadable")?;
    let support = home.canonicalize().map_err(|_| "unreadable")?.join(SUPPORT);
    if support.starts_with(&path) || path.starts_with(&support) || package(&path) {
        return Err("scope");
    }
    let mut dirs = vec![path.clone()];
    let mut count = 0;
    let mut has_data = false;
    while let Some(dir) = dirs.pop() {
        if job.stopped() {
            return Err("stopped");
        }
        if !dir.symlink_metadata().is_ok_and(|m| m.is_dir()) {
            return Err("unreadable");
        }
        for entry in fs::read_dir(dir).map_err(|_| "unreadable")? {
            if job.stopped() {
                return Err("stopped");
            }
            let entry = entry.map_err(|_| "unreadable")?;
            if entry.file_name().as_encoded_bytes().starts_with(b".") {
                continue;
            }
            let item = entry.path();
            let meta = entry.metadata().map_err(|_| "unreadable")?;
            if meta.is_dir() && !package(&item) {
                dirs.push(item);
            } else if meta.is_file()
                && item
                    .extension()
                    .is_some_and(|e| e.eq_ignore_ascii_case("wav"))
            {
                count += 1;
                has_data |= meta.len() > 0;
            }
        }
    }
    if count == 0 {
        return Err("empty");
    }
    if !has_data {
        return Err("invalid");
    }
    Ok(Song {
        path,
        count,
        identity: format!("{}:{}", stamp.dev(), stamp.ino()),
    })
}

pub fn valid(action: &str, clients: &[String]) -> bool {
    match action {
        "connect" | "terminal" => {
            clients.len() == 1
                && match action {
                    "connect" => crate::handoff::Client::from_key(&clients[0]).is_some(),
                    _ => matches!(clients[0].as_str(), "codex" | "claude"),
                }
        }
        "folder" | "demo" => {
            (1..=3).contains(&clients.len())
                && clients.iter().enumerate().all(|(i, client)| {
                    matches!(client.as_str(), "desktop" | "claude" | "codex")
                        && !clients[..i].contains(client)
                })
        }
        "update" | "remove" => clients.is_empty(),
        _ => false,
    }
}

pub fn marker(home: &Path, name: &str) -> Option<String> {
    let root = home.join(SUPPORT);
    if !matches!(name, "active" | "player-ready") || !root.symlink_metadata().ok()?.is_dir() {
        return None;
    }
    small_file(&root.join(name)).map(|(_, text)| text)
}

fn small_file(path: &Path) -> Option<(SystemTime, String)> {
    let stamp = path.symlink_metadata().ok()?;
    if !stamp.is_file() || !(1..4096).contains(&stamp.len()) {
        return None;
    }
    let file = File::open(path).ok()?;
    let current = file.metadata().ok()?;
    if (stamp.dev(), stamp.ino()) != (current.dev(), current.ino()) {
        return None;
    }
    let mut contents = String::new();
    let size = file.take(4096).read_to_string(&mut contents).ok()?;
    (size as u64 == stamp.len()).then_some((stamp.modified().ok()?, contents))
}

/// Only a stage and its age may leave the native host. Never read recording
/// names or snapshots here. Each chat owns its marker until disconnection.
pub fn latest_progress(home: &Path) -> Option<Value> {
    let root = home.join(SUPPORT);
    let active = marker(home, "active")?;
    let runtime = Path::new(&active);
    let name = runtime.file_name()?.to_str()?;
    let connections = root.join("Connections");
    if runtime.parent()? != root
        || !name.starts_with("runtime.")
        || !runtime.symlink_metadata().ok()?.is_dir()
        || !connections.symlink_metadata().ok()?.is_dir()
    {
        return None;
    }
    let (at, stage) = fs::read_dir(connections)
        .ok()?
        .flatten()
        .filter_map(|entry| {
            let key = entry.file_name();
            let session = crate::setup::connection_path(&root, Some(key.to_str()?))?;
            let folder = session.join("folder.txt").symlink_metadata().ok()?;
            if !folder.is_file() || folder.len() == 0 {
                return None;
            }
            let (at, text) = small_file(&session.join("progress"))?;
            let (source, stage) = text.split_once('\n')?;
            if source != name
                || at.elapsed().ok()? > Duration::from_secs(15 * 60)
                || !matches!(
                    stage,
                    "tempo"
                        | "recordings"
                        | "setup"
                        | "player"
                        | "analyzing"
                        | "interrupted"
                        | "measured"
                        | "shared"
                        | "proposed"
                        | "preparing"
                        | "preview"
                        | "comparison_stopped"
                        | "comparison"
                )
            {
                return None;
            }
            Some((at, stage.to_owned()))
        })
        .max_by_key(|(at, _)| *at)?;
    if marker(home, "active")? != active {
        return None;
    }
    Some(json!({"stage":stage, "at":at.duration_since(SystemTime::UNIX_EPOCH).ok()?.as_millis()}))
}

// Create a fresh private directory so no pre-existing file or symlink can be
// mistaken for this job's stop request.
struct Scratch(PathBuf);

impl Scratch {
    fn new() -> io::Result<Self> {
        let id = RandomState::new().hash_one(std::process::id());
        let path = std::env::temp_dir()
            .canonicalize()?
            .join(format!("baktune-setup-{id:016x}"));
        fs::DirBuilder::new().mode(0o700).create(&path)?;
        Ok(Self(path))
    }
}

impl Drop for Scratch {
    fn drop(&mut self) {
        let _ = fs::remove_file(self.0.join("cancel"));
        let _ = fs::remove_dir(&self.0);
    }
}

fn run(mut command: Command, job: &Job) -> io::Result<(Option<i32>, String)> {
    let scratch = Scratch::new()?;
    let cancel = scratch.0.join("cancel");
    command.env("BAKTUNE_CANCEL", &cancel);
    {
        let mut slot = job
            .cancel
            .lock()
            .map_err(|_| io::Error::other("job unavailable"))?;
        if job.stopped() {
            return Ok((Some(75), String::new()));
        }
        *slot = Some(cancel);
    }
    let result = capture(command);
    if let Ok(mut slot) = job.cancel.lock() {
        *slot = None;
    }
    result
}

// Drain both streams so dependency installation cannot block on a full pipe.
// The helper emits its machine-readable lines last. Keep only the final 4 KiB.
fn capture(mut command: Command) -> io::Result<(Option<i32>, String)> {
    let (mut reader, writer) = io::pipe()?;
    let mut child = command.stdout(writer.try_clone()?).stderr(writer).spawn()?;
    drop(command);
    let mut tail = Vec::new();
    let mut buffer = [0; 4096];
    loop {
        match reader.read(&mut buffer) {
            Ok(0) => break,
            Ok(n) => {
                tail.extend_from_slice(&buffer[..n]);
                tail.drain(..tail.len().saturating_sub(buffer.len()));
            }
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            Err(_) => break,
        }
    }
    drop(reader);
    let code = child.wait()?.code();
    Ok((code, String::from_utf8_lossy(&tail).into_owned()))
}

fn response(code: Option<i32>, output: &str, song: Option<&Song>) -> Value {
    // Trust the actual exit code if stop arrived after the final checkpoint.
    let status = match code {
        Some(0) => "done",
        Some(75) => "stopped",
        _ => "failed",
    };
    let mut reply = json!({"status": status, "detail": ""});
    if output.lines().any(|line| line == "BAKTUNE_REGISTERED") {
        reply["registered"] = json!(true);
    }
    if let Some(song) = song {
        reply["song"] = json!(song.path.file_name().map(|n| n.to_string_lossy()));
        reply["count"] = json!(song.count);
        reply["analysisOnly"] =
            json!(status == "done" && output.lines().any(|line| line == "BAKTUNE_SONG_analysis"));
    }
    if status == "done" {
        reply["detail"] = json!(
            output
                .lines()
                .filter(|line| preserved(line))
                .collect::<Vec<_>>()
                .join("\n")
        );
    } else if status == "failed" {
        // Never forward tracebacks, arbitrary log lines or environment values to the WebView.
        for line in output.lines() {
            if song.is_some()
                && let Some(issue @ ("empty" | "invalid" | "unreadable" | "changed")) =
                    line.strip_prefix("BAKTUNE_SONG_")
            {
                reply["issue"] = json!(issue);
                reply["detail"] = json!("");
                break;
            }
            if matches!(
                line,
                "먼저 박튠을 설치하세요."
                    | "Linked BakTune directory"
                    | "ValueError: Disconnect the legacy web installation before adding clients"
                    | "ValueError: Existing BakTune entry in config.toml"
                    | "ValueError: Existing BakTune entry in claude_desktop_config.json"
                    | "ValueError: Existing BakTune entry in .claude.json"
            ) {
                reply["detail"] = json!(line);
            }
        }
    }
    reply
}

fn preserved(line: &str) -> bool {
    let Some(("직접 설치한 스킬을 보존했어요" | "수정한 스킬을 보존했어요", path)) =
        line.split_once(" · ")
    else {
        return false;
    };
    let Some((".agents/skills" | ".claude/skills", name)) = path.rsplit_once('/') else {
        return false;
    };
    matches!(
        name,
        "baktune" | "baktune-bass" | "baktune-drums" | "baktune-guitar"
    )
}

pub fn connect(
    resources: &Path,
    home: &Path,
    action: &str,
    clients: &[String],
    job: &Job,
    live: bool,
) -> Value {
    install_inner(resources, home, action, clients, None, job, live)
}

pub fn install(
    resources: &Path,
    home: &Path,
    action: &str,
    clients: &[String],
    song: Option<&Song>,
    job: &Job,
) -> Value {
    install_inner(resources, home, action, clients, song, job, false)
}

fn install_inner(
    resources: &Path,
    home: &Path,
    action: &str,
    clients: &[String],
    song: Option<&Song>,
    job: &Job,
    live: bool,
) -> Value {
    let script = resources.join("setup.sh");
    if !valid(action, clients)
        || (action == "folder") != song.is_some()
        || song.is_some_and(|s| !s.path.is_absolute() || s.count == 0)
        || !home.is_absolute()
        || !home.is_dir()
        || !resources.is_absolute()
        || !resources.symlink_metadata().is_ok_and(|m| m.is_dir())
        || !script.symlink_metadata().is_ok_and(|m| m.is_file())
    {
        return json!({"status":"failed"});
    }
    let mut command = Command::new("/bin/bash");
    command
        .env_clear()
        .env("HOME", home)
        .env("PATH", "/usr/bin:/bin")
        .env("LANG", "en_US.UTF-8")
        .current_dir(resources)
        .stdin(Stdio::null())
        .arg(script);
    if let Some(song) = song {
        command
            .arg(&song.path)
            .env("BAKTUNE_SONG_ID", &song.identity)
            .env("BAKTUNE_SONG_COUNT", song.count.to_string());
    } else {
        command.arg(if action == "terminal" {
            "--connect".to_owned()
        } else {
            format!("--{action}")
        });
    }
    if live {
        command.env("BAKTUNE_REUSE_ONLY", "1");
    }
    command.args(clients);
    match run(command, job) {
        Ok((code, output)) => response(code, &output, song),
        Err(_) => response(None, "", song),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{os::unix::fs::symlink, thread};

    #[test]
    fn setup_only_reports_fresh_scoped_stages_of_the_active_runtime() {
        with_home(|home| {
            let root = home.join(SUPPORT);
            let runtime = root.join("runtime.local");
            let session = root.join("Connections").join("a".repeat(32));
            fs::create_dir_all(&runtime).unwrap();
            fs::create_dir_all(&session).unwrap();
            fs::write(root.join("active"), runtime.as_os_str().as_encoded_bytes()).unwrap();
            let status = session.join("progress");
            let folder = session.join("folder.txt");
            fs::write(&folder, "private song").unwrap();
            for value in [
                "runtime.old\nmeasured",
                "runtime.local\nprivate song",
                "runtime.local\nplayer\nsecret",
            ] {
                fs::write(&status, value).unwrap();
                assert!(latest_progress(home).is_none());
            }
            fs::write(&status, "runtime.local\nrecordings").unwrap();
            let result = latest_progress(home).unwrap();
            assert_eq!(result["stage"], "recordings");
            assert!(result["at"].is_u64());
            assert_eq!(result.as_object().unwrap().len(), 2);
            File::open(&status)
                .unwrap()
                .set_modified(SystemTime::now() - Duration::from_secs(901))
                .unwrap();
            assert!(latest_progress(home).is_none());
            fs::remove_file(&status).unwrap();
            fs::write(root.join("linked"), "runtime.local\nshared").unwrap();
            symlink(root.join("linked"), &status).unwrap();
            assert!(latest_progress(home).is_none());
            fs::remove_file(&status).unwrap();
            fs::write(&status, "runtime.local\nanalyzing").unwrap();
            fs::remove_file(folder).unwrap();
            assert!(latest_progress(home).is_none());
        });
    }

    fn with_home(test: impl FnOnce(&Path)) {
        let scratch = Scratch::new().unwrap();
        let home = scratch.0.join("Test Home");
        fs::create_dir(&home).unwrap();
        test(&home);
        fs::remove_dir_all(home).unwrap();
    }

    #[test]
    fn only_known_clients_can_install_and_management_takes_none() {
        let all = ["codex".into(), "desktop".into(), "claude".into()];
        for action in ["folder", "demo"] {
            assert!(valid(action, &all));
            assert!(!valid(action, &[]));
            assert!(!valid(action, &["codex".into(), "codex".into()]));
            assert!(!valid(action, &["--remove".into()]));
        }
        for action in ["remove", "update"] {
            assert!(valid(action, &[]));
            assert!(!valid(action, &all));
        }
        assert!(!valid("engine", &[]));
        assert!(!valid("web", &all));
    }

    #[test]
    fn scan_skips_hidden_files_packages_and_links_and_checks_scope() {
        with_home(|home| {
            let job = Job::default();
            let folder = home.join("Song");
            let support = home.join(SUPPORT).join("runtime");
            fs::create_dir_all(&support).unwrap();
            fs::create_dir(&folder).unwrap();
            for name in [".hidden", "Session.logicx", "Review.BAKTUNE", "Player.app"] {
                let dir = folder.join(name);
                fs::create_dir(&dir).unwrap();
                fs::write(dir.join("track.wav"), [1]).unwrap();
            }
            fs::write(folder.join(".take.wav"), [1]).unwrap();
            symlink(folder.join(".hidden"), folder.join("linked")).unwrap();
            symlink(folder.join(".take.wav"), folder.join("link.wav")).unwrap();
            let check = |path: &Path| inspect(path, home, &job).unwrap_err();
            for path in [
                home,
                &support,
                &folder.join("linked"),
                &folder.join("Player.app"),
            ] {
                assert_eq!(check(path), "scope");
            }
            assert_eq!(check(&folder.join("missing")), "unreadable");
            assert_eq!(check(&folder), "empty");
            fs::write(folder.join("empty.Wav"), []).unwrap();
            assert_eq!(check(&folder), "invalid");
            fs::create_dir(folder.join("stems")).unwrap();
            fs::write(folder.join("stems/Drums.WAV"), [1]).unwrap();
            let song = inspect(&folder, home, &job).unwrap();
            let stamp = folder.metadata().unwrap();
            assert_eq!(song.count, 2);
            assert_eq!(song.identity, format!("{}:{}", stamp.dev(), stamp.ino()));
            job.stop();
            assert_eq!(check(&folder), "stopped");
        })
    }

    #[test]
    fn status_reads_only_small_regular_markers() {
        with_home(|home| {
            let root = home.join(SUPPORT);
            fs::create_dir_all(&root).unwrap();
            let active = root.join("active");
            fs::write(&active, "release").unwrap();
            assert_eq!(marker(home, "active").as_deref(), Some("release"));
            assert!(marker(home, "./active").is_none());
            symlink(&active, root.join("player-ready")).unwrap();
            assert!(marker(home, "player-ready").is_none());
            for data in [vec![], vec![0xff], vec![0; 4096]] {
                fs::write(&active, data).unwrap();
                assert!(marker(home, "active").is_none());
            }
        })
    }

    #[test]
    fn installer_passes_exact_picker_arguments_and_only_safe_replies() {
        with_home(|home| {
            let folder = home.join("Song $HOME");
            fs::create_dir(&folder).unwrap();
            fs::write(folder.join("take.wav"), [1]).unwrap();
            let job = Job::default();
            let song = inspect(&folder, home, &job).unwrap();
            let clients = ["codex".into()];
            let script = home.join("setup.sh");
            fs::write(&script, r#"
                set -e
                [[ "$#" == 2 && "$1" == "$HOME/Song \$HOME" && "$2" == codex ]]
                [[ "$PATH" == /usr/bin:/bin && "$LANG" == en_US.UTF-8 && -z "$USER" ]]
                [[ "$BAKTUNE_SONG_COUNT" == 1 && "$BAKTUNE_SONG_ID" == "$(/usr/bin/stat -f '%d:%i' "$1")" ]]
                [[ ! -e "$BAKTUNE_CANCEL" ]]
                printf '%100000s\n' 'ignored dependency output' >&2
                echo "private path: $HOME" >&2
                echo '수정한 스킬을 보존했어요 · .agents/skills/baktune'
                echo 'BAKTUNE_SONG_analysis'
            "#).unwrap();
            let run = || install(home, home, "folder", &clients, Some(&song), &job);
            assert_eq!(
                run(),
                json!({
                    "status":"done", "song":"Song $HOME", "count":1, "analysisOnly":true,
                    "detail":"수정한 스킬을 보존했어요 · .agents/skills/baktune"
                })
            );
            fs::write(
                &script,
                "echo \"$HOME\" >&2\necho BAKTUNE_SONG_changed >&2\nexit 1",
            )
            .unwrap();
            let failure = run();
            assert_eq!(failure["issue"], "changed");
            assert_eq!(failure["detail"], "");
            assert_eq!(failure["status"], "failed");
            assert!(!failure.to_string().contains(home.to_str().unwrap()));
            assert_eq!(response(Some(1), "secret", None)["detail"], "");
            assert_eq!(
                install(home, home, "demo", &clients, Some(&song), &job)["status"],
                "failed"
            );
            assert_eq!(
                install(home, home, "folder", &clients, None, &job)["status"],
                "failed"
            );
        })
    }

    #[test]
    fn stop_requests_checkpoint_and_cleans_up_after_exit() {
        with_home(|home| {
            fs::write(
                home.join("setup.sh"),
                r#"
                [[ "$1" == --update && "$#" == 1 ]] || exit 1
                echo "$BAKTUNE_CANCEL" > "$HOME/started"
                for ((i=0; i<200; i++)); do
                    [[ -f "$BAKTUNE_CANCEL" ]] && exit 75
                    /bin/sleep 0.02
                done
                exit 1
            "#,
            )
            .unwrap();
            let job = Job::default();
            let run = || install(home, home, "update", &[], None, &job);
            let started = home.join("started");
            thread::scope(|scope| {
                let task = scope.spawn(run);
                for _ in 0..200 {
                    if started.is_file() {
                        break;
                    }
                    thread::sleep(Duration::from_millis(10));
                }
                job.stop();
                assert_eq!(task.join().unwrap()["status"], "stopped");
            });
            let marker = fs::read_to_string(&started).unwrap();
            assert!(!Path::new(marker.trim()).parent().unwrap().exists());
            fs::remove_file(&started).unwrap();
            assert_eq!(run()["status"], "stopped");
            assert!(!started.exists());
        })
    }
}
