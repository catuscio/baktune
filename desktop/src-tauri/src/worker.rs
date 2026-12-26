//! One serialized engine per player. Its private pipes never listen on a port.
#[path = "worker_audio.rs"]
mod audio;
use serde_json::Value;
use std::{
    io::{self, BufRead, BufReader, Read, Write},
    path::PathBuf,
    process::{Child, Command, Stdio},
    sync::{Mutex, mpsc},
    time::{Duration, Instant},
};
use tauri::ipc::{InvokeResponseBody, IpcResponse};

const START_TIMEOUT: Duration = Duration::from_secs(15);
const COOL_DOWN: Duration = Duration::from_secs(30);
const IDLE: Duration = Duration::from_secs(40);
const MAX_RESPONSE: u64 = 128 * 1024 * 1024;
#[derive(Debug)]
pub(crate) enum Frame {
    Json(Value),
    Section(u64, String),
}
// Keep ordinary reply serialization outside the supervisor lock as before.
impl IpcResponse for Frame {
    fn body(self) -> tauri::Result<InvokeResponseBody> {
        match self {
            Frame::Json(value) => value.body(),
            Frame::Section(_, json) => Ok(InvokeResponseBody::Json(json)),
        }
    }
}

struct Engine {
    child: Child,
    requests: mpsc::Sender<(Vec<u8>, bool)>,
    replies: mpsc::Receiver<io::Result<Frame>>,
    sequence: u64,
    last: Instant,
}
// Keep the group leader unreaped until its entire private group is stopped.
// A reaped PID can be reused, so never call Child::try_wait on macOS.
#[cfg(target_os = "macos")]
mod groups {
    use super::*;
    use std::os::unix::process::CommandExt;

    // Separate from WORKER: shutdown must interrupt a blocked request and the
    // out-of-band cancel process without acquiring the supervisor lock.
    static LIVE: Mutex<Option<Vec<u32>>> = Mutex::new(Some(Vec::new()));

    pub fn spawn(command: &mut Command) -> io::Result<Child> {
        let mut live = LIVE.lock().unwrap_or_else(|p| p.into_inner());
        let ids = live.as_mut().ok_or_else(|| io::Error::other("Exiting"))?;
        let child = command.process_group(0).spawn()?;
        ids.push(child.id());
        Ok(child)
    }

    pub fn exited(id: u32) -> io::Result<bool> {
        loop {
            // SAFETY: initialized buffer (si_pid stays zero without an event).
            // WNOWAIT preserves the PID reservation even following a crash.
            let mut info: libc::siginfo_t = unsafe { std::mem::zeroed() };
            let result = unsafe {
                libc::waitid(
                    libc::P_PID,
                    id,
                    &mut info,
                    libc::WEXITED | libc::WNOHANG | libc::WNOWAIT,
                )
            };
            if result == 0 {
                return Ok(unsafe { info.si_pid() } != 0);
            }
            let error = io::Error::last_os_error();
            if error.kind() != io::ErrorKind::Interrupted {
                return Err(error);
            }
        }
    }

    fn stop(id: u32) {
        // All registered children were spawned with PGID = PID. Only Drop
        // reaps them, after deregistering under LIVE. Fail closed on ECHILD.
        if id > 1 && id <= i32::MAX as u32 && exited(id).is_ok() {
            unsafe {
                libc::killpg(id as libc::pid_t, libc::SIGKILL);
            }
        }
    }

    pub fn remove(id: u32) {
        let mut live = LIVE.lock().unwrap_or_else(|p| p.into_inner());
        if let Some(ids) = live.as_mut()
            && let Some(index) = ids.iter().position(|pid| *pid == id)
        {
            stop(ids.swap_remove(index));
        }
    }

    pub(super) fn close(ids: &mut Option<Vec<u32>>) {
        for id in ids.take().unwrap_or_default() {
            stop(id);
        }
    }

    pub fn shutdown() {
        close(&mut LIVE.lock().unwrap_or_else(|p| p.into_inner()));
    }
}
#[cfg(target_os = "macos")]
pub use groups::shutdown;

