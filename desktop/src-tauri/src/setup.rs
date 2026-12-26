//! Direct launches manage the plugin. Only a paired agent opens the listening UI.
use crate::{
    handoff::{Client, REPOSITORY, invitation, open_page},
    setup_job as job, setup_menu as menu,
};
use job::{Job, Song};
use rfd::{FileDialog, MessageButtons, MessageDialog, MessageDialogResult};
use serde_json::{Value, json};
use std::{
    io::Write,
    path::Path,
    process::{Command, Stdio},
    sync::{Arc, Mutex},
};
use tauri::{AppHandle, Manager, Webview, WebviewUrl, WebviewWindowBuilder};

#[derive(Debug, PartialEq)]
pub enum Launch {
    Setup,
    Player,
}

pub fn connection_path(root: &Path, id: Option<&str>) -> Option<std::path::PathBuf> {
    let Some(id) = id else {
        return Some(root.to_owned());
    };
    if id.len() != 32
        || !id
            .bytes()
            .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
    {
        return None;
    }
    let scope = root.join("Connections").join(id);
    (scope.canonicalize().ok()? == scope && scope.is_dir()).then_some(scope)
}

#[cfg(all(target_os = "macos", not(feature = "probe")))]
pub fn choose_song() -> Result<Value, &'static str> {
    let home = std::env::home_dir().ok_or("Missing home directory")?;
    let runtime = std::env::var("BAKTUNE_AGENT_RUNTIME").map_err(|_| "Missing runtime")?;
    let root = home.join("Library/Application Support/BakTune");
    if job::marker(&home, "active").as_ref() != Some(&runtime)
        || Path::new(&runtime).parent() != Some(&root)
        || !Path::new(&runtime)
            .symlink_metadata()
            .is_ok_and(|m| m.is_dir())
        || !Path::new(&runtime)
            .file_name()
            .is_some_and(|n| n.as_encoded_bytes().starts_with(b"runtime."))
    {
        return Err("Invalid runtime");
    }
    let en = menu::language() == "en";
    let title = if en {
        "Select one song’s WAV folder for BakTune"
    } else {
        "박튠에서 작업할 한 곡의 WAV 폴더를 선택하세요"
    };
    let Some(path) = FileDialog::new().set_title(title).pick_folder() else {
        return Ok(json!({"cancelled":true}));
    };
    match job::inspect(&path, &home, &Job::default()) {
        Ok(song)
            if confirmed("choose", Some(&song), en)
                && job::marker(&home, "active").as_ref() == Some(&runtime) =>
        {
            Ok(json!({"selected":song.path,"identity":song.identity}))
        }
        Ok(_) => Ok(json!({"cancelled":true})),
        Err(issue) => Ok(json!({"issue":issue})),
    }
}

#[cfg(any(test, not(feature = "probe")))]
fn route(
    player: bool,
    scope: Option<&str>,
    paired: Option<&Path>,
    home: &Path,
) -> Result<Launch, &'static str> {
    route_for(
        player,
        scope,
        paired,
        home,
        std::env::var("BAKTUNE_CONNECTION").ok().as_deref(),
    )
}

#[cfg(any(test, not(feature = "probe")))]
pub(crate) fn route_for(
    player: bool,
    scope: Option<&str>,
    paired: Option<&Path>,
    home: &Path,
    name: Option<&str>,
) -> Result<Launch, &'static str> {
    if !player && scope.is_none() && paired.is_none() {
        return Ok(Launch::Setup);
    }
    if player
        && let Some(scope) = scope
        && let Some(active) = job::marker(home, "active")
    {
        let root = home.join("Library/Application Support/BakTune");
        let runtime = Path::new(&active);
        let folder = connection_path(&root, name)
            .ok_or("Invalid session")?
            .join("folder.txt");
        if Some(runtime) == paired
            && runtime.parent() == Some(&root)
            && runtime
                .file_name()
                .is_some_and(|n| n.as_encoded_bytes().starts_with(b"runtime."))
            && runtime.symlink_metadata().is_ok_and(|m| m.is_dir())
            && (scope == "demo" || Path::new(scope).is_absolute())
            && folder
                .symlink_metadata()
                .is_ok_and(|m| m.is_file() && m.len() <= 16384)
            && std::fs::read_to_string(folder)
                .is_ok_and(|selected| selected == if scope == "demo" { "" } else { scope })
        {
            return Ok(Launch::Player);
        }
    }
    Err("Ask your connected agent to open BakTune.")
}

