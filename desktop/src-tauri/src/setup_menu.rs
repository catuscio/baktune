//! macOS setup preferences and opt-in release notifications.
use rfd::{MessageButtons, MessageDialog, MessageDialogResult};
use serde_json::Value;
use std::{
    io::Read,
    process::{Command, Stdio},
    sync::atomic::{AtomicBool, Ordering::Relaxed},
    time::{SystemTime, UNIX_EPOCH},
};
use tauri::{
    AppHandle, Manager, Wry,
    menu::{CheckMenuItem, Menu, MenuItem, PredefinedMenuItem, Submenu},
};

const DOMAIN: &str = "com.catuscio.baktune";
const LANGUAGE: &str = "BakTuneConnectLanguage";
#[cfg(not(feature = "probe"))]
const ORB_PALETTE: &str = "BakTuneOrbPalette";
const WEEKLY: &str = "BakTuneWeeklyChecks";
const LAST: &str = "BakTuneLastCheck";
const API: &str = "https://api.github.com/repos/catuscio/baktune/releases/latest";
const PREVIEWS: &str = "https://api.github.com/repos/catuscio/baktune/releases?per_page=30";
const LIMIT: usize = 512 * 1024;

fn output(command: &mut Command) -> Option<String> {
    let result = command.output().ok()?;
    if !result.status.success() {
        return None;
    }
    Some(std::str::from_utf8(&result.stdout).ok()?.trim().to_owned())
}

fn read(domain: &str, key: &str) -> Option<String> {
    output(Command::new("/usr/bin/defaults").args(["read", domain, key]))
}

fn write(key: &str, kind: &str, value: &str) -> bool {
    output(Command::new("/usr/bin/defaults").args(["write", DOMAIN, key, kind, value])).is_some()
}

fn preferred(saved: Option<&str>, languages: &str) -> &'static str {
    // AppleLanguages is an ordered defaults array. Only the first locale counts.
    let primary = languages
        .trim_start_matches(['(', ' ', '\t', '\n', '"'])
        .split(['-', '_', '"', ',', ')', '\n'])
        .next()
        .unwrap_or_default();
    match saved {
        Some("ko") => "ko",
        Some("en") => "en",
        _ if primary.eq_ignore_ascii_case("ko") => "ko",
        _ => "en",
    }
}

pub fn language() -> &'static str {
    let saved = read(DOMAIN, LANGUAGE);
    let languages = read(DOMAIN, "AppleLanguages").or_else(|| read("-g", "AppleLanguages"));
    preferred(saved.as_deref(), languages.as_deref().unwrap_or_default())
}

pub fn theme() -> &'static str {
    match read(DOMAIN, "BakTuneConnectTheme").as_deref() {
        Some("light") => "light",
        Some("dark") => "dark",
        _ => "system",
    }
}

pub fn set_theme(dark: bool) {
    write(
        "BakTuneConnectTheme",
        "-string",
        if dark { "dark" } else { "light" },
    );
}

const ICONS: [(&str, &[u8]); 5] = [
    ("lilac", include_bytes!("../icons/orbs/lilac.png")),
    ("sorbet", include_bytes!("../icons/orbs/sorbet.png")),
    ("sunset", include_bytes!("../icons/orbs/sunset.png")),
    ("citrus", include_bytes!("../icons/icon.png")),
    ("ocean", include_bytes!("../icons/orbs/ocean.png")),
];

fn known_palette(value: &str) -> Option<&'static str> {
    ICONS
        .iter()
        .find(|(key, _)| *key == value)
        .map(|(key, _)| *key)
}

// Change the running app's Dock tile without writing to the signed bundle.
pub fn apply_icon(palette: &'static str) {
    use objc2_app_kit::{NSApplication, NSImage};
    use objc2_foundation::{MainThreadMarker, NSData};
    use std::cell::Cell;
    thread_local! {
        static CURRENT: Cell<&'static str> = const { Cell::new("") };
    }
    let Some(main) = MainThreadMarker::new() else {
        return;
    };
    if CURRENT.get() == palette {
        return;
    }
    let Some((_, bytes)) = ICONS.iter().find(|(key, _)| *key == palette) else {
        return;
    };
    let Some(image) = NSImage::initWithData(main.alloc(), &NSData::with_bytes(bytes)) else {
        return;
    };
    let app = NSApplication::sharedApplication(main);
    // SAFETY: This is a non-null, retained NSImage on AppKit's main thread.
    unsafe { app.setApplicationIconImage(Some(&image)) };
    CURRENT.set(palette);
    #[cfg(feature = "probe")]
    if crate::probe_home().join(".screens").is_file()
        && let Some(snapshot) = app
            .applicationIconImage()
            .and_then(|icon| icon.TIFFRepresentation())
    {
        std::fs::write(
            crate::probe_home().join(format!("dock-{palette}.tiff")),
            snapshot.to_vec(),
        )
        .unwrap();
    }
}