impl Drop for Engine {
    fn drop(&mut self) {
        #[cfg(target_os = "macos")]
        groups::remove(self.child.id());
        #[cfg(not(target_os = "macos"))]
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}
pub(crate) fn paths() -> io::Result<(PathBuf, PathBuf)> {
    #[cfg(feature = "probe")]
    {
        let root = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../..");
        Ok((
            root.join(if cfg!(windows) {
                ".venv/Scripts/python.exe"
            } else {
                ".venv/bin/python"
            }),
            root.join("scripts/desktop_worker.py"),
        ))
    }
    #[cfg(all(not(feature = "probe"), windows))]
    {
        let exe = std::env::current_exe()?;
        let runtime = exe
            .parent()
            .ok_or_else(|| io::Error::other("Missing app directory"))?
            .join("runtime");
        Ok((
            runtime.join(".venv/Scripts/python.exe"),
            runtime.join("scripts/desktop_worker.py"),
        ))
    }
    #[cfg(all(not(feature = "probe"), not(windows)))]
    {
        let resources = std::env::current_exe()?
            .parent()
            .ok_or_else(|| io::Error::other("Missing app directory"))?
            .join("../Resources");
        Ok((
            resources.join("runtime/bin/python3"),
            resources.join("source/scripts/desktop_worker.py"),
        ))
    }
}
fn frame(reader: &mut impl BufRead, section: bool) -> io::Result<Frame> {
    let mut line = Vec::new();
    reader.take(MAX_RESPONSE).read_until(b'\n', &mut line)?;
    if !line.ends_with(b"\n") {
        return Err(io::ErrorKind::UnexpectedEof.into());
    }
    if section
        && line.len() >= 64 * 1024
        && let Some((sequence, body)) = audio::section(&line)
    {
        return Ok(Frame::Section(sequence, body));
    }
    serde_json::from_slice(&line)
        .map(Frame::Json)
        .map_err(|_| io::ErrorKind::InvalidData.into())
}
impl Engine {
    fn start() -> io::Result<Self> {
        let (python, script) = paths()?;
        let mut command = Command::new(python);
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            command.creation_flags(0x08000000); // CREATE_NO_WINDOW
        }
        #[cfg(all(target_os = "macos", not(feature = "probe")))]
        crate::lifecycle::configure(&mut command)?;
        #[cfg(target_os = "macos")]
        command.env("BAKTUNE_HOST_PID", std::process::id().to_string());
        command
            .args(["-EsB", "-u", "-X", "utf8"])
            .arg(script)
            .arg("--ipc-v1");
        #[cfg(all(target_os = "macos", not(feature = "probe")))]
        command.arg("--diagnostics");
        Self::spawn(command, START_TIMEOUT)
    }
    fn spawn(mut command: Command, timeout: Duration) -> io::Result<Self> {
        command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null());
        #[cfg(target_os = "macos")]
        let mut child = groups::spawn(&mut command)?;
        #[cfg(not(target_os = "macos"))]
        let mut child = command.spawn()?;
        let mut input = child.stdin.take().unwrap();
        let mut output = BufReader::with_capacity(64 * 1024, child.stdout.take().unwrap());
        let (requests, rx) = mpsc::channel::<(Vec<u8>, bool)>();
        let (tx, replies) = mpsc::channel();
        let engine = Self {
            child,
            requests,
            replies,
            sequence: 0,
            last: Instant::now(),
        };
        // Include blocked writes as well as reads in the deadline. Dropping
        // Engine kills the child and closes the channel, unblocking this thread.
        std::thread::Builder::new()
            .name("engine-ipc".into())
            .spawn(move || {
                if tx.send(frame(&mut output, false)).is_err() {
                    return;
                }
                for (line, section) in rx {
                    let result = input
                        .write_all(&line)
                        .and_then(|_| frame(&mut output, section));
                    let failed = result.is_err();
                    if tx.send(result).is_err() || failed {
                        break;
                    }
                }
            })?;
        if !matches!(engine.receive(timeout)?, Frame::Json(value) if value == serde_json::json!({"ready":1}))
        {
            return Err(io::ErrorKind::InvalidData.into());
        }
        Ok(engine)
    }
    fn exited(&mut self) -> io::Result<bool> {
        #[cfg(target_os = "macos")]
        {
            groups::exited(self.child.id())
        }
        #[cfg(not(target_os = "macos"))]
        {
            Ok(self.child.try_wait()?.is_some())
        }
    }
    fn receive(&self, timeout: Duration) -> io::Result<Frame> {
        self.replies.recv_timeout(timeout).map_err(|e| match e {
            mpsc::RecvTimeoutError::Timeout => io::ErrorKind::TimedOut,
            mpsc::RecvTimeoutError::Disconnected => io::ErrorKind::BrokenPipe,
        })?
    }
    fn call(&mut self, req: &Value, timeout: Duration) -> io::Result<Frame> {
        self.sequence += 1;
        let mut data = serde_json::to_vec(&(self.sequence, req))?;
        data.push(b'\n');
        self.requests
            .send((
                data,
                matches!(req["action"].as_str(), Some("song_data" | "take_data")),
            ))
            .map_err(|_| io::ErrorKind::BrokenPipe)?;
        let result = match self.receive(timeout)? {
            section @ Frame::Section(sequence, _) if sequence == self.sequence => section,
            Frame::Json(mut reply)
                if reply.as_array().map(Vec::len) == Some(2) && reply[0] == self.sequence =>
            {
                Frame::Json(reply[1].take())
            }
            _ => return Err(io::ErrorKind::InvalidData.into()),
        };
        self.last = Instant::now();
        Ok(result)
    }
}