// Use the existing agent pairing without changing its folder or selecting a
// project on the agent's behalf. The player owns the picker and recent list.
#[cfg(any(not(feature = "probe"), test))]
fn library_pair(home: &Path) -> Option<(String, String)> {
    let active = job::marker(home, "active")?;
    let root = home.join("Library/Application Support/BakTune");
    let file = root.join("folder.txt");
    if !file
        .symlink_metadata()
        .is_ok_and(|m| m.is_file() && m.len() <= 16384)
    {
        return None;
    }
    let selected = std::fs::read_to_string(file).ok()?;
    let scope = if selected.is_empty() {
        "demo".to_string()
    } else {
        selected
    };
    route(true, Some(&scope), Some(Path::new(&active)), home).ok()?;
    if !Path::new(&active).join(".venv/bin/python").is_file() {
        return None;
    }
    Some((active, scope))
}

#[cfg(not(feature = "probe"))]
fn open_library(app: &AppHandle, home: &Path, recent: bool) -> Result<(), &'static str> {
    let (active, scope) = library_pair(home).ok_or("Connect the plugin first")?;
    crate::lifecycle::library(
        app,
        active,
        scope,
        if recent { "recent" } else { "sessions" }.into(),
    )
}

pub fn launch() -> Result<Launch, &'static str> {
    #[cfg(feature = "probe")]
    {
        let _ = crate::probe_home();
        Ok(if std::env::args_os().any(|a| a == "--setup-probe") {
            Launch::Setup
        } else {
            Launch::Player
        })
    }
    #[cfg(not(feature = "probe"))]
    {
        if std::env::args_os().any(|a| a == "--setup-probe" || a == "--probe-only") {
            return Err("This build has no test controls.");
        }
        route(
            std::env::args_os().any(|a| a == "--player"),
            crate::paired_scope().as_deref(),
            std::env::var_os("BAKTUNE_AGENT_RUNTIME")
                .as_deref()
                .map(Path::new),
            &std::env::home_dir().ok_or("Missing home directory")?,
        )
    }
}

#[derive(Default)]
pub(crate) struct Session {
    pub updating: bool,
    pub opening: bool,
    repair_failed: bool,
    player: bool,
    restore: Option<String>,
    pub(crate) job: Option<Arc<Job>>,
    activated: Option<String>,
}
impl Session {
    #[cfg(any(test, not(feature = "probe")))]
    pub(crate) fn opened_player(&mut self) {
        self.player = true;
    }
    fn can_manage(&self, host: &str, action: &str) -> bool {
        self.can_change_installation(host)
            || (host == "main"
                && !self.opening
                && !self.updating
                && self.job.is_none()
                && matches!(action, "analysis_packs" | "connect" | "terminal"))
    }
    fn can_change_installation(&self, host: &str) -> bool {
        host == "setup" && !self.player && !self.opening && !self.updating && self.job.is_none()
    }
}

pub(crate) type Shared = Mutex<Session>;

pub fn busy(app: &AppHandle) -> bool {
    app.state::<Shared>()
        .lock()
        .map(|s| s.updating || s.opening || s.job.is_some())
        .unwrap_or(true)
}

fn confirmed(action: &str, song: Option<&Song>, en: bool) -> bool {
    let t = |ko, english| if en { english } else { ko };
    let (title, detail) = match (action, song) {
        ("folder" | "choose", Some(song)) => (
            if action == "choose" {
                t(
                    "이 AI 연결에서 이 폴더를 사용할까요?",
                    "Use this folder for this assistant connection?",
                )
            } else {
                t(
                    "이 폴더를 모든 박튠 연결에 사용할까요?",
                    "Use this folder for all BakTune connections?",
                )
            },
            format!(
                "{}\n{}\n\n{}",
                song.path.display(),
                if en {
                    format!("WAV files including subfolders · {}", song.count)
                } else {
                    format!("하위 폴더 포함 WAV {}개", song.count)
                },
                t(
                    "녹음은 Mac에 남아요. 파일명과 분석 결과는 AI 서비스로 전송될 수 있어요.",
                    "Audio stays on this Mac. Filenames and measurements may reach your AI provider."
                )
            ),
        ),
        ("demo", None) => (
            t(
                "모든 박튠 연결을 예제 전용으로 변경할까요?",
                "Switch all BakTune connections to the example only?",
            ),
            String::new(),
        ),
        ("remove", None) => (
            t(
                "모든 박튠 연결과 설치 파일을 제거할까요?",
                "Disconnect all clients and uninstall BakTune?",
            ),
            t(
                "녹음, 비교본, 설정 백업과 수정한 스킬은 남아요. 분석 팩 파일은 보관하고 재설치 후 직접 켜야 해요.",
                "Recordings, comparisons, settings backups and modified skills are kept. Analysis pack files remain on this Mac. Enable them again after reinstalling.",
            )
            .into(),
        ),
        ("update", None) => (
            t(
                "AI 연결을 갱신할까요?",
                "Refresh AI connections?",
            ),
            t(
                "앱 버전과 녹음 폴더, AI 설정은 그대로 유지해요.",
                "Your app version, recording folder and AI settings stay the same.",
            )
            .into(),
        ),
        _ => return false,
    };
    let submit = if action == "remove" {
        t("제거", "Remove")
    } else {
        t("계속", "Continue")
    };
    // Keep Cancel first, including for Return on the removal alert.
    MessageDialog::new()
        .set_title(title)
        .set_description(detail)
        .set_buttons(MessageButtons::OkCancelCustom(
            t("취소", "Cancel").into(),
            submit.into(),
        ))
        .show()
        == MessageDialogResult::Custom(submit.into())
}