pub fn orb_palette() -> &'static str {
    #[cfg(feature = "probe")]
    let saved = std::fs::read_to_string(crate::probe_home().join(".orb")).ok();
    #[cfg(not(feature = "probe"))]
    let saved = read(DOMAIN, ORB_PALETTE);
    saved.as_deref().and_then(known_palette).unwrap_or("citrus")
}

pub fn set_orb_palette(value: &str) -> Result<&'static str, &'static str> {
    let palette = known_palette(value).ok_or("Unknown orb palette")?;
    #[cfg(feature = "probe")]
    let saved = std::fs::write(crate::probe_home().join(".orb"), palette).is_ok();
    #[cfg(not(feature = "probe"))]
    let saved = write(ORB_PALETTE, "-string", palette);
    saved.then_some(palette).ok_or("Cannot save orb palette")
}

fn last_check() -> Option<u64> {
    // Keep Swift's UserDefaults Date readable in both directions.
    let last = read(DOMAIN, LAST)?;
    output(Command::new("/bin/date").args(["-j", "-f", "%Y-%m-%d %H:%M:%S %z", &last, "+%s"]))?
        .parse()
        .ok()
}

fn now() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs()
}

fn due(enabled: bool, last: Option<u64>, now: u64) -> bool {
    enabled && last.is_none_or(|last| now < last || now - last >= 7 * 24 * 60 * 60)
}

#[derive(Debug, PartialEq)]
enum Status {
    Available(String),
    Current,
    Unavailable,
}

fn version(value: &str) -> Option<[i64; 3]> {
    let mut parts = value.split('.');
    let mut numbers = [0_i64; 3];
    for number in &mut numbers {
        let part = parts.next()?;
        *number = part.parse().ok()?;
        if *number < 0 || number.to_string() != part {
            return None;
        }
    }
    parts.next().is_none().then_some(numbers)
}

fn complete(release: &Value, archive: &str) -> Option<bool> {
    if release["draft"].as_bool()? {
        return Some(false);
    }
    let (mut package, mut checksums) = (false, false);
    for asset in release["assets"].as_array()? {
        let name = asset["name"].as_str()?;
        let state = asset["state"].as_str()?;
        let size = asset["size"].as_i64()?;
        if state == "uploaded" && size > 0 {
            package |= name == archive;
            checksums |= name == "SHA256SUMS";
        }
    }
    Some(package && checksums)
}

fn parse(data: &[u8], installed: &str, preview: bool) -> Option<Status> {
    let release: Value = serde_json::from_slice(data).ok()?;
    let tag = release["tag_name"].as_str()?;
    if release["prerelease"].as_bool()?
        || !tag.starts_with('v')
        || !complete(&release, "BakTune-arm64.zip")?
    {
        return Some(Status::Unavailable);
    }
    let remote = version(&tag[1..])?;
    let local = version(installed)?;
    Some(if remote > local || (preview && remote == local) {
        Status::Available(tag.into())
    } else {
        Status::Current
    })
}

// Stable ranks above every preview with the same base version.
fn candidate(r: &Value) -> Option<([i64; 3], Option<u32>, &str)> {
    let tag = r["tag_name"].as_str()?;
    let raw = tag.strip_prefix('v')?;
    let (base, build, archive) = if r["prerelease"].as_bool()? {
        let (base, n) = raw.split_once("-preview.")?;
        let build = n.parse::<u32>().ok()?;
        if build == 0 || n != build.to_string() {
            return None;
        }
        (base, Some(build), "BakTune-preview-arm64.zip")
    } else {
        (raw, None, "BakTune-arm64.zip")
    };
    complete(r, archive)?.then_some((version(base)?, build, tag))
}

