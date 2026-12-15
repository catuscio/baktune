"""Activate a local client installation or a separate web connector installation."""

import json
import os
import tempfile
import tomllib
from pathlib import Path
from uuid import uuid4

from lifecycle import disconnect, retire, retire_runtimes, skills


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    staged = Path(f.name)
    try:
        if path.name == "launch":
            staged.chmod(0o700)
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


def apply_settings(pending):
    written = []
    try:
        for path, (old, new) in pending.items():
            if (
                path.is_symlink()
                or (path.read_bytes() if path.exists() else None) != old
            ):
                raise ValueError(f"Configuration changed during setup: {path.name}")
            write(path, new)
            written.append(path)
    except Exception:
        for path in reversed(written):
            old, new = pending[path]
            if not path.is_symlink() and path.is_file() and path.read_bytes() == new:
                if old is None:
                    path.unlink()
                else:
                    write(path, old)
        raise


def check_web_scope(root, configs, entry, installed):
    if not installed:
        for name in ("active", "folder.txt", "launch", "installed-skills.json"):
            path = root / name
            if path.is_symlink() or path.exists():
                raise ValueError("Disconnect the local installation before web setup")
    for client, path in configs.items():
        if path.is_symlink():
            raise ValueError(f"Linked configuration: {path.name}")
        if not path.exists():
            continue
        text = path.read_text()
        table = (
            tomllib.loads(text).get("mcp_servers", {})
            if client == "codex"
            else json.loads(text).get("mcpServers", {})
        )
        if "baktune" in table or any(
            isinstance(server, dict) and server.get("command") == entry["command"]
            for server in table.values()
        ):
            raise ValueError(f"Disconnect BakTune first: {path.name}")


def configure(home, folder, clients, *, remove=False, web=False):
    root = home / "Library/Application Support/BakTune"
    if root.is_symlink():
        raise ValueError("Linked BakTune support directory")
    if not remove and folder is not None:
        folder = folder.resolve(strict=True)
    if (
        not remove
        and folder is not None
        and (
            not folder.is_dir()
            or folder in (home, Path("/"))
            or root.is_relative_to(folder)
            or folder.is_relative_to(root)
        )
    ):
        raise ValueError("Choose a dedicated recording folder")
    entry = {"command": str(root / "launch"), "args": []}
    configs = {
        "codex": home / ".codex/config.toml",
        "desktop": home
        / "Library/Application Support/Claude/claude_desktop_config.json",
        "claude": home / ".claude.json",
    }
    marker = root / "web-only"
    if marker.is_symlink():
        raise ValueError("Linked installation mode")
    installed = marker.exists()
    if installed and not web and not remove:
        raise ValueError("Disconnect the web installation before adding local clients")
    if web:
        if clients or remove or folder is None:
            raise ValueError("Web setup requires a folder without local clients")
        check_web_scope(root, configs, entry, installed)
    pending = {}
    for client in configs if remove and not installed else clients:
        path = configs[client]
        if path.is_symlink():
            raise ValueError(f"Linked configuration: {path.name}")
        old = path.read_bytes() if path.exists() else None
        if remove:
            if old is not None:
                new = disconnect(path, old, entry)
                if new != old:
                    pending[path] = (old, new)
            continue
        if client == "codex":
            text = (old or b"").decode()
            table = tomllib.loads(text).get("mcp_servers", {})
            new = (
                text
                + "\n[mcp_servers.baktune]\ncommand = "
                + json.dumps(entry["command"], ensure_ascii=False)
                + "\nargs = []\n"
            ).encode()
        else:
            data = json.loads(old if old is not None else b"{}")
            table = data.setdefault("mcpServers", {})
            new = json.dumps(
                {**data, "mcpServers": {**table, "baktune": entry}},
                ensure_ascii=False,
                indent=2,
            ).encode()
        if "baktune" in table:
            if table["baktune"] != entry:
                raise ValueError(f"Existing BakTune entry in {path.name}")
            continue
        if client == "codex":
            tomllib.loads(new.decode())
        pending[path] = (old, new)
    backups = root / "Backups" / uuid4().hex
    for path, (old, _) in pending.items():
        if old is not None:
            write(backups / path.name, old)
    if not web and not installed and (remove or folder is not None):
        skills(home, root, clients, remove, write)
    if remove:
        apply_settings(pending)
        for name in ("launch", "folder.txt", "active", "player-ready", "web-only"):
            path = root / name
            if path.is_file() and not path.is_symlink():
                retire(home, path)
        retire_runtimes(home, root)
        return
    state = {"folder.txt": b"" if folder is None else os.fsencode(folder)}
    if web:
        state["web-only"] = b"1"
    release = Path(__file__).resolve().parents[1]
    if __name__ == "__main__":
        state["launch"] = (release / "tools/mac/launch").read_bytes()
        state["active"] = os.fsencode(release)
    for name, content in state.items():
        path = root / name
        if path.is_symlink():
            raise ValueError(f"Linked installation setting: {name}")
        pending[path] = (path.read_bytes() if path.exists() else None, content)
    apply_settings(pending)
    (root / "player-ready").unlink(missing_ok=True)
    if __name__ == "__main__":
        retire_runtimes(home, root, release)


if __name__ == "__main__":
    import sys

    home = Path.home().resolve()
    root = home / "Library/Application Support/BakTune"
    if root.is_symlink():
        raise ValueError("Linked BakTune support directory")
    root.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        import fcntl

        # Serialize the mode check and activation across setup processes.
        lock = os.open(
            root / ".setup.lock", os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600
        )
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    if sys.argv[1] == "--update":
        previous = (home / "Library/Application Support/BakTune/folder.txt").read_text()
        configure(
            home,
            Path(previous) if previous else None,
            [],
            web=(root / "web-only").exists(),
        )
    elif sys.argv[1] == "--web":
        if len(sys.argv) != 3 or not Path(sys.argv[2]).is_absolute():
            raise ValueError("Use --web with one absolute recording folder")
        configure(home, Path(sys.argv[2]), [], web=True)
    elif sys.argv[1] == "--demo":
        configure(home, None, sys.argv[2:])
    else:
        configure(
            home, Path(sys.argv[1]), sys.argv[2:], remove=sys.argv[1] == "--remove"
        )