fn copy_prompt(text: &str) -> bool {
    if text.is_empty() || text.chars().count() > 300 || text.chars().any(char::is_control) {
        return false;
    }
    if cfg!(feature = "probe") {
        // A UI smoke test must never replace the musician's clipboard.
        return text.contains("BakTune") || text.contains("박튠");
    }
    let Ok(mut child) = Command::new("/usr/bin/pbcopy")
        .env_clear()
        .env("LANG", "en_US.UTF-8")
        .stdin(Stdio::piped())
        .spawn()
    else {
        return false;
    };
    let written = child
        .stdin
        .take()
        .is_some_and(|mut input| input.write_all(text.as_bytes()).is_ok());
    child.wait().is_ok_and(|s| s.success()) && written
}

#[cfg(feature = "probe")]
fn fixture(action: &str, home: &Path, task: &Job) -> Value {
    if matches!(action, "connect" | "terminal") {
        return json!({"status":"done","registered":true});
    }
    if action == "demo" {
        return json!({"status":"done"});
    }
    assert_eq!(action, "folder");
    let folder = home.join("Paper Lanterns");
    let first = std::fs::create_dir(&folder).is_ok();
    if !first {
        let stems = folder.join("stems");
        std::fs::create_dir_all(&stems).unwrap();
        for name in ["Drums.wav", "Guitar.WAV", "Bass.Wav"] {
            std::fs::write(stems.join(name), [1]).unwrap();
        }
    }
    match job::inspect(&folder, home, task) {
        Ok(s) => {
            json!({"status":"done","count":s.count,"song":"Paper Lanterns","analysisOnly":true})
        }
        Err(issue) => json!({"status":"failed","issue":issue,"song":"Empty song"}),
    }
}

fn execute(
    home: &Path,
    resources: &Path,
    action: &str,
    clients: &[String],
    en: bool,
    task: &Job,
    live: bool,
) -> Value {
    #[cfg(feature = "probe")]
    if home == crate::probe_home() {
        return fixture(action, home, task);
    }
    if matches!(action, "connect" | "terminal") {
        if action == "connect" && !Client::from_key(&clients[0]).is_some_and(Client::installed) {
            return json!({"status":"missing"});
        }
        return job::connect(resources, home, action, clients, task, live);
    }
    let song = if action == "folder" {
        let title = if en {
            "Choose the folder containing one song’s WAV files."
        } else {
            "한 곡의 WAV 파일을 모아 둔 폴더를 선택하세요."
        };
        let Some(path) = FileDialog::new().set_title(title).pick_folder() else {
            return json!({});
        };
        match job::inspect(&path, home, task) {
            Ok(song) => Some(song),
            Err("stopped") => return json!({"status":"stopped"}),
            Err(issue) => {
                return json!({"status":"failed","issue":issue,"song":path.file_name().and_then(|n| n.to_str())});
            }
        }
    } else {
        None
    };
    if task.stopped() {
        return json!({"status":"stopped"});
    }
    if !confirmed(action, song.as_ref(), en) {
        return json!({});
    }
    job::install(resources, home, action, clients, song.as_ref(), task)
}

fn valid_resume_token(token: &str) -> bool {
    token.len() == 64 && token.bytes().all(|b| b.is_ascii_hexdigit())
}

#[test]
fn update_requires_a_project_token() {
    assert!(valid_resume_token(&"ab".repeat(32)));
    for invalid in ["1", "recent", "idle", "../song.baktune", &"z".repeat(64)] {
        assert!(!valid_resume_token(invalid));
    }
}

