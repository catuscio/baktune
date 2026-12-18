//! Open only documented destinations. Never interpolate paths or send a message.
use objc2_app_kit::{NSRunningApplication, NSWorkspace};
use objc2_foundation::NSString;
use serde_json::{Value, json};
use std::{path::PathBuf, process::Command};

pub const REPOSITORY: &str = "https://github.com/catuscio/baktune";

pub fn open_page(url: &'static str) -> bool {
    // Automated probes must never open a browser. The interactive preview
    // allows only the fixed repository link, never client downloads.
    #[cfg(feature = "probe")]
    if url != REPOSITORY
        || std::env::var_os("BAKTUNE_HEADLESS_PROBE").is_some()
        || !crate::probe_home().join(".preview").is_file()
    {
        return true;
    }
    Command::new("/usr/bin/open")
        .arg(url)
        .status()
        .is_ok_and(|s| s.success())
}

pub fn invitation(en: bool) -> &'static str {
    if en {
        "Open BakTune’s folder picker. Check timing and suggest next steps. If BakTune is unavailable, just help me connect it."
    } else {
        "박튠(BakTune) 폴더 선택 창을 열고 타이밍 분석 후 다음 작업을 제안해 줘. 연결이 안 되면 다른 도구를 쓰지 말고 연결 방법을 알려 줘."
    }
}

#[derive(Clone, Copy)]
pub enum Client {
    ChatGpt,
    Claude,
}

impl Client {
    pub fn from_key(key: &str) -> Option<Self> {
        match key {
            "codex" => Some(Self::ChatGpt),
            "desktop" => Some(Self::Claude),
            _ => None,
        }
    }
    fn bundle(self) -> &'static str {
        match self {
            Self::ChatGpt => "com.openai.codex",
            Self::Claude => "com.anthropic.claudefordesktop",
        }
    }
    fn path(self) -> Option<PathBuf> {
        let url = NSWorkspace::sharedWorkspace()
            .URLForApplicationWithBundleIdentifier(&NSString::from_str(self.bundle()))?;
        let path = PathBuf::from(url.path()?.to_string());
        (path.is_absolute() && path.join("Contents/Info.plist").is_file()).then_some(path)
    }
    pub fn installed(self) -> bool {
        self.path().is_some()
    }
    fn running(self) -> bool {
        !NSRunningApplication::runningApplicationsWithBundleIdentifier(&NSString::from_str(
            self.bundle(),
        ))
        .is_empty()
    }
    fn link(self, en: bool) -> String {
        let (base, param) = match self {
            Self::ChatGpt => ("codex://new", "prompt"),
            Self::Claude => ("claude://claude.ai/new", "q"),
        };
        let mut url = tauri::Url::parse(base).expect("static assistant URL");
        url.query_pairs_mut().append_pair(param, invitation(en));
        url.to_string().replace('+', "%20")
    }
    fn download_url(self) -> &'static str {
        match self {
            Self::ChatGpt => "https://chatgpt.com/download/",
            Self::Claude => "https://claude.com/download",
        }
    }
    pub fn download(self) -> bool {
        open_page(self.download_url())
    }
    pub fn start(self, reply: &mut Value, en: bool) {
        if reply["status"] != "done" {
            return;
        }
        if cfg!(feature = "probe") {
            reply["handoff"] = json!("opened");
            return;
        }
        // Never force-quit another app or overwrite a chat in progress.
        let state = if reply["registered"] == true && self.running() {
            "restart"
        } else if let Some(path) = self.path() {
            if Command::new("/usr/bin/open")
                .arg("-a")
                .arg(path)
                .arg(self.link(en))
                .status()
                .is_ok_and(|s| s.success())
            {
                "opened"
            } else {
                "copy"
            }
        } else {
            "copy"
        };
        reply["handoff"] = json!(state);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn each_composer_gets_only_one_localized_draft() {
        for (key, base, param, download) in [
            (
                "codex",
                "codex://new",
                "prompt",
                "https://chatgpt.com/download/",
            ),
            (
                "desktop",
                "claude://claude.ai/new",
                "q",
                "https://claude.com/download",
            ),
        ] {
            for en in [false, true] {
                let dest = Client::from_key(key).unwrap();
                let link = dest.link(en);
                assert!(link.starts_with(&format!("{base}?{param}=")));
                assert_eq!(dest.download_url(), download);
                let u = tauri::Url::parse(&link).unwrap();
                assert_eq!(
                    u.query_pairs().collect::<Vec<_>>(),
                    vec![(param.into(), invitation(en).into())]
                );
                assert!(!link.contains('+'));
                assert!(!link.contains("/Users/"));
            }
        }
        assert!(Client::from_key("https://example.org").is_none());
        assert!(Client::from_key("claude").is_none());
    }
}
