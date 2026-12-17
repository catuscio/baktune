#[cfg(target_os = "macos")]
mod handoff;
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
    std::env::var("BAKTUNE_AGENT_SCOPE").ok()
}

#[tauri::command]
fn player_ready() {
    if agent_scope().is_some() {
        println!("BAKTUNE_READY");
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

fn main() {
    #[cfg(all(target_os = "macos", not(feature = "probe")))]
    if std::env::args_os().any(|v| v == "--choose-song") {
        match setup::choose_song() {
            Ok(response) => println!("{response}"),
            Err(_) => std::process::exit(1),
        }
        return;
    }
    let context = tauri::generate_context!();
    #[cfg(target_os = "macos")]
    match setup::launch() {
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
            window.background_throttling =
                Some(tauri::utils::config::BackgroundThrottlingPolicy::Disabled);
        }
        context
    };
    let builder = tauri::Builder::default().on_window_event(|window, event| {
        if let tauri::WindowEvent::DragDrop(tauri::DragDropEvent::Drop { paths, .. }) = event
            && let Some(first) = paths.first().filter(|p| p.is_dir())
            && let Ok(path) = serde_json::to_string(first)
            && let Some(web) = tauri::Manager::get_webview_window(window, "main")
        {
            let _ = web.eval(format!("window.acceptFolder?.({path})"));
        }
    });
    #[cfg(all(target_os = "macos", not(feature = "probe")))]
    let builder = {
        let lang = setup_menu::language();
        let mode = setup_menu::theme();
        builder.plugin(
            tauri::plugin::Builder::<tauri::Wry>::new("presentation")
                .js_init_script(format!(
                    "window.bakLanguage='{lang}';window.bakTheme='{mode}';"
                ))
                .build(),
        )
    };
    #[cfg(feature = "probe")]
    let builder = builder
        .invoke_handler(tauri::generate_handler![
            agent_scope,
            player_ready,
            load_review,
            choose,
            worker::engine,
            worker::link_revision,
            worker::pick,
            worker::reveal,
            fixture,
            review_fixture,
            live_case,
            #[cfg(target_os = "macos")]
            snapshot::snapshot,
            report
        ])
        .on_page_load(|web, payload| {
            if matches!(payload.event(), tauri::webview::PageLoadEvent::Finished) {
                let script = if std::env::var_os("BAKTUNE_LIVE_PROBE").is_some() {
                    include_str!("../../live-probe.js")
                } else {
                    include_str!("../../probe.js")
                };
                web.eval(script).unwrap();
            }
        });
    #[cfg(not(feature = "probe"))]
    let builder = builder.invoke_handler(tauri::generate_handler![
        player_preference,
        agent_scope,
        player_ready,
        load_review,
        choose,
        worker::engine,
        worker::link_revision,
        worker::pick,
        worker::reveal
    ]);
    builder.run(context).expect("BakTune launch failed");
}