#[tauri::command]
pub(crate) async fn open_home(
    window: Webview,
    en: bool,
    dark: bool,
    restore: String,
) -> Result<(), &'static str> {
    if window.label() != "main" {
        return Err("Invalid player");
    }
    let host = window.window();
    if let Some(home) = host.get_webview("setup") {
        return home.set_focus().map_err(|_| "Cannot focus home");
    }
    let label = match restore.as_str() {
        "idle" => "idle",
        token if valid_resume_token(token) => "recent",
        _ => "blocked",
    };
    window
        .app_handle()
        .state::<Shared>()
        .lock()
        .map_err(|_| "Setup unavailable")?
        .restore = (label != "blocked").then_some(restore);
    let restore = label;
    let lang = if en { "en" } else { "ko" };
    let mode = if dark { "dark" } else { "light" };
    let view = tauri::webview::WebviewBuilder::new("setup", WebviewUrl::App("connect.html".into()))
        .incognito(true)
        .auto_resize()
        .initialization_script(format!(
            "window.bakReturn=true;window.bakRestore='{restore}';window.bakLanguage='{lang}';window.bakTheme='{mode}';"
        ))
        .on_navigation(local_setup)
        .on_new_window(|_, _| tauri::webview::NewWindowResponse::Deny);
    let size = window.size().map_err(|_| "Cannot size home")?;
    let child = host
        .add_child(view, tauri::PhysicalPosition::new(0, 0), size)
        .map_err(|_| "Cannot open home")?;
    let _ = child.set_focus();
    Ok(())
}

fn pack_action(args: &[String]) -> Result<(&str, &str), &'static str> {
    let [op, key] = args else {
        return Err("Expected operation and analysis pack");
    };
    let pair = (op.as_str(), key.as_str());
    match pair {
        ("list", "")
        | ("import" | "remove" | "download", "runtime" | "small" | "full" | "guitar")
        | ("import" | "remove" | "enable" | "disable", "drums")
        | ("enable" | "disable", "small" | "full" | "guitar" | "ensemble" | "bass") => Ok(pair),
        _ => Err("Invalid pack operation"),
    }
}

fn analysis_packs(home: &Path, clients: &[String], en: bool) -> Result<Value, &'static str> {
    let (op, key) = pack_action(clients)?;
    let (python, worker) = crate::worker::paths().map_err(|_| "Missing runtime")?;
    let mut command = Command::new(python);
    command
        .env("HOME", home)
        .arg("-EsB")
        .arg(worker.with_file_name("model_packs.py"))
        .args([op, key]);
    if op == "import" {
        let extensions: &[&str] = match key {
            "runtime" => &["zip"],
            "drums" => &["onnx", "zip"],
            _ => &["onnx"],
        };
        let Some(path) = FileDialog::new()
            .set_title(if en {
                "Choose a BakTune analysis pack"
            } else {
                "박튠 분석 팩 선택"
            })
            .add_filter("BakTune", extensions)
            .pick_file()
        else {
            return Ok(json!({"cancelled":true}));
        };
        command.arg(path);
    }
    let output = command
        .stdin(Stdio::null())
        .stderr(Stdio::null())
        .output()
        .map_err(|_| "Pack manager unavailable")?;
    if !output.status.success() {
        return Err("Analysis pack operation failed");
    }
    serde_json::from_slice(&output.stdout).map_err(|_| "Invalid analysis pack response")
}

#[test]
fn only_known_pack_actions_are_allowed() {
    let valid = |op: &str, key: &str| pack_action(&[op.into(), key.into()]).is_ok();
    assert!(valid("list", "") && valid("enable", "small") && valid("import", "runtime"));
    assert!(
        !valid("list", "guitar") && !valid("enable", "runtime") && !valid("import", "/tmp/model")
    );
    for key in ["runtime", "small", "full", "guitar"] {
        assert!(valid("download", key));
    }
    for op in ["import", "remove", "enable", "disable"] {
        assert!(valid(op, "drums"));
    }
    assert!(!valid("download", "drums"));
    for mode in ["ensemble", "bass"] {
        assert!(valid("enable", mode) && valid("disable", mode));
        for op in ["download", "import", "remove"] {
            assert!(!valid(op, mode));
        }
    }
    assert!(!valid("download", "https://example.org/pack") && !valid("--help", ""));
    assert!(pack_action(&["import".into(), "full".into(), "/tmp/file".into()]).is_err());
}

