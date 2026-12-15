mod review;
use serde_json::Value;
use std::path::PathBuf;

fn directory() -> Result<PathBuf, String> {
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
fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![load_review, choose])
        .run(tauri::generate_context!())
        .expect("BakTune launch failed");
}
