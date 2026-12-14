"""Configure selected local clients after a successful runtime check."""

import json
import os
import shutil
import tempfile
import tomllib
from pathlib import Path
from uuid import uuid4

from install_skill import install


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    Path(f.name).replace(path)


def configure(home, folder, clients):
    root = home / "Library/Application Support/BakTune"
    folder = folder.resolve(strict=True)
    if (
        not folder.is_dir()
        or folder in (home, Path("/"))
        or root.is_relative_to(folder)
        or folder.is_relative_to(root)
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
    for client in clients:
        path = configs[client]
        if path.is_symlink():
            raise ValueError(f"Linked configuration: {path.name}")
        old = path.read_bytes() if path.exists() else None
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
    for client, parent in [("codex", ".agents"), ("claude", ".claude")]:
        if client in clients:
            for name in ["baktune", "baktune-drums", "baktune-guitar", "baktune-bass"]:
                location = home / parent / "skills"
                if not os.path.lexists(location / name):
                    install(name, location)
    for path, (old, new) in pending.items():
        if (path.read_bytes() if path.exists() else None) != old:
            raise ValueError(f"Configuration changed during setup: {path.name}")
        write(path, new)
    write(root / "folder.txt", os.fsencode(folder))
    if __name__ == "__main__":
        release = Path(__file__).resolve().parents[1]
        write(root / "active", os.fsencode(release))
        shutil.copy2(release / "tools/mac/launch", root / "launch")


if __name__ == "__main__":
    import sys

    configure(Path.home(), Path(sys.argv[1]), sys.argv[2:])