#[derive(Default)]
struct Supervisor {
    engine: Option<Engine>,
    failures: u8,
    last_failure: Option<Instant>,
}
fn retryable(req: &Value) -> bool {
    // Default deny. Even opening a project can publish a new session.
    matches!(
        req["action"].as_str(),
        Some("share_status" | "scan" | "setup_hint")
    )
}
impl Supervisor {
    fn run(
        &mut self,
        req: &Value,
        mut start: impl FnMut() -> io::Result<Engine>,
        timeout: Duration,
    ) -> io::Result<Frame> {
        for attempt in 0..=1 {
            if self.last_failure.is_some_and(|t| t.elapsed() >= COOL_DOWN) {
                self.failures = 0;
            }
            if self.failures >= 3 {
                return Err(io::ErrorKind::WouldBlock.into());
            }
            // The previous request was acknowledged. A process that exited
            // while idle may safely be replaced before submitting any action.
            if let Some(e) = self.engine.as_mut()
                && e.exited()?
            {
                self.engine = None;
            }
            let result = (|| {
                if self.engine.is_none() {
                    self.engine = Some(start()?);
                }
                self.engine.as_mut().unwrap().call(req, timeout)
            })();
            match result {
                Ok(value) => return Ok(value),
                Err(err) => {
                    self.engine = None;
                    self.failures += 1;
                    self.last_failure = Some(Instant::now());
                    // Never log the request, paths, response text or Python stderr.
                    let _ = writeln!(
                        io::stderr(),
                        "BakTune engine transport {:?} (failure {})",
                        err.kind(),
                        self.failures
                    );
                    if attempt != 0
                        || !retryable(req)
                        || matches!(
                            err.kind(),
                            io::ErrorKind::TimedOut
                                | io::ErrorKind::NotFound
                                | io::ErrorKind::InvalidData
                        )
                    {
                        return Err(err);
                    }
                }
            }
        }
        unreachable!()
    }
}
static WORKER: std::sync::LazyLock<Mutex<Supervisor>> = std::sync::LazyLock::new(|| {
    std::thread::spawn(|| {
        loop {
            std::thread::sleep(Duration::from_secs(10));
            if let Ok(mut s) = WORKER.try_lock()
                && s.engine
                    .as_mut()
                    .is_some_and(|e| e.last.elapsed() >= IDLE || e.exited().unwrap_or(true))
            {
                s.engine = None;
            }
        }
    });
    Mutex::new(Supervisor::default())
});
#[cfg(all(target_os = "macos", not(feature = "probe")))]
pub fn reset_if_idle(change: impl FnOnce()) -> bool {
    let Ok(mut supervisor) = WORKER.try_lock() else {
        return false;
    };
    *supervisor = Supervisor::default();
    change();
    true
}
fn generation() -> u64 {
    #[cfg(all(target_os = "macos", not(feature = "probe")))]
    {
        crate::lifecycle::generation()
    }
    #[cfg(not(all(target_os = "macos", not(feature = "probe"))))]
    {
        0
    }
}
fn invoke(req: Value, session: u64) -> io::Result<Frame> {
    let ensure_current = || {
        if generation() == session {
            Ok(())
        } else {
            Err(io::Error::other("Session changed"))
        }
    };
    if req["action"] == "cancel" {
        let mut cancel = Engine::start()?;
        ensure_current()?;
        return cancel.call(&req, Duration::from_secs(15));
    }
    let timeout = match req["action"].as_str() {
        Some("share_status" | "setup_hint") => Duration::from_secs(60),
        // Large multichannel sessions can take a long time to render.
        _ => Duration::from_secs(7200),
    };
    let mut supervisor = WORKER
        .lock()
        .map_err(|_| io::Error::other("engine unavailable"))?;
    ensure_current()?;
    supervisor.run(&req, Engine::start, timeout)
}
#[tauri::command]
pub async fn engine(request: Value) -> Result<Frame, String> {
    let safe = retryable(&request);
    let session = generation();
    tauri::async_runtime::spawn_blocking(move || invoke(request, session))
        .await
        .unwrap_or_else(|_| Err(io::Error::other("engine unavailable")))
        .map_err(|e| {
            match e.kind() {
                io::ErrorKind::NotFound => "INSTALL",
                io::ErrorKind::WouldBlock => "ENGINE_COOLDOWN",
                _ if safe => "ENGINE_UNAVAILABLE",
                _ => "ENGINE_UNCONFIRMED",
            }
            .to_owned()
        })
}
fn project_name(suggestion: &str) -> String {
    // This is only a basename suggestion for the native Save panel. The
    // musician still chooses the destination and the engine refuses overwrite.
    let safe: String = suggestion
        .chars()
        .filter(|c| c.is_alphanumeric() || " -–_()".contains(*c))
        .take(60)
        .collect();
    let stem = safe.trim();
    format!("{}.baktune", if stem.is_empty() { "Song" } else { stem })
}