#[tauri::command]
pub(crate) async fn setup_request(
    window: Webview,
    action: String,
    clients: Vec<String>,
    en: bool,
    prompt: String,
) -> Result<Value, &'static str> {
    if window.label() != "setup" || !window.url().is_ok_and(|u| local_setup(&u)) {
        return Err("Invalid setup window");
    }
    let app = window.app_handle();
    #[cfg(feature = "probe")]
    let home = crate::probe_home();
    #[cfg(not(feature = "probe"))]
    let home = std::env::home_dir().ok_or("Missing home directory")?;
    let state = app.state::<Shared>();
    let session = || state.lock().map_err(|_| "Setup unavailable");
    if window.window().label() == "main" && matches!(action.as_str(), "language" | "dark" | "light")
    {
        let value = if action == "language" {
            if en { "en" } else { "ko" }
        } else {
            &action
        };
        if let Some(player) = app.get_webview("main") {
            let _ = player.eval(format!("window.bakDisplayChange?.('{value}')"));
        }
    }
    match action.as_str() {
        "notices" if clients.is_empty() && prompt.is_empty() => {
            let path = app
                .path()
                .resource_dir()
                .map_err(|_| "Missing app resources")?
                .join("THIRD-PARTY-NOTICES.txt");
            let text = std::fs::read_to_string(path).map_err(|_| "Missing notices")?;
            return Ok(json!({"notices":text}));
        }
        "check_update"
            if window.window().label() == "main" && clients.is_empty() && prompt.is_empty() =>
        {
            let resume = {
                let mut s = session()?;
                if s.opening || s.updating || s.job.is_some() {
                    return Err("Setup busy");
                }
                let resume = s.restore.clone().ok_or("Save this session first")?;
                s.updating = true;
                resume
            };
            let handle = app.clone();
            let result = tauri::async_runtime::spawn_blocking(move || {
                menu::player_update(&handle, en, &resume)
            })
            .await;
            if !result.as_ref().is_ok_and(|done| *done) {
                session()?.updating = false;
            }
            return result.map(|_| json!({})).map_err(|_| "Update failed");
        }
        "analysis_packs" if prompt.is_empty() => {
            pack_action(&clients)?;
            {
                let mut s = session()?;
                if !s.can_manage(window.window().label(), &action) {
                    return Err("Analysis pack management is busy");
                }
                s.job = Some(Arc::new(Job::default()));
            }
            let result =
                tauri::async_runtime::spawn_blocking(move || analysis_packs(&home, &clients, en))
                    .await;
            session()?.job = None;
            return result.map_err(|_| "Analysis pack operation failed")?;
        }
        "resume" if window.window().label() == "main" && !busy(app) => {
            let player = app.get_webview("main").ok_or("Missing player")?;
            window.close().map_err(|_| "Could not return to player")?;
            let _ = player.show();
            let _ = player.set_focus();
            let _ = player.eval("window.bakResume?.()");
            return Ok(json!({"opened": true}));
        }
        "dark" | "light" => {
            let dark = action == "dark";
            if !cfg!(feature = "probe") {
                menu::set_theme(dark);
            }
            let _ = window.window().set_theme(Some(if dark {
                tauri::Theme::Dark
            } else {
                tauri::Theme::Light
            }));
            return Ok(json!({}));
        }
        "language" => {
            if !cfg!(feature = "probe") {
                menu::set_language(app, en);
            }
            return Ok(json!({}));
        }
        "detect" => {
            // React has mounted. The updater keeps this instance hidden until
            // it commits the connection refresh. EOF means abandon startup.
            static STARTED: std::sync::atomic::AtomicBool =
                std::sync::atomic::AtomicBool::new(false);
            if !cfg!(feature = "probe")
                && std::env::args_os().any(|a| a == "--await-update")
                && !STARTED.swap(true, std::sync::atomic::Ordering::AcqRel)
            {
                let handle = app.clone();
                std::thread::spawn(move || {
                    use std::io::Read;
                    if writeln!(std::io::stdout(), "BAKTUNE_MOUNTED").is_err() {
                        handle.exit(1);
                        return;
                    }
                    let mut signal = [0; 1];
                    if std::io::stdin().read_exact(&mut signal).is_err() || signal != [b'1'] {
                        handle.exit(1);
                        return;
                    }
                    let target = handle.clone();
                    let _ = handle.run_on_main_thread(move || {
                        if let Ok(mut current) = target.state::<Shared>().lock() {
                            current.updating = false;
                        } else {
                            target.exit(1);
                            return;
                        }
                        let _ = menu::attach(&target, en);
                        if let Some(view) = target.get_webview_window("setup") {
                            let _ = view.show();
                            let _ = view.set_focus();
                            #[cfg(not(feature = "probe"))]
                            if let Ok(token) = std::env::var("BAKTUNE_RESUME_SAVED")
                                && valid_resume_token(&token)
                                && let Some(home) = std::env::home_dir()
                            {
                                std::thread::spawn(move || {
                                    if let Some((active, scope)) = library_pair(&home) {
                                        let _ = crate::lifecycle::library(
                                            &target,
                                            active,
                                            scope,
                                            format!("restore:{token}"),
                                        );
                                    }
                                });
                            }
                        }
                    });
                });
            }
            // Hide only after the new view has mounted. Keep its editor intact.
            if window.window().label() == "main"
                && let Some(player) = app.get_webview("main")
            {
                let _ = player.hide();
            }
            let detected = if cfg!(feature = "probe") {
                if home.join(".client").is_file() {
                    vec!["codex".to_owned(), "desktop".to_owned()]
                } else {
                    vec!["codex".to_owned()]
                }
            } else {
                ["codex", "desktop"]
                    .into_iter()
                    .filter(|key| Client::from_key(key).is_some_and(Client::installed))
                    .map(str::to_owned)
                    .collect()
            };
            return Ok(json!({
                "detected": detected, "prompt": invitation(en),
                "repairFailed": session()?.repair_failed
            }));
        }
        "repository" if clients.is_empty() && prompt.is_empty() => {
            #[cfg(feature = "probe")]
            std::fs::write(home.join(".repository"), REPOSITORY)
                .map_err(|_| "missing test home")?;
            return Ok(json!({"opened":open_page(REPOSITORY)}));
        }
        "download" if clients.len() == 1 => {
            let target = Client::from_key(&clients[0]).ok_or("Unknown desktop app")?;
            #[cfg(feature = "probe")]
            std::fs::write(home.join(".client"), b"").map_err(|_| "missing test home")?;
            return Ok(json!({"opened":target.download()}));
        }
        "sessions" | "recent"
            if window.window().label() == "setup"
                && !busy(app)
                && clients.is_empty()
                && prompt.is_empty() =>
        {
            #[cfg(not(feature = "probe"))]
            open_library(app, &home, action == "recent")?;
            #[cfg(feature = "probe")]
            std::fs::write(home.join(".library"), &action).map_err(|_| "Missing probe home")?;
            return Ok(json!({"opened":true}));
        }
        "copy" => return Ok(json!({"copied":copy_prompt(&prompt)})),
        "status" => {
            let active = session()?.activated.clone();
            let verified = active.is_some()
                && active == job::marker(&home, "active")
                && active == job::marker(&home, "player-ready");
            return Ok(json!({"verified":verified, "progress":job::latest_progress(&home)}));
        }
        "stop" => {
            if let Some(task) = &session()?.job {
                task.stop();
            }
            return Ok(json!({}));
        }
        _ if !job::valid(&action, &clients) => return Err("Invalid setup request"),
        _ => {}
    }
    #[cfg(feature = "probe")]
    let resources = home.clone();
    #[cfg(not(feature = "probe"))]
    let resources = app
        .path()
        .resource_dir()
        .map_err(|_| "Missing app resources")?;
    let task = Arc::new(Job::default());
    {
        let mut s = session()?;
        // Re-check under the same lock used by player startup. An old
        // setup webview may still have IPC queued during its teardown.
        if !s.can_manage(window.window().label(), &action) {
            return Err("Close the player before changing connections");
        }
        s.job = Some(task.clone());
        s.activated = None;
    }
    let live = window.window().label() == "main";
    let result = tauri::async_runtime::spawn_blocking(move || {
        let mut reply = execute(&home, &resources, &action, &clients, en, &task, live);
        if action == "connect" && !task.stopped() {
            Client::from_key(&clients[0])
                .expect("validated client")
                .start(&mut reply, en);
        }
        let active = if reply["status"] == "done" {
            job::marker(&home, "active")
        } else {
            None
        };
        (reply, active)
    })
    .await;
    let mut session = session()?;
    session.job = None;
    let (reply, active) = result.map_err(|_| "Setup failed")?;
    if reply["status"] == "done" {
        session.repair_failed = false;
    }
    session.activated = active;
    Ok(reply)
}