fn preview_status(data: &[u8], installed: &str, build: u32) -> Option<Status> {
    let releases: Value = serde_json::from_slice(data).ok()?;
    let best = releases
        .as_array()?
        .iter()
        .filter_map(candidate)
        .max_by_key(|(base, n, _)| (*base, n.is_none(), *n))?;
    let local = version(installed)?;
    Some(
        if best.0 > local || (best.0 == local && best.1.is_none_or(|n| n > build)) {
            Status::Available(best.2.into())
        } else {
            Status::Current
        },
    )
}

fn installed() -> Option<(String, Option<u32>)> {
    let exe = std::env::current_exe().ok()?;
    let contents = exe.parent()?.parent()?;
    if !contents.ends_with("Contents") {
        return Some((env!("CARGO_PKG_VERSION").into(), None));
    }
    let info = contents.join("Info.plist");
    let field = |key| {
        output(
            Command::new("/usr/bin/plutil")
                .args(["-extract", key, "raw", "-o", "-"])
                .arg(&info),
        )
    };
    Some((
        field("CFBundleShortVersionString")?,
        if field("BakTunePreview").as_deref() == Some("true") {
            Some(field("CFBundleVersion")?.parse().ok()?)
        } else {
            None
        },
    ))
}

fn fetch() -> Option<Status> {
    let (installed, preview) = installed()?;
    let mut child = Command::new("/usr/bin/curl")
        .env_clear()
        .args([
            "--disable",
            "--silent",
            "--proto",
            "=https",
            "--no-location",
            "--max-time",
            "12",
            "--max-filesize",
            &LIMIT.to_string(),
            "--user-agent",
            "BakTune-Connect",
            "--header",
            "Accept: application/vnd.github+json",
            "--write-out",
            "%{http_code}",
            if preview.is_some() { PREVIEWS } else { API },
        ])
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .spawn()
        .ok()?;
    // Bound chunked bodies even on older curl versions, plus three status bytes and one overflow byte.
    let mut data = Vec::new();
    let read = child
        .stdout
        .take()?
        .take((LIMIT + 4) as u64)
        .read_to_end(&mut data);
    if !child.wait().ok()?.success() || read.is_err() {
        return None;
    }
    response(&data, &installed, preview)
}

fn response(data: &[u8], installed: &str, preview: Option<u32>) -> Option<Status> {
    let (body, code) = data.split_at(data.len().checked_sub(3)?);
    if body.len() > LIMIT {
        return None;
    }
    match code {
        b"200" => match preview {
            Some(build) => preview_status(body, installed, build),
            None => parse(body, installed, false),
        },
        b"404" => Some(Status::Unavailable),
        _ => None,
    }
}

fn notify(status: Option<Status>, en: bool, manual: bool) {
    let text = |ko: &'static str, english: &'static str| if en { english } else { ko };
    let title = match status {
        Some(Status::Available(tag)) => {
            let open = text("배포 페이지 열기", "Open release page");
            let result = MessageDialog::new()
                .set_title(if en {
                    format!("BakTune {tag} is available")
                } else {
                    format!("박튠 {tag}을 사용할 수 있어요")
                })
                .set_description(text(
                    "GitHub에서 박튠을 받고 새 버전에서 업데이트를 선택하세요.",
                    "Download BakTune from GitHub and choose Update in the new version.",
                ))
                .set_buttons(MessageButtons::OkCancelCustom(
                    text("나중에", "Later").into(),
                    open.into(),
                ))
                .show();
            if result == MessageDialogResult::Custom(open.into()) {
                crate::handoff::open_page(&format!(
                    "https://github.com/catuscio/baktune/releases/tag/{tag}"
                ));
            }
            return;
        }
        _ if !manual => return,
        Some(Status::Current) => text("현재 버전이 최신이에요.", "You're up to date."),
        Some(Status::Unavailable) => {
            text("아직 설치할 버전이 없어요.", "No package is available yet.")
        }
        None => text(
            "업데이트를 확인하지 못했어요. 나중에 다시 시도하세요.",
            "Could not check for updates. Try again later.",
        ),
    };
    MessageDialog::new()
        .set_title(title)
        .set_buttons(MessageButtons::OkCustom(text("확인", "OK").into()))
        .show();
}

struct SetupMenu {
    check: MenuItem<Wry>,
    weekly: CheckMenuItem<Wry>,
    quit: MenuItem<Wry>,
    checking: AtomicBool,
    english: AtomicBool,
}

