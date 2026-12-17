//! Test-only capture of this WebKit view, without access to the screen or other apps.
use objc2_app_kit::{NSBitmapImageFileType, NSBitmapImageRep, NSImage};
use objc2_foundation::{NSDictionary, NSError};
use objc2_web_kit::WKWebView;
use std::sync::mpsc;
use std::time::Duration;

#[tauri::command]
pub async fn snapshot(webview: tauri::Webview, name: String) -> Result<(), &'static str> {
    let home = crate::probe_home();
    if !home.join(".screens").is_file() {
        return Ok(());
    }
    if name.is_empty()
        || name.len() > 40
        || !name.bytes().all(|b| b.is_ascii_lowercase() || b == b'-')
    {
        return Err("Invalid screenshot name");
    }
    let path = home.join(format!("{name}.png"));
    let (tx, rx) = mpsc::channel();
    webview
        .with_webview(move |platform| {
            let callback =
                block2::RcBlock::new(move |image: *mut NSImage, _error: *mut NSError| {
                    // WebKit owns the image for the duration of the main-thread callback.
                    let result = unsafe { image.as_ref() }
                        .and_then(|im| im.TIFFRepresentation())
                        .and_then(|data| NSBitmapImageRep::imageRepWithData(&data))
                        // Empty properties supply the documented PNG defaults.
                        .and_then(|image| unsafe {
                            image.representationUsingType_properties(
                                NSBitmapImageFileType::PNG,
                                &NSDictionary::new(),
                            )
                        })
                        .map(|data| data.to_vec());
                    let _ = tx.send(result);
                });
            // Tauri passes the WKWebView on the main thread. WebKit retains the completion block.
            unsafe {
                let view = &*platform.inner().cast::<WKWebView>();
                view.takeSnapshotWithConfiguration_completionHandler(None, &callback);
            }
        })
        .map_err(|_| "Missing test view")?;
    tauri::async_runtime::spawn_blocking(move || {
        use std::io::Write;
        let data = rx
            .recv_timeout(Duration::from_secs(8))
            .map_err(|_| "Snapshot timeout")?
            .ok_or("Snapshot unavailable")?;
        std::fs::File::create_new(path)
            .and_then(|mut file| file.write_all(&data))
            .map_err(|_| "Cannot write test snapshot")
    })
    .await
    .map_err(|_| "Snapshot task stopped")?
}