pub(crate) fn local_setup(url: &tauri::Url) -> bool {
    url.as_str() == "tauri://localhost/connect.html"
}

#[cfg(feature = "probe")]
#[tauri::command]
fn setup_report(message: String) {
    // Reproduce the chat marker in this probe's private home. The real status
    // reader and the WebView polling path must agree before the next step.
    if let Some(stage) = message.strip_prefix("STAGE ") {
        let root = crate::probe_home().join("Library/Application Support/BakTune");
        let runtime = root.join("runtime.probe");
        let session = root.join("Connections").join("a".repeat(32));
        if stage == "disconnect" {
            std::fs::remove_file(session.join("folder.txt")).unwrap();
        } else if stage == "finish" {
            std::fs::remove_file(root.join("active")).unwrap();
        } else {
            std::fs::create_dir_all(&runtime).unwrap();
            std::fs::create_dir_all(&session).unwrap();
            std::fs::write(root.join("active"), runtime.as_os_str().as_encoded_bytes()).unwrap();
            std::fs::write(session.join("folder.txt"), "private song").unwrap();
            std::fs::write(session.join("progress"), format!("runtime.probe\n{stage}")).unwrap();
        }
        return;
    }
    println!("{message}");
    std::process::exit(if message.starts_with("PASS ") { 0 } else { 2 });
}