fn labels(en: bool) -> [&'static str; 3] {
    if en {
        ["Check for Updates…", "Check GitHub weekly", "Quit BakTune"]
    } else {
        [
            "업데이트 확인…",
            "매주 GitHub에서 새 버전 확인",
            "박튠 종료",
        ]
    }
}

pub fn set_language(app: &AppHandle, en: bool) {
    write(LANGUAGE, "-string", if en { "en" } else { "ko" });
    let Some(menu) = app.try_state::<SetupMenu>() else {
        return;
    };
    menu.english.store(en, Relaxed);
    let [check, weekly, quit] = labels(en);
    let _ = menu.check.set_text(check);
    let _ = menu.weekly.set_text(weekly);
    let _ = menu.quit.set_text(quit);
}

#[derive(Clone, Copy, PartialEq)]
enum Trigger {
    Manual,
    OptIn,
    Scheduled,
}

fn check(app: &AppHandle, trigger: Trigger) {
    let menu = app.state::<SetupMenu>();
    if crate::setup::busy(app) || menu.checking.swap(true, Relaxed) {
        return;
    }
    let app = app.clone();
    tauri::async_runtime::spawn_blocking(move || {
        let menu = app.state::<SetupMenu>();
        let allowed = || trigger == Trigger::Manual || menu.weekly.is_checked().unwrap_or(false);
        if allowed() && !crate::setup::busy(&app) {
            if let Some(date) =
                output(Command::new("/bin/date").args(["-u", "+%Y-%m-%d %H:%M:%S +0000"]))
            {
                write(LAST, "-date", &date);
            }
            let result = fetch();
            if allowed() && !crate::setup::busy(&app) {
                notify(
                    result,
                    menu.english.load(Relaxed),
                    trigger != Trigger::Scheduled,
                );
            }
        }
        menu.checking.store(false, Relaxed);
    });
}

