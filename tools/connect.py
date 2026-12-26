"""Configure local clients and preserve separately installed skills."""

import json
import os
import re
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


def _existing_pair(root):
    """Recheck ownership under the setup lock, including for older updaters.

    Preview 11 used a local venv. Its bundled launcher copy and player receipt
    are still present even if the original app or interpreter is gone.
    """

    def read(path):
        if (
            path.resolve() != path
            or not path.is_file()
            or not 0 < path.stat().st_size <= 16384
        ):
            raise ValueError("Missing or linked BakTune installation")
        return path.read_bytes()

    active = read(root / "active")
    previous = Path(os.fsdecode(active))
    if (
        previous.parent != root
        or not re.fullmatch(r"runtime\.[A-Za-z0-9]{8}", previous.name)
        or os.fsencode(previous) != active
    ):
        raise ValueError("Unexpected BakTune installation")
    read(previous / ".player.json")
    launcher = read(root / "launch")
    if launcher != read(previous / "tools/mac/launch"):
        raise ValueError("Preserving customized BakTune launcher")
    return {"launch": launcher, "active": active}


def configure(home, folder, clients, *, remove=False, chat=False, refresh=False):
    if refresh and (clients or remove or chat or folder is not None):
        raise ValueError("Refresh cannot change the connection scope")
    if chat and (remove or folder is not None or len(clients) != 1):
        raise ValueError("Choose one assistant without a recording folder")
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
    entry = {"command": str(root / "launch"), "args": ["--chat"] if chat else []}
    previous = {**entry, "args": [] if chat else ["--chat"]}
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
    if installed and not remove:
        raise ValueError("Disconnect the legacy web installation before adding clients")
    if any(client not in configs for client in clients):
        raise ValueError("Unknown AI app")
    pending = {}
    for client in configs if remove and not installed else clients:
        path = configs[client]
        if path.is_symlink():
            raise ValueError(f"Linked configuration: {path.name}")
        old = path.read_bytes() if path.exists() else None
        existing = (
            tomllib.loads(old.decode()).get("mcp_servers", {})
            if old is not None and client == "codex"
            else json.loads(old).get("mcpServers", {})
            if old is not None
            else {}
        ).get("baktune")
        managed = previous if existing == previous else entry
        if remove:
            if old is not None:
                new = disconnect(path, old, managed)
                if new != old:
                    pending[path] = (old, new)
            continue
        source = old
        if existing == previous and old:
            # Only migrate the managed launch command, never a custom server.
            source = disconnect(path, old, previous)
        if client == "codex":
            text = (source or b"").decode()
            table = tomllib.loads(text).get("mcp_servers", {})
            new = (
                text
                + "\n[mcp_servers.baktune]\ncommand = "
                + json.dumps(entry["command"], ensure_ascii=False)
                + "\nargs = "
                + json.dumps(entry["args"])
                + "\n"
            ).encode()
        else:
            data = json.loads(source if source is not None else b"{}")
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
    registered = bool(pending)
    backups = root / "Backups" / uuid4().hex
    for path, (old, _) in pending.items():
        if old is not None:
            write(backups / path.name, old)
    release = Path(__file__).resolve().parents[1]
    if not remove:
        prior = {}
        state = {"folder.txt": b"" if folder is None else os.fsencode(folder)}
        if refresh:
            # A disconnected external drive must not block an app update.
            # Leave folder permissions and every client profile unchanged.
            scope = root / "folder.txt"
            if scope.is_symlink() or not scope.is_file():
                raise ValueError("Missing recording scope")
            if (release / ".embedded").is_file():
                prior = _existing_pair(root)
            state.clear()
        if chat and (root / "folder.txt").is_file():
            # Never read or grant an earlier client's recording folder on launch.
            state.clear()
        if __name__ == "__main__":
            launcher = "launch" if (release / ".embedded").is_file() else "launch-dev"
            state["launch"] = (release / "tools/mac" / launcher).read_bytes()
            state["active"] = os.fsencode(release)
        for name, content in state.items():
            path = root / name
            if path.is_symlink():
                raise ValueError(f"Linked installation setting: {name}")
            before = path.read_bytes() if path.exists() else None
            if name in prior and before != prior[name]:
                raise ValueError("Installation changed during setup")
            if before != content:
                pending[path] = (before, content)
    if remove:
        # Revoke model consent in the same transaction as the client settings.
        # The verified pack bytes remain available for a future explicit opt-in.
        packs = root / "AnalysisPacks"
        prefs = packs / "active.json"
        if packs.is_symlink() or packs.is_junction() or prefs.is_symlink():
            raise ValueError("Linked analysis pack settings")
        if prefs.is_file() and prefs.stat().st_size <= 512:
            pending[prefs] = (prefs.read_bytes(), b"{}")
    if remove or root / "folder.txt" in pending:
        # Remove proposals and snapshots. Local notes and their musician
        # decisions are scoped separately by folder and song.
        link = root / "DesktopLink"
        if link.is_symlink() or link.is_junction():
            raise ValueError("Linked desktop handoff")
        for name in ("shared.json", "reply.json"):
            path = link / name
            if path.is_file() and not path.is_symlink():
                pending[path] = (path.read_bytes(), b"{}")
    if not installed and (chat or remove or refresh or folder is not None):
        skills(
            home, root, clients, remove, write, activate=lambda: apply_settings(pending)
        )
    else:
        apply_settings(pending)
    if remove:
        for name in ("launch", "folder.txt", "active", "player-ready", "web-only"):
            path = root / name
            if path.is_file() and not path.is_symlink():
                retire(home, path)
        retire_runtimes(home, root)
        return None
    # A previous launch cannot confirm that this new draft reached a player.
    # Activation has already committed. Failed housekeeping must not tell the
    # updater to roll back the app while leaving the new connection active.
    try:
        (root / "player-ready").unlink(missing_ok=True)
        if __name__ == "__main__" and root / "active" in pending:
            retire_runtimes(home, root, release)
    except (OSError, ValueError):
        print("BAKTUNE_CLEANUP_PENDING")
    return registered or root / "active" in pending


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
    if sys.argv[1] == "--connect":
        changed = configure(home, None, sys.argv[2:], chat=True)
        if changed:
            print("BAKTUNE_REGISTERED")
    elif sys.argv[1] == "--update":
        configure(home, None, [], refresh=True)
    elif sys.argv[1] == "--web":
        raise ValueError("Use a local AI client")
    elif sys.argv[1] == "--demo":
        configure(home, None, sys.argv[2:])
    else:
        configure(
            home, Path(sys.argv[1]), sys.argv[2:], remove=sys.argv[1] == "--remove"
        )