#[tauri::command]
pub async fn pick(kind: String, suggested_name: Option<String>) -> Option<PathBuf> {
    #[cfg(feature = "probe")]
    if std::env::var_os("BAKTUNE_LIVE_PROBE").is_some() {
        return (kind == "save").then(|| super::probe_home().join("Paper Lanterns.baktune"));
    }
    #[cfg(feature = "probe")]
    if let Some(home) = super::fixture() {
        // Exercise the complete export UI with a deterministic file picker.
        use std::sync::atomic::{AtomicUsize, Ordering};
        static INDEX: AtomicUsize = AtomicUsize::new(0);
        let picks = [
            ("json", "spec.json"),
            ("folder", "studio"),
            ("json", "snapshot.json"),
            ("folder", "output"),
            ("folder", "output"),
            ("folder", "output"),
            ("save", "Drums.baktune"),
            ("save", "Guitar.baktune"),
            ("save", "Bass.baktune"),
        ];
        let (expected, path) = picks.get(INDEX.fetch_add(1, Ordering::SeqCst))?;
        return (kind == *expected).then(|| home.join("strings").join(path));
    }
    let dialog = rfd::AsyncFileDialog::new();
    let path = match kind.as_str() {
        "json" => dialog.add_filter("JSON", &["json"]).pick_file().await,
        "wav" => dialog.add_filter("WAV", &["wav"]).pick_file().await,
        "save" => {
            dialog
                .set_file_name(project_name(suggested_name.as_deref().unwrap_or_default()))
                .add_filter("BakTune", &["baktune"])
                .save_file()
                .await
        }
        "folder" => dialog.pick_folder().await,
        _ => None,
    }?;
    Some(path.path().to_owned())
}
#[tauri::command]
pub fn reveal(folder: PathBuf) -> Result<(), String> {
    if !folder.is_absolute() || !folder.is_dir() || folder.extension().is_some_and(|s| s == "app") {
        return Err("Expected a folder".into());
    }
    #[cfg(windows)]
    let mut command = Command::new(
        PathBuf::from(std::env::var_os("SystemRoot").ok_or("Missing Windows directory")?)
            .join("explorer.exe"),
    );
    #[cfg(not(windows))]
    let mut command = {
        let mut command = Command::new("/usr/bin/open");
        command.args(["-a", "Finder"]);
        command
    };
    command
        .arg(folder)
        .spawn()
        .map(|_| ())
        .map_err(|e| e.to_string())
}

#[cfg(test)]
mod tests {
    use super::project_name;

    #[test]
    fn save_panel_receives_one_short_component() {
        assert_eq!(project_name("노래 – 기타"), "노래 – 기타.baktune");
        assert_eq!(project_name(" ../\n:\\ "), "Song.baktune");
        assert_eq!(
            project_name("/tmp/../Tune – Bass"),
            "tmpTune – Bass.baktune"
        );
        assert!(project_name(&"𐐀".repeat(100)).len() <= 255);
    }
}

