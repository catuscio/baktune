mod feedback;
#[cfg(target_os = "macos")]
mod handoff;
#[cfg(all(target_os = "macos", not(feature = "probe")))]
mod lifecycle;
#[cfg(all(target_os = "macos", any(test, not(feature = "probe"))))]
mod migration;
#[cfg(target_os = "macos")]
mod player_menu;
mod review;
#[cfg(target_os = "macos")]
mod setup;
#[cfg(target_os = "macos")]
mod setup_job;
#[cfg(target_os = "macos")]
mod setup_menu;
#[cfg(all(feature = "probe", target_os = "macos"))]
mod snapshot;
mod worker;
use serde_json::Value;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};

// The player has one window. Give its number field a chance to commit on
// blur, then let the editor finish the last local write before terminating.
static EDITOR_OPEN: AtomicBool = AtomicBool::new(false);

#[tauri::command]
fn player_editor(
    app: tauri::AppHandle,
    open: bool,
    can_save: bool,
    idle: Option<bool>,
    en: bool,
) -> Result<(), String> {
    #[cfg(all(target_os = "macos", not(feature = "probe")))]
    lifecycle::IDLE.store(idle == Some(true) && !open, Ordering::Release);
    let _ = idle;
    EDITOR_OPEN.store(open, Ordering::Release);
    #[cfg(target_os = "macos")]
    player_menu::update(&app, can_save, en).map_err(|e| e.to_string())?;
    #[cfg(not(target_os = "macos"))]
    let _ = (app, can_save, en);
    Ok(())
}

fn flush_editor(app: &tauri::AppHandle) -> bool {
    #[cfg(target_os = "macos")]
    let view = tauri::Manager::get_webview(app, "main");
    #[cfg(not(target_os = "macos"))]
    let view = tauri::Manager::get_webview_window(app, "main");
    EDITOR_OPEN.load(Ordering::Acquire)
        && view.is_some_and(|web| {
            web.eval("window.finishBakTune ? window.finishBakTune() : window.__TAURI__.core.invoke('finish_player')")
                .is_ok()
        })
}

#[tauri::command]
fn finish_player(app: tauri::AppHandle) {
    EDITOR_OPEN.store(false, Ordering::Release);
    app.exit(0);
}

fn directory() -> Result<PathBuf, String> {
    #[cfg(feature = "probe")]
    let home = probe_home();
    #[cfg(not(feature = "probe"))]
    let home = std::env::home_dir().ok_or("no home directory")?;
    Ok(home.join("Library/Application Support/BakTune/Paper Lanterns.baktune/decisions"))
}
#[tauri::command]
fn load_review() -> Result<Value, String> {
    review::read(&directory()?).map_err(|e| e.to_string())
}
#[tauri::command]
fn choose(revision: u64, section: u8, row: Value) -> Result<Value, String> {
    review::save(&directory()?, revision, section, row).map_err(|e| e.to_string())
}
#[cfg(feature = "probe")]
fn probe_home() -> PathBuf {
    let p = PathBuf::from(std::env::var_os("BAKTUNE_PROBE_HOME").expect("use a disposable home"));
    #[cfg(windows)]
    let base = std::env::temp_dir();
    #[cfg(not(windows))]
    let base = PathBuf::from("/private/tmp");
    assert!(p.starts_with(base) && p.join(".probe").is_file());
    p
}

#[cfg(feature = "probe")]
#[tauri::command]
fn fixture() -> Option<PathBuf> {
    std::env::var_os("BAKTUNE_SONG_PROBE").map(|_| probe_home())
}
#[cfg(feature = "probe")]
#[tauri::command]
fn review_fixture() -> Option<PathBuf> {
    let project = probe_home().join("QA.baktune");
    project.is_dir().then_some(project)
}
#[cfg(feature = "probe")]
#[tauri::command]
fn report(message: String) {
    println!("PROBE {message}");
}

#[cfg(feature = "probe")]
#[tauri::command]
fn close_probe(window: tauri::Window) {
    window.close().expect("close the disposable player");
}

#[cfg(feature = "probe")]
#[tauri::command]
fn live_case() -> (&'static str, &'static str) {
    let language = if std::env::var("BAKTUNE_LIVE_PROBE").as_deref() == Ok("ko") {
        "ko"
    } else {
        "en"
    };
    let part = match std::env::var("BAKTUNE_LIVE_PART").as_deref() {
        Ok("bass") => "bass",
        Ok("guitar") => "guitar",
        _ => "drums",
    };
    (language, part)
}

#[tauri::command]
fn agent_scope() -> Option<String> {
    #[cfg(all(target_os = "macos", not(feature = "probe")))]
    if let Some(scope) = lifecycle::scope() {
        return Some(scope);
    }
    if std::env::args_os().any(|a| a == "--recent") {
        return Some("recent".into());
    }
    if std::env::args_os().any(|a| a == "--sessions") {
        return Some("sessions".into());
    }
    paired_scope()
}