pub fn attach(app: &AppHandle, en: bool) -> tauri::Result<()> {
    let enabled = read(DOMAIN, WEEKLY).as_deref() == Some("1");
    let [check_label, weekly_label, quit_label] = labels(en);
    let menu = SetupMenu {
        check: MenuItem::new(app, check_label, true, None::<&str>)?,
        weekly: CheckMenuItem::new(app, weekly_label, true, enabled, None::<&str>)?,
        quit: MenuItem::new(app, quit_label, true, Some("CmdOrCtrl+Q"))?,
        checking: AtomicBool::new(false),
        english: AtomicBool::new(en),
    };
    let separator = PredefinedMenuItem::separator(app)?;
    let program = Submenu::with_items(
        app,
        "BakTune",
        true,
        &[&menu.check, &menu.weekly, &separator, &menu.quit],
    )?;
    app.set_menu(Menu::with_items(app, &[&program])?)?;
    app.manage(menu);
    app.on_menu_event(|app, event| {
        let menu = app.state::<SetupMenu>();
        if event.id() == menu.check.id() {
            check(app, Trigger::Manual);
        } else if event.id() == menu.weekly.id() {
            let Ok(enabled) = menu.weekly.is_checked() else {
                return;
            };
            if !write(WEEKLY, "-bool", if enabled { "true" } else { "false" }) {
                let _ = menu.weekly.set_checked(!enabled);
            } else if enabled {
                check(app, Trigger::OptIn);
            }
        } else if event.id() == menu.quit.id() && !crate::setup::busy(app) {
            app.exit(0);
        }
    });
    if enabled && due(enabled, last_check(), now()) {
        check(app, Trigger::Scheduled);
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn palette_preferences_only_accept_known_keys() {
        for key in ["lilac", "sorbet", "sunset", "citrus", "ocean"] {
            assert_eq!(known_palette(key), Some(key));
        }
        for bad in ["", "#fff", "blue", "sunset\n", "';quit()"] {
            assert_eq!(known_palette(bad), None);
            assert!(set_orb_palette(bad).is_err());
        }
    }

    #[test]
    fn language_override_then_first_locale() {
        assert_eq!(preferred(None, "(\n    \"ko-KR\",\n    \"en-US\"\n)"), "ko");
        assert_eq!(preferred(Some("fr"), "(KO_KR, en)"), "ko");
        for langs in ["(en-US, ko)", "(fr-FR, ko_KR)", "(ja-JP)", ""] {
            assert_eq!(preferred(None, langs), "en");
        }
        assert_eq!(preferred(Some("ko"), "(en-US)"), "ko");
        assert_eq!(preferred(Some("en"), "(ko)"), "en");
    }

    #[test]
    fn weekly_requires_opt_in_and_handles_clock_changes() {
        assert!(!due(false, None, 100));
        assert!(!due(false, Some(1), 999999));
        assert!(due(true, None, 100));
        assert!(!due(true, Some(100), 604899));
        assert!(due(true, Some(100), 604900));
        assert!(due(true, Some(100), 99));
    }

    const SAMPLE: &str = r#"{"tag_name":"v0.10.0","draft":false,"prerelease":false,
        "assets":[{"name":"BakTune-arm64.zip","state":"uploaded","size":50},
                  {"name":"SHA256SUMS","state":"uploaded","size":90}]}"#;

    #[test]
    fn http_status_and_response_size() {
        let decode = |data: &[u8]| response(data, "0.10.0", None);
        assert_eq!(decode(b"404"), Some(Status::Unavailable));
        assert_eq!(decode(b"20"), None);
        assert_eq!(decode(format!("{SAMPLE}302").as_bytes()), None);
        let mut data = SAMPLE.as_bytes().to_vec();
        data.resize(LIMIT, b' ');
        data.extend(b"200");
        assert_eq!(decode(&data), Some(Status::Current));
        data.insert(0, b' ');
        assert_eq!(decode(&data), None);
    }

    #[test]
    fn preview_channel() {
        let item = |n: &str| {
            SAMPLE
                .replace("v0.10.0", &format!("v0.10.0-preview.{n}"))
                .replace("prerelease\":false", "prerelease\":true")
                .replace("BakTune-arm", "BakTune-preview-arm")
        };
        let check = |items: String| response(format!("[{items}]200").as_bytes(), "0.10.0", Some(8));
        assert_eq!(check(item("8")), Some(Status::Current));
        assert_eq!(
            check(format!("{},{}", item("10"), item("9"))),
            Some(Status::Available("v0.10.0-preview.10".into()))
        );
        assert_eq!(
            check(format!("{},{}", item("11"), SAMPLE)),
            Some(Status::Available("v0.10.0".into()))
        );
        for bad in [
            item("9/../"),
            item("09"),
            item("9").replace("SHA256SUMS", "x"),
            item("9").replace("draft\":false", "draft\":true"),
        ] {
            assert_eq!(
                check(format!("{},{}", bad, item("7"))),
                Some(Status::Current)
            );
        }
    }

    #[test]
    fn only_complete_new_stable_releases() {
        use Status::*;
        let available = Some(Available("v0.10.0".into()));
        assert_eq!(parse(SAMPLE.as_bytes(), "0.9.9", false), available);
        assert_eq!(parse(SAMPLE.as_bytes(), "0.10.0", true), available);
        assert_eq!(parse(SAMPLE.as_bytes(), "0.10.0", false), Some(Current));
        assert_eq!(parse(SAMPLE.as_bytes(), "1.0.0", true), Some(Current));
        for (key, replacement) in [
            ("draft\":false", "draft\":true"),
            ("prerelease\":false", "prerelease\":true"),
            ("arm64", "preview"),
            ("SHA256SUMS", "none"),
            ("uploaded", "new"),
            (":50", ":0"),
            (":90", ":-1"),
        ] {
            assert_eq!(
                parse(SAMPLE.replace(key, replacement).as_bytes(), "0.1.0", false),
                Some(Unavailable)
            );
        }
    }

    #[test]
    fn rejects_malformed_tags_versions_and_fields() {
        for bad in [
            "1",
            "2.1.3-beta",
            "2.3.4/../../",
            "1.-1.0",
            "01.2.3",
            "1.2.3.",
            "+1.2.3",
            "9223372036854775808.0.0",
        ] {
            assert_eq!(
                parse(SAMPLE.replace("0.10.0", bad).as_bytes(), "0.1.0", false),
                None
            );
            assert_eq!(parse(SAMPLE.as_bytes(), bad, false), None);
        }
        for bad in [
            SAMPLE.replace("false", "0"),
            SAMPLE.replace(":50", ":true"),
            SAMPLE.replace(":90", ":1.2"),
            "{}".into(),
        ] {
            assert_eq!(parse(bad.as_bytes(), "0.1.0", false), None);
        }
    }
}