/// Watch only fixed, tiny metadata. Idle windows must not wake Python, inspect
/// recordings or keep the audio engine alive for assistant activity.
#[tauri::command]
pub fn link_revision(watch_tempo: Option<bool>) -> Option<String> {
    use std::hash::{DefaultHasher, Hash, Hasher};
    #[cfg(feature = "probe")]
    let home = crate::probe_home();
    #[cfg(not(feature = "probe"))]
    let home = std::env::home_dir()?;
    let support = home.join("Library/Application Support/BakTune");
    let packs = support.join("AnalysisPacks");
    #[cfg(target_os = "macos")]
    let support = {
        #[cfg(feature = "probe")]
        let connection = std::env::var("BAKTUNE_CONNECTION").ok();
        #[cfg(not(feature = "probe"))]
        let connection = crate::lifecycle::connection();
        crate::setup::connection_path(&support, connection.as_deref())?
    };
    let base = support.join("DesktopLink");
    if base.is_symlink() || support.is_symlink() {
        return None;
    }
    let mut revision = DefaultHasher::new();
    let mut collect = |dir: &std::path::Path, name: &str| {
        if let Ok(meta) = dir.join(name).symlink_metadata()
            && meta.is_file()
        {
            name.hash(&mut revision);
            meta.len().hash(&mut revision);
            meta.modified().ok().hash(&mut revision);
            #[cfg(unix)]
            {
                use std::os::unix::fs::MetadataExt;
                meta.ino().hash(&mut revision);
            }
        }
    };
    for name in ["setup.json", "shared.json", "reply.json", "activity.json"] {
        collect(&base, name);
    }
    // A live estimate can expire outside its conversation. Only poll pack
    // metadata while the import form has an automatic tempo to display.
    if watch_tempo == Some(true) && !packs.is_symlink() {
        for name in ["active.json", "runtime.zip", "small0.onnx", "final0.onnx"] {
            collect(&packs, name);
        }
    }
    Some(format!("{:x}", revision.finish()))
}

#[cfg(all(test, unix))]
mod transport_tests {
    use super::*;
    use serde_json::json;
    const SECOND: Duration = Duration::from_secs(2);
    fn fixture(body: &str) -> io::Result<Engine> {
        let mut cmd = Command::new("/bin/sh");
        cmd.arg("-c")
            .arg(format!("echo '{{\"ready\":1}}'; read -r request; {body}"));
        Engine::spawn(cmd, SECOND)
    }
    #[test]
    fn recovers_read_once_after_exit() {
        let mut count = 0;
        let reply = Supervisor::default()
            .run(
                &json!({"action":"scan"}),
                || {
                    count += 1;
                    if count == 1 {
                        fixture("exit 9")
                    } else {
                        fixture("echo '[1,{\"tracks\":[]}]'")
                    }
                },
                SECOND,
            )
            .unwrap();
        assert_eq!(count, 2);
        assert_eq!(
            reply.body().unwrap().deserialize::<Value>().unwrap(),
            json!({"tracks":[]})
        );
    }
    #[test]
    fn no_replay_after_unconfirmed_write() {
        for action in [
            "song_export",
            "open",
            "song_save",
            "create",
            "share",
            "unknown",
        ] {
            let mut count = 0;
            assert!(
                Supervisor::default()
                    .run(
                        &json!({"action":action}),
                        || {
                            count += 1;
                            fixture("exit 9")
                        },
                        SECOND
                    )
                    .is_err()
            );
            assert_eq!(count, 1);
        }
    }
    #[test]
    fn rejects_mismatched_or_truncated_frames() {
        for body in ["echo '[2,{}]'", "printf '[1,{}]'", "echo 'oops'"] {
            assert!(fixture(body).unwrap().call(&json!({}), SECOND).is_err());
        }
        assert!(Engine::spawn(Command::new("/usr/bin/true"), SECOND).is_err());
    }
    #[test]
    fn large_sections_check_sequence_and_preserve_following_replies() {
        // Generate in the child so the fixture is independent of ARG_MAX.
        let body = r#"
        section() {
            printf '[%s,{"info":{"n":1},"audio":["' "$1"
            /usr/bin/printf '%070000d' 0
            printf '"]}]\n'
        }
        section 1
        read -r request
        echo '[2,{"error":"keep diagnostics"}]'
        read -r request
        section 3
        read -r request
        section 5
        "#;
        let mut engine = fixture(body).unwrap();
        let req = json!({"action":"song_data"});
        let reply = engine.call(&req, SECOND).unwrap();
        assert!(matches!(reply, Frame::Section(1, _)));
        let data = reply.body().unwrap().deserialize::<Value>().unwrap();
        assert_eq!(data, json!({"info":{"n":1},"audio":["0".repeat(70000)]}));
        let error = engine.call(&req, SECOND).unwrap();
        assert!(matches!(error,Frame::Json(ref v) if v["error"]=="keep diagnostics"));
        let normal = engine.call(&json!({"action":"scan"}), SECOND).unwrap();
        assert!(matches!(normal,Frame::Json(v) if v==data));
        let mismatch = engine
            .call(&json!({"action":"take_data"}), SECOND)
            .unwrap_err();
        assert_eq!(mismatch.kind(), io::ErrorKind::InvalidData);
    }

