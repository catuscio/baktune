mod review;
#[cfg(target_os = "macos")]
mod setup;
#[cfg(target_os = "macos")]
mod setup_job;
#[cfg(target_os = "macos")]
mod setup_menu;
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

fn main() {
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
    let builder = tauri::Builder::default().on_window_event(|window, event| {
        if let tauri::WindowEvent::DragDrop(tauri::DragDropEvent::Drop { paths, .. }) = event
            && let Some(first) = paths.first().filter(|p| p.is_dir())
            && let Ok(path) = serde_json::to_string(first)
            && let Some(web) = tauri::Manager::get_webview_window(window, "main")
        {
            let _ = web.eval(format!("window.acceptFolder?.({path})"));
        }
    });
    #[cfg(feature = "probe")]
    let builder = builder
        .invoke_handler(tauri::generate_handler![
            agent_scope,
            player_ready,
            load_review,
            choose,
            worker::engine,
            worker::pick,
            worker::reveal,
            fixture,
            review_fixture,
            report
        ])
        .on_page_load(|web, payload| {
            if matches!(payload.event(), tauri::webview::PageLoadEvent::Finished) {
                web.eval(include_str!("../../probe.js")).unwrap();
            }
        });
    #[cfg(not(feature = "probe"))]
    let builder = builder.invoke_handler(tauri::generate_handler![
        agent_scope,
        player_ready,
        load_review,
        choose,
        worker::engine,
        worker::pick,
        worker::reveal
    ]);
    builder.run(context).expect("BakTune launch failed");
}
