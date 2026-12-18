//! Preserve the standard Mac menus while routing Save and Quit through the editor.
use tauri::{
    AppHandle, Manager, Wry,
    menu::{Menu, MenuEvent, MenuItem, MenuItemKind, PredefinedMenuItem},
};

const SAVE: &str = "save-comparison-draft";
const QUIT: &str = "quit-player";

struct EditorMenu {
    save: MenuItem<Wry>,
    quit: MenuItem<Wry>,
}

pub fn create(app: &AppHandle) -> tauri::Result<Menu<Wry>> {
    let menu = Menu::default(app)?;
    let items = menu.items()?;
    let Some(MenuItemKind::Submenu(program)) = items.first() else {
        return Ok(menu);
    };
    // The predefined Quit calls NSApplication.terminate directly and can
    // bypass Tauri's close request. Keep the standard title and shortcut.
    let title = PredefinedMenuItem::quit(app, None)?.text()?;
    let quit = MenuItem::with_id(app, QUIT, &title, true, Some("CmdOrCtrl+Q"))?;
    for item in program.items()? {
        if let MenuItemKind::Predefined(previous) = item
            && previous.text()? == title
        {
            program.remove(&previous)?;
            program.append(&quit)?;
            break;
        }
    }
    let save = MenuItem::with_id(
        app,
        SAVE,
        "Save Comparison Draft",
        false,
        Some("CmdOrCtrl+S"),
    )?;
    if let Some(MenuItemKind::Submenu(file)) = items.get(1) {
        file.prepend(&save)?;
    }
    app.manage(EditorMenu { save, quit });
    Ok(menu)
}

pub fn update(app: &AppHandle, can_save: bool, en: bool) -> tauri::Result<()> {
    if let Some(menu) = app.try_state::<EditorMenu>() {
        menu.save.set_text(if en {
            "Save Comparison Draft"
        } else {
            "비교안 초안 저장"
        })?;
        menu.save.set_enabled(can_save)?;
        menu.quit
            .set_text(if en { "Quit BakTune" } else { "박튠 종료" })?;
    }
    Ok(())
}

pub fn handle(app: &AppHandle, event: MenuEvent) {
    if event.id() == SAVE {
        if let Some(web) = app.get_webview_window("main") {
            let _ = web.eval("window.saveBakTuneDraft?.()");
        }
    } else if event.id() == QUIT && !super::home_busy(app) && !super::flush_editor(app) {
        app.exit(0);
    }
}

#[cfg(feature = "probe")]
#[tauri::command]
pub fn probe_editor_menu(app: AppHandle, action: String) -> Result<bool, &'static str> {
    if std::env::var_os("BAKTUNE_MENU_PROBE").is_none() {
        return Ok(false);
    }
    if action == "check" {
        return Ok(true);
    }
    let id = if action == "save" { SAVE } else { QUIT };
    let menu = app.menu().ok_or("Missing player menu")?;
    let button = menu
        .items()
        .map_err(|_| "Missing submenus")?
        .iter()
        .find_map(|item| {
            let entry = item.as_submenu()?.get(id)?;
            entry.as_menuitem().cloned()
        })
        .ok_or("Menu action not registered")?;
    if !button.is_enabled().unwrap_or(false) {
        return Err("Menu action was disabled");
    }
    handle(
        &app,
        MenuEvent {
            id: button.id().clone(),
        },
    );
    Ok(true)
}
