//! The agent may supply plain text once. It never chooses a destination or sends.
use serde_json::Value;
use std::io::{Read, Write};

fn message_ok(text: &str) -> bool {
    !text.is_empty()
        && text == text.trim()
        && text.chars().count() <= 2000
        && !text.chars().any(|c| {
            (c.is_control() && c != '\n')
                || matches!(c,
            '\u{061c}'|'\u{200e}'|'\u{200f}'|'\u{2028}'..='\u{202e}'|'\u{2066}'..='\u{2069}')
        })
}

fn trusted(window: &tauri::Webview) -> bool {
    window.url().is_ok_and(|url| {
        matches!(
            (window.label(), url.as_str()),
            ("setup", "tauri://localhost/connect.html")
                | (
                    "main",
                    "tauri://localhost/" | "tauri://localhost/index.html"
                )
        )
    })
}

fn mode() -> &'static str {
    if !cfg!(target_os = "macos") || cfg!(feature = "probe") {
        "off"
    } else if cfg!(debug_assertions) {
        "local"
    } else if option_env!("BAKTUNE_FEEDBACK_LIVE") == Some("1") {
        "live"
    } else {
        "off"
    }
}

#[tauri::command]
pub fn feedback_enabled(window: tauri::Webview) -> &'static str {
    if trusted(&window) { mode() } else { "off" }
}

#[tauri::command]
pub async fn feedback_draft(window: tauri::Webview) -> Option<String> {
    static READ: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
    if !trusted(&window)
        || window.label() != "setup"
        || !std::env::args_os().any(|a| a == "--feedback-draft")
        || READ.swap(true, std::sync::atomic::Ordering::SeqCst)
    {
        return None;
    }
    let mut text = String::new();
    std::io::stdin().take(8001).read_to_string(&mut text).ok()?;
    if !message_ok(&text) {
        return None;
    }
    // The assistant may disconnect after handing the draft to the user.
    let _ = writeln!(std::io::stdout(), "DRAFT_READY");
    Some(text)
}

fn valid(key: &str, data: &Value) -> bool {
    key.len() == 32
        && key
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
        && data.as_object().is_some_and(|obj| {
            obj.keys()
                .all(|k| matches!(k.as_str(), "message" | "category" | "email"))
        })
        && data["message"].as_str().is_some_and(message_ok)
        && data
            .get("category")
            .is_none_or(|v| matches!(v.as_str(), Some("issue" | "idea" | "other")))
        && data.get("email").is_none_or(|v| {
            v.as_str().is_some_and(|e| {
                e.len() <= 254
                    && e.contains('@')
                    && e.bytes()
                        .all(|b| b.is_ascii_alphanumeric() || b"._%+-@".contains(&b))
            })
        })
}

#[tauri::command]
pub async fn submit_feedback(
    window: tauri::Webview,
    key: String,
    data: Value,
) -> Result<(), &'static str> {
    if !trusted(&window) || !valid(&key, &data) {
        return Err("invalid");
    }
    if mode() == "off" {
        return Err("unavailable");
    }
    #[cfg(target_os = "macos")]
    if mode() == "live" {
        use rfd::{MessageButtons, MessageDialog, MessageDialogResult};
        let en = crate::setup_menu::language() == "en";
        let (title, submit, cancel) = if en {
            ("Send to BakTune? Stored for 90 days.", "Send", "Cancel")
        } else {
            ("박튠에 보낼까요? 90일간 보관합니다.", "보내기", "취소")
        };
        let preview = ["category", "email", "message"]
            .iter()
            .filter_map(|k| data[*k].as_str())
            .collect::<Vec<_>>()
            .join("\n\n");
        let result = tauri::async_runtime::spawn_blocking(move || {
            MessageDialog::new()
                .set_title(title)
                .set_description(preview)
                .set_buttons(MessageButtons::OkCancelCustom(submit.into(), cancel.into()))
                .show()
        })
        .await
        .map_err(|_| "cancelled")?;
        if result != MessageDialogResult::Custom(submit.into()) {
            return Err("cancelled");
        }
    }
    tauri::async_runtime::spawn_blocking(move || {
        if mode() == "live" {
            submit(None, &key, &data)
        } else {
            let socket = std::env::home_dir()?.join(".baktune-feedback/intake.sock");
            submit(Some(&socket), &key, &data)
        }
    })
    .await
    .ok()
    .flatten()
    .ok_or("unconfirmed")
}

// Only native build settings select the destination. No redirects or user curl config.
fn submit(socket: Option<&std::path::Path>, key: &str, data: &Value) -> Option<()> {
    use std::process::{Command, Stdio};
    let mut command = Command::new("/usr/bin/curl");
    command.env_clear().args([
        "--disable",
        "--silent",
        "--no-location",
        "--max-time",
        "6",
        "--max-filesize",
        "128",
    ]);
    let url = if let Some(path) = socket {
        command.arg("--unix-socket").arg(path);
        "http://localhost/v1/feedback"
    } else {
        command.args(["--proto", "=https", "--tlsv1.2"]);
        "https://feedback.catuscio.dev/v1/feedback"
    };
    let mut child = command
        .args([
            "--header",
            "Content-Type: application/json",
            "--header",
            &format!("Idempotency-Key: {key}"),
            "--data-binary",
            "@-",
            "--write-out",
            "%{http_code}",
            url,
        ])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .ok()?;
    let write = child.stdin.take()?.write_all(data.to_string().as_bytes());
    let mut response = Vec::new();
    let read = child.stdout.take()?.take(132).read_to_end(&mut response);
    let status = child.wait().ok()?;
    write.ok()?;
    read.ok()?;
    (status.success()
        && matches!(
            response.as_slice(),
            b"{\"received\":true}200" | b"{\"received\":true}201"
        ))
    .then_some(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    #[test]
    fn rejects_extra_fields_and_header_injection() {
        let key = "a".repeat(32);
        assert!(valid(&key, &json!({"message":"<script> ' ; $(id)"})));
        assert!(!valid(&key, &json!({"message":"hi","path":"test"})));
        assert!(!valid(
            &key,
            &json!({"message":"hi","email":"x@y.io\r\nBcc:a@b.c"})
        ));
        assert!(!valid(&format!("{}\n", key), &json!({"message":"hi"})));
        assert!(!message_ok("x\u{202e}abc"));
    }
    #[test]
    #[ignore = "requires isolated local intake socket"]
    fn local_delivery() {
        let socket = std::env::var_os("TEST_INTAKE_SOCKET").unwrap();
        let data = json!({"message":"합성 테스트 <script> $(id) ' ;"});
        for _ in 0..2 {
            assert_eq!(
                submit(Some(socket.as_ref()), &"b".repeat(32), &data),
                Some(())
            );
        }
        assert_eq!(
            submit(
                Some(socket.as_ref()),
                &"b".repeat(32),
                &json!({"message":"different"})
            ),
            None
        );
    }
}