    #[test]
    fn deadlines_and_circuit_breaker() {
        let mut s = Supervisor::default();
        let req = json!({"action":"share_status"});
        for _ in 0..3 {
            let e = s
                .run(
                    &req,
                    || fixture("exec /bin/sleep 10"),
                    Duration::from_millis(40),
                )
                .unwrap_err();
            assert_eq!(e.kind(), io::ErrorKind::TimedOut);
            assert!(s.engine.is_none());
        }
        assert_eq!(
            s.run(&req, || panic!("busy loop"), SECOND)
                .unwrap_err()
                .kind(),
            io::ErrorKind::WouldBlock
        );
        s.last_failure = Some(Instant::now() - COOL_DOWN);
        assert!(s.run(&req, || fixture("echo '[1,{}]'"), SECOND).is_ok());
    }
}

#[cfg(all(test, target_os = "macos"))]
mod group_tests {
    use super::*;
    const SECOND: Duration = Duration::from_secs(2);

    // A descendant with independent pipes simulates projects._run_engine.
    // It holds an advisory lock for its lifetime so we can test that the
    // process is gone without signalling, polling or reusing its PID.
    fn nested(mode: &str) -> (Engine, std::fs::File) {
        let dir = std::env::temp_dir().join(format!("bt-group-{}-{mode}", std::process::id()));
        std::fs::create_dir(&dir).unwrap();
        let file = std::fs::File::create(dir.join("lock")).unwrap();
        let mut cmd = Command::new("/bin/sh");
        cmd.current_dir(&dir).arg("-c").arg(format!(r#"
            /usr/bin/perl -e 'open my $fh, ">>", "lock" or die; flock $fh, 2 or die; open my $out, ">", "started" or die; close $out; sleep 10' </dev/null >/dev/null &
            while [ ! -e started ]; do sleep 0.01; done
            echo '{{"ready":1}}'
            read -r request
            {mode}"#));
        let engine = Engine::spawn(cmd, SECOND).unwrap();
        std::fs::remove_dir_all(dir).unwrap();
        assert!(!free(&file));
        (engine, file)
    }
    fn free(file: &std::fs::File) -> bool {
        use std::os::fd::AsRawFd;
        unsafe { libc::flock(file.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) == 0 }
    }
    fn released(file: &std::fs::File) {
        let began = Instant::now();
        while !free(file) {
            assert!(began.elapsed() < SECOND, "orphaned analyzer");
            std::thread::sleep(Duration::from_millis(5));
        }
    }
    #[test]
    fn cleanup_after_leader_exit_and_deadline() {
        for mode in ["exit 9", "exec sleep 10"] {
            let (mut engine, file) = nested(mode);
            assert!(!engine.exited().unwrap());
            let err = engine
                .call(&Value::Null, Duration::from_millis(300))
                .unwrap_err();
            assert_eq!(
                err.kind(),
                if mode == "exit 9" {
                    io::ErrorKind::UnexpectedEof
                } else {
                    io::ErrorKind::TimedOut
                }
            );
            drop(engine);
            released(&file);
        }
    }
    #[test]
    fn cleanup_on_idle_and_shutdown() {
        let (idle, lock1) = nested("idle");
        let (closing, lock2) = nested("closing");
        drop(idle);
        released(&lock1);
        assert!(!free(&lock2));
        // Exercise shutdown on a local set of our children only. Concurrent
        // tests continue to own the actual global worker registry.
        let mut registry = Some(vec![closing.child.id()]);
        groups::close(&mut registry);
        assert!(registry.is_none());
        released(&lock2);
        drop(closing);
    }
}