fn paired_scope() -> Option<String> {
    std::env::var("BAKTUNE_AGENT_SCOPE").ok()
}

#[tauri::command]
fn player_ready() {
    if agent_scope().is_some() {
        #[cfg(all(target_os = "macos", not(feature = "probe")))]
        lifecycle::ready();
        // A launcher can exit without waiting for the player.
        use std::io::Write;
        let _ = writeln!(std::io::stdout(), "BAKTUNE_READY");
    }
}

// One local preference for setup and the player. Other platforms can use
// webview storage until a platform preferences backend is available.
#[tauri::command]
async fn orb_palette(
    window: tauri::Webview,
    value: Option<String>,
) -> Result<Option<String>, &'static str> {
    #[cfg(target_os = "macos")]
    {
        if window.label() != "main"
            && !(window.label() == "setup" && window.url().is_ok_and(|u| setup::local_setup(&u)))
        {
            return Err("Invalid window");
        }
        // Queue Dock updates in preference order even when a focus refresh
        // races a write. This command runs off the AppKit main thread.
        static PREFERENCE: std::sync::Mutex<()> = std::sync::Mutex::new(());
        let _lock = PREFERENCE
            .lock()
            .map_err(|_| "Orb preference unavailable")?;
        let palette = match value {
            Some(key) => setup_menu::set_orb_palette(&key)?,
            None => setup_menu::orb_palette(),
        };
        let _ = window.run_on_main_thread(move || setup_menu::apply_icon(palette));
        Ok(Some(palette.to_owned()))
    }
    #[cfg(not(target_os = "macos"))]
    {
        let _ = (window, value);
        Ok(None)
    }
}

// The player changes presentation only. Never reload a session to switch language.
#[cfg(not(feature = "probe"))]
#[tauri::command]
fn player_preference(window: tauri::WebviewWindow, value: &str) -> Result<(), &'static str> {
    if window.label() != "main" {
        return Err("Invalid window");
    }
    match value {
        "ko" | "en" => {
            #[cfg(target_os = "macos")]
            {
                use tauri::Manager;
                setup_menu::set_language(window.app_handle(), value == "en");
            }
        }
        "light" | "dark" => {
            let dark = value == "dark";
            #[cfg(target_os = "macos")]
            setup_menu::set_theme(dark);
            let _ = window.set_theme(Some(if dark {
                tauri::Theme::Dark
            } else {
                tauri::Theme::Light
            }));
        }
        _ => return Err("Invalid preference"),
    }
    Ok(())
}

// Route by native view identity. Only the dedicated local setup view can
// reach setup_request, and it cannot call player or worker commands.
fn player_commands(
    player: impl Fn(tauri::ipc::Invoke<tauri::Wry>) -> bool + Send + Sync + 'static,
) -> impl Fn(tauri::ipc::Invoke<tauri::Wry>) -> bool + Send + Sync + 'static {
    #[cfg(target_os = "macos")]
    let home: fn(tauri::ipc::Invoke<tauri::Wry>) -> bool = tauri::generate_handler![
        setup::setup_request,
        feedback::feedback_draft,
        orb_palette,
        feedback::feedback_enabled,
        feedback::submit_feedback
    ];
    move |invoke| match invoke.message.webview().label() {
        "main" => player(invoke),
        #[cfg(target_os = "macos")]
        "setup" => home(invoke),
        _ => false,
    }
}

fn home_busy(_app: &tauri::AppHandle) -> bool {
    #[cfg(target_os = "macos")]
    return setup::busy(_app);
    #[cfg(not(target_os = "macos"))]
    false
}

