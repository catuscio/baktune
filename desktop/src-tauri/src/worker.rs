//! One local engine process. Keep its Python imports hot only while in use.
use serde_json::Value;
use std::{
    io::{self, BufRead, BufReader, Write},
    path::PathBuf,
    process::{Child, ChildStdout, Command, Stdio},
    sync::Mutex,
    time::{Duration, Instant},
};

struct Engine {
    child: Child,
    output: BufReader<ChildStdout>,
    last: Instant,
}
impl Drop for Engine {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

fn paths() -> io::Result<(PathBuf, PathBuf)> {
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
        let support = std::env::home_dir()
            .ok_or_else(|| io::Error::other("home unavailable"))?
            .join("Library/Application Support/BakTune");
        let runtime = PathBuf::from(std::fs::read_to_string(support.join("active"))?);
        if runtime.parent() != Some(&support) || runtime.is_symlink() {
            return Err(io::Error::other("Invalid installer runtime"));
        }
        let root = std::env::current_exe()?
            .parent()
            .unwrap()
            .join("../Resources/source");
        Ok((
            runtime.join(".venv/bin/python"),
            root.join("scripts/desktop_worker.py"),
        ))
    }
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
        let mut child = command
            .args(["-EsB", "-u", "-X", "utf8"])
            .arg(script)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()?;
        let output = BufReader::new(child.stdout.take().unwrap());
        Ok(Self {
            child,
            output,
            last: Instant::now(),
        })
    }
    fn call(&mut self, req: Value) -> io::Result<Value> {
        let input = self.child.stdin.as_mut().unwrap();
        serde_json::to_writer(&mut *input, &req)?;
        input.write_all(b"\n")?;
        input.flush()?;
        let mut line = String::new();
        self.output.read_line(&mut line)?;
        self.last = Instant::now();
        Ok(serde_json::from_str(&line)?)
    }
}
static WORKER: Mutex<Option<Engine>> = Mutex::new(None);
fn invoke(req: Value) -> io::Result<Value> {
    if req["action"] == "cancel" {
        return Engine::start()?.call(req);
    }
    let mut slot = WORKER
        .lock()
        .map_err(|_| io::Error::other("engine unavailable"))?;
    if slot.is_none() {
        *slot = Some(Engine::start()?);
        std::thread::spawn(|| {
            loop {
                std::thread::sleep(Duration::from_secs(10));
                if let Ok(mut engine) = WORKER.try_lock() {
                    match engine.as_ref() {
                        Some(e) if e.last.elapsed() < Duration::from_secs(40) => continue,
                        _ => {
                            *engine = None;
                            break;
                        }
                    }
                }
            }
        });
    }
    let result = slot.as_mut().unwrap().call(req);
    if result.is_err() {
        *slot = None;
    }
    result
}
#[tauri::command]
pub async fn engine(request: Value) -> Result<Value, String> {
    tauri::async_runtime::spawn_blocking(move || invoke(request))
        .await
        .map_err(|e| e.to_string())?
        .map_err(|e| {
            if e.kind() == io::ErrorKind::NotFound {
                "INSTALL".to_string()
            } else {
                e.to_string()
            }
        })
}
#[tauri::command]
pub async fn pick(kind: String) -> Option<PathBuf> {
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
            ("wav", "0.wav"),
            ("folder", "output"),
            ("wav", "1.wav"),
            ("folder", "output"),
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
                .set_file_name("Song.baktune")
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
