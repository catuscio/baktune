"""Configure selected local clients after a successful runtime check."""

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
    Path(f.name).replace(path)


def configure(home, folder, clients, *, remove=False):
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
    pending = {}
    for client in configs if remove else clients:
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
        if remove:
            if old is not None:
                new = disconnect(path, old, entry)
                if new != old:
                    pending[path] = (old, new)
            continue
        if client == "codex":
            tomllib.loads(new.decode())
        pending[path] = (old, new)
    backups = root / "Backups" / uuid4().hex
    for path, (old, _) in pending.items():
        if old is not None:
            write(backups / path.name, old)
    for path, (old, new) in pending.items():
        if (path.read_bytes() if path.exists() else None) != old:
            raise ValueError(f"Configuration changed during setup: {path.name}")
        write(path, new)
    if remove or folder is not None:
        skills(home, root, clients, remove, write)
    if remove:
        for name in ("launch", "folder.txt", "active"):
            path = root / name
            if path.is_file() and not path.is_symlink():
                retire(home, path)
        retire_runtimes(home, root)
        return
    write(root / "folder.txt", b"" if folder is None else os.fsencode(folder))
    if __name__ == "__main__":
        release = Path(__file__).resolve().parents[1]
        write(root / "active", os.fsencode(release))
        write(root / "launch", (release / "tools/mac/launch").read_bytes())
        (root / "launch").chmod(0o700)
        retire_runtimes(home, root, release)


if __name__ == "__main__":
    import sys

    home = Path.home().resolve()
    if sys.argv[1] == "--update":
        previous = (home / "Library/Application Support/BakTune/folder.txt").read_text()
        configure(home, Path(previous) if previous else None, [])
    elif sys.argv[1] == "--demo":
        configure(home, None, sys.argv[2:])
    else:
        configure(
            home, Path(sys.argv[1]), sys.argv[2:], remove=sys.argv[1] == "--remove"
        )