fn main() {
    #[cfg(all(target_os = "macos", not(feature = "probe")))]
    if std::env::args_os().any(|v| v == "--choose-song") {
        use std::io::Write;
        match setup::choose_song() {
            Ok(response) => {
                if writeln!(std::io::stdout(), "{response}").is_err() {
                    std::process::exit(1);
                }
            }
            Err(_) => std::process::exit(1),
        }
        return;
    }
    let context = tauri::generate_context!();
    #[cfg(target_os = "macos")]
    let launch = setup::launch();
    #[cfg(all(target_os = "macos", not(feature = "probe")))]
    if let Ok(kind) = &launch {
        match lifecycle::claim(kind) {
            Ok(true) => {}
            Ok(false) => return,
            Err(e) => {
                if e.kind() == std::io::ErrorKind::AlreadyExists
                    && *kind == setup::Launch::Setup
                    && !std::env::args_os().any(|a| a == "--await-update")
                {
                    let en = setup_menu::language() == "en";
                    rfd::MessageDialog::new()
                        .set_title("BakTune")
                        .set_description(if en {
                            "Another copy of BakTune is open. Save your work and quit it before opening this copy."
                        } else {
                            "다른 위치의 박튠이 열려 있어요. 작업을 저장하고 먼저 열린 박튠을 종료한 뒤 다시 열어 주세요."
                        })
                        .show();
                }
                eprintln!("BakTune launch failed: {e}");
                std::process::exit(1);
            }
        }
    }
    #[cfg(target_os = "macos")]
    match launch {
        Ok(setup::Launch::Setup) => return setup::run(context),
        Ok(setup::Launch::Player) => {}
        Err(reason) => {
            eprintln!("{reason}");
            std::process::exit(1);
        }
    }
    #[cfg(all(feature = "probe", target_os = "macos"))]
    let context = {
        let mut context = context;
        for window in &mut context.config_mut().app.windows {
            window.center = true;
            if std::env::var_os("BAKTUNE_HEADLESS_PROBE").is_some() {
                window.visible = false;
            }
            window.background_throttling =
                Some(tauri::utils::config::BackgroundThrottlingPolicy::Disabled);
        }
        context
    };
    let builder = tauri::Builder::default().on_window_event(|window, event| {
        if let tauri::WindowEvent::CloseRequested { api, .. } = event
            && (home_busy(tauri::Manager::app_handle(window))
                || flush_editor(tauri::Manager::app_handle(window)))
        {
            api.prevent_close();
        }
        if let tauri::WindowEvent::DragDrop(tauri::DragDropEvent::Drop { paths, .. }) = event
            && let Some(first) = paths.first().filter(|p| p.is_dir())
            && let Ok(path) = serde_json::to_string(first)
            && let Some(web) = tauri::Manager::get_webview_window(window, "main")
        {
            let _ = web.eval(format!("window.acceptFolder?.({path})"));
        }
    });
    #[cfg(target_os = "macos")]
    let builder = builder
        .plugin(
            tauri::plugin::Builder::<tauri::Wry>::new("home")
                .js_init_script("window.bakHome=true;")
                .build(),
        )
        .manage(setup::Shared::default())
        .menu(player_menu::create)
        .on_menu_event(player_menu::handle);
    #[cfg(all(target_os = "macos", not(feature = "probe")))]
    let builder = {
        let lang = setup_menu::language();
        let mode = setup_menu::theme();
        let palette = setup_menu::orb_palette();
        builder.setup(move |app| {
            lifecycle::listen(app.handle());
            setup_menu::apply_icon(palette);
            Ok(())
        }).plugin(
            tauri::plugin::Builder::<tauri::Wry>::new("presentation")
                .js_init_script(format!(
                    "if(location.pathname !== '/connect.html') {{window.bakLanguage='{lang}';window.bakTheme='{mode}';window.bakOrbPalette='{palette}';}}"
                ))
                .build(),
        )
    };
    #[cfg(feature = "probe")]
    let builder = builder
        .invoke_handler(player_commands(tauri::generate_handler![
            #[cfg(target_os = "macos")]
            setup::open_home,
            player_editor,
            finish_player,
            agent_scope,
            orb_palette,
            feedback::feedback_enabled,
            feedback::submit_feedback,
            player_ready,
            load_review,
            choose,
            worker::engine,
            worker::link_revision,
            worker::pick,
            worker::reveal,
            fixture,
            close_probe,
            #[cfg(target_os = "macos")]
            player_menu::probe_editor_menu,
            review_fixture,
            live_case,
            #[cfg(target_os = "macos")]
            snapshot::snapshot,
            report
        ]))
        .on_page_load(|web, payload| {
            if matches!(payload.event(), tauri::webview::PageLoadEvent::Finished)
                && !probe_home().join(".preview").is_file()
            {
                if web.label() == "setup" {
                    web.eval(
                        r#"const check = setInterval(() => {
                        const resume = document.querySelector('.start > button');
                        if (resume && document.querySelector('.clients')) {
                            clearInterval(check);
                            resume.click();
                        }
                    }, 50);"#,
                    )
                    .unwrap();
                    return;
                }
                let script = if std::env::var_os("BAKTUNE_LIVE_PROBE").is_some() {
                    include_str!("../../live-probe.js")
                } else {
                    include_str!("../../probe.js")
                };
                web.eval(script).unwrap();
            }
        });
    #[cfg(not(feature = "probe"))]
    let builder = builder.invoke_handler(commands());
    builder
        .build(context)
        .expect("BakTune launch failed")
        .run(|app, event| {
            #[cfg(target_os = "macos")]
            if matches!(event, tauri::RunEvent::Exit) {
                worker::shutdown();
            }
            if let tauri::RunEvent::ExitRequested {
                api, code: None, ..
            } = event
                && (home_busy(app) || flush_editor(app))
            {
                api.prevent_exit();
            }
        });
}

#[cfg(not(feature = "probe"))]
fn commands() -> impl Fn(tauri::ipc::Invoke<tauri::Wry>) -> bool + Send + Sync + 'static {
    player_commands(tauri::generate_handler![
        #[cfg(target_os = "macos")]
        setup::open_home,
        player_editor,
        finish_player,
        player_preference,
        orb_palette,
        feedback::feedback_enabled,
        feedback::submit_feedback,
        agent_scope,
        player_ready,
        load_review,
        choose,
        worker::engine,
        worker::link_revision,
        worker::pick,
        worker::reveal
    ])
}