pub(crate) fn draft_only() -> bool {
    !cfg!(feature = "probe") && std::env::args_os().any(|arg| arg == "--feedback-draft")
}

#[cfg(not(feature = "probe"))]
#[tauri::command]
fn dismiss_feedback(app: AppHandle) {
    if draft_only() {
        app.exit(0);
    }
}

pub fn run(mut context: tauri::Context<tauri::Wry>) {
    let player = &context.config().app.windows[0];
    let size = (player.width, player.height);
    context.config_mut().app.windows[0].create = false;
    let probe = cfg!(feature = "probe");
    let draft = draft_only();
    let waiting = !probe && !draft && std::env::args_os().any(|a| a == "--await-update");
    #[cfg(feature = "probe")]
    let show_probe = crate::probe_home().join(".preview").is_file();
    #[cfg(not(feature = "probe"))]
    let show_probe = false;
    let (width, height) = if probe && !show_probe {
        (820., 620.)
    } else {
        size
    };
    let en = if probe {
        std::env::args_os().any(|a| a == "--english")
    } else {
        menu::language() == "en"
    };
    // The profile lock is held before a normal launch repairs an existing
    // installation. An updater or a private draft owns its own handshake.
    #[cfg(not(feature = "probe"))]
    let repair_failed = !waiting && !draft && crate::migration::repair().is_err();
    #[cfg(feature = "probe")]
    let repair_failed = false;
    let builder = tauri::Builder::default().manage(Mutex::new(Session {
        updating: waiting,
        repair_failed,
        ..Session::default()
    }));
    #[cfg(feature = "probe")]
    let builder = builder.invoke_handler(tauri::generate_handler![
        setup_request,
        crate::orb_palette,
        setup_report,
        crate::snapshot::snapshot
    ]);
    #[cfg(not(feature = "probe"))]
    // A draft uses its own short-lived process and never owns the installation
    // lock. Do not register setup, player, engine or update actions here.
    let builder = if draft {
        builder.invoke_handler(tauri::generate_handler![
            crate::feedback::feedback_draft,
            crate::feedback::feedback_enabled,
            crate::feedback::submit_feedback,
            dismiss_feedback
        ])
    } else {
        builder
            .invoke_handler(crate::commands())
            .on_menu_event(crate::player_menu::handle)
            .plugin(
                tauri::plugin::Builder::<tauri::Wry>::new("home")
                    .js_init_script("window.bakHome=true;")
                    .build(),
            )
    };
    let app = builder
        .setup(move |app| {
            if !probe && !waiting && !draft {
                menu::attach(app.handle(), en)?;
            }
            let lang = if en { "en" } else { "ko" };
            let mode = if probe { "system" } else { menu::theme() };
            let palette = menu::orb_palette();
            menu::apply_icon(palette);
            let window =
                WebviewWindowBuilder::new(app, "setup", WebviewUrl::App("connect.html".into()))
                    .title("BakTune")
                    .hidden_title(true)
                    .theme(match mode {
                        "light" => Some(tauri::Theme::Light),
                        "dark" => Some(tauri::Theme::Dark),
                        _ => None,
                    })
                    .incognito(true)
                    .visible(!waiting && (!probe || show_probe))
                    .center()
                    .inner_size(width, height)
                    .min_inner_size(820., 620.)
                    .initialization_script(format!(
                        "window.bakDraftOnly={draft};window.bakLanguage='{lang}';window.bakTheme='{mode}';window.bakOrbPalette='{palette}';"
                    ))
                    .on_navigation(local_setup)
                    .on_new_window(|_, _| tauri::webview::NewWindowResponse::Deny);
            #[cfg(feature = "probe")]
            let window = window
                .background_throttling(tauri::utils::config::BackgroundThrottlingPolicy::Disabled)
                .on_page_load(move |web, payload| {
                    if matches!(payload.event(), tauri::webview::PageLoadEvent::Finished) {
                        let script = if show_probe {
                            include_str!("../../connect-preview.js")
                        } else {
                            include_str!("../../connect-probe.js")
                        };
                        web.eval(script).expect("Setup probe injection");
                    }
                });
            window.build()?;
            #[cfg(not(feature="probe"))]
            if !draft { crate::lifecycle::listen(app.handle()); }
            Ok(())
        })
        .on_window_event(|window, event| {
            if let tauri::WindowEvent::DragDrop(tauri::DragDropEvent::Drop { paths, .. }) = event
                && window.label() == "main"
                && let Some(first) = paths.first().filter(|p| p.is_dir())
                && let Ok(path) = serde_json::to_string(first)
                && let Some(web) = window.get_webview_window("main")
            {
                let _ = web.eval(format!("window.acceptFolder?.({path})"));
            }
            if let tauri::WindowEvent::CloseRequested { api, .. } = event
                && (busy(window.app_handle()) || crate::flush_editor(window.app_handle()))
            {
                api.prevent_close();
            }
        })
        .build(context)
        .expect("Could not open BakTune setup");
    app.run(|app, event| {
        if matches!(event, tauri::RunEvent::Exit) {
            crate::worker::shutdown();
        }
        if let tauri::RunEvent::ExitRequested {
            api, code: None, ..
        } = event
            && (busy(app) || crate::flush_editor(app))
        {
            api.prevent_exit();
        }
    });
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;

    #[test]
    fn embedded_home_allows_only_live_actions_and_rejects_retiring_views() {
        let mut state = Session::default();
        assert!(state.can_change_installation("setup"));
        assert!(!state.can_change_installation("main"));
        state.opening = true;
        assert!(!state.can_change_installation("setup"));
        state.opened_player();
        state.opening = false;
        assert!(!state.can_change_installation("setup"));
        assert!(!state.can_change_installation("main"));
        for op in ["analysis_packs", "connect", "terminal"] {
            assert!(state.can_manage("main", op));
            assert!(!state.can_manage("setup", op));
            state.updating = true;
            assert!(!state.can_manage("main", op));
            state.updating = false;
            state.job = Some(Arc::new(Job::default()));
            assert!(!state.can_manage("main", op));
            state.job = None;
        }
        for op in ["remove", "folder", "demo", "update", "other"] {
            assert!(!state.can_manage("main", op));
        }
    }

    #[test]
    fn direct_launch_and_paired_agent_are_separate() {
        let home = std::env::temp_dir().join(format!("baktune-route-{}", std::process::id()));
        fs::create_dir(&home).unwrap();
        let root = home.join("Library/Application Support/BakTune");
        let runtime = root.join("runtime.test");
        fs::create_dir_all(&runtime).unwrap();
        assert_eq!(super::route(false, None, None, &home), Ok(Launch::Setup));
        let route = |flag, scope, dir: &Path| super::route(flag, scope, Some(&runtime), dir);
        assert!(route(false, Some("demo"), &home).is_err());
        assert!(route(true, None, &home).is_err());
        assert!(route(true, Some("demo"), &home).is_err());
        fs::write(root.join("active"), runtime.as_os_str().as_encoded_bytes()).unwrap();
        let selected = root.join("folder.txt");
        fs::write(&selected, b"").unwrap();
        assert_eq!(route(true, Some("demo"), &home), Ok(Launch::Player));
        assert!(super::route(true, Some("demo"), Some(&root.join("runtime.old")), &home).is_err());
        assert!(super::library_pair(&home).is_none());
        fs::create_dir_all(runtime.join(".venv/bin")).unwrap();
        fs::write(runtime.join(".venv/bin/python"), "").unwrap();
        assert_eq!(super::library_pair(&home).unwrap().1, "demo");
        fs::write(&selected, "/Song A").unwrap();
        assert_eq!(super::library_pair(&home).unwrap().1, "/Song A");
        assert!(route(true, Some("demo"), &home).is_err());
        assert!(route(true, Some("/Song B"), &home).is_err());
        assert_eq!(route(true, Some("/Song A"), &home), Ok(Launch::Player));
        fs::remove_file(&selected).unwrap();
        fs::write(home.join("other"), "/Song A").unwrap();
        std::os::unix::fs::symlink(home.join("other"), &selected).unwrap();
        assert!(route(true, Some("/Song A"), &home).is_err());
        assert!(super::library_pair(&home).is_none());
        fs::remove_dir_all(home).unwrap();
    }

    #[test]
    fn only_the_setup_entry_point_can_request_installation() {
        assert!(local_setup(
            &"tauri://localhost/connect.html".parse().unwrap()
        ));
        for url in [
            "tauri://localhost/index.html",
            "tauri://localhost/connect.html?data",
            "https://localhost/connect.html",
            "tauri://other/connect.html",
        ] {
            assert!(!local_setup(&url.parse().unwrap()));
        }
    }
}
