"""Keep local edits and retire only BakTune-owned files."""

import hashlib
import json
import re
import tomllib
from uuid import uuid4

from install_skill import install


def digest(folder):
    result = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        if path.is_symlink():
            return None
        if (
            path.is_file()
            and "__pycache__" not in path.parts
            and path.name != ".DS_Store"
        ):
            result.update(path.relative_to(folder).as_posix().encode() + b"\0")
            result.update(hashlib.sha256(path.read_bytes()).digest())
    return result.hexdigest()


def retire(home, path):
    trash = home / ".Trash" / ("BakTune-" + uuid4().hex)
    trash.mkdir(mode=0o700, parents=True)
    path.rename(trash / path.name)


def skills(home, root, clients, remove, write):
    record = root / "installed-skills.json"
    tracked = json.loads(record.read_bytes()) if record.exists() else {}
    if not remove and not clients and not tracked:
        return
    for client, parent in [("codex", ".agents"), ("claude", ".claude")]:
        location = home / parent / "skills"
        for name in ("baktune", "baktune-bass", "baktune-drums", "baktune-guitar"):
            path = location / name
            key = str(path.relative_to(home))
            if client not in clients and key not in tracked:
                continue
            if path.is_symlink() or location.resolve() != location:
                continue
            if path.exists():
                if not tracked.get(key) or tracked[key] != digest(path):
                    print(f"직접 설치하거나 수정한 스킬을 보존했어요 · {key}")
                    continue
                retire(home, path)
            tracked.pop(key, None)
            if not remove:
                tracked[key] = digest(install(name, location))
    if tracked:
        write(record, json.dumps(tracked).encode())
    elif record.exists():
        record.unlink()


def disconnect(path, old, entry):
    if path.suffix == ".toml":
        data = tomllib.loads(old.decode())
        table = data.get("mcp_servers", {})
        if "baktune" not in table:
            return old
        if table.pop("baktune") != entry:
            raise ValueError(
                "Custom BakTune server in config.toml. Remove it manually."
            )
        block = (
            "\n[mcp_servers.baktune]\ncommand = "
            + json.dumps(entry["command"], ensure_ascii=False)
            + "\nargs = []\n"
        ).encode()
        new = old.replace(block, b"", 1)
        if not table:
            data.pop("mcp_servers")
        parsed = tomllib.loads(new.decode())
        if parsed.get("mcp_servers") == {}:
            parsed.pop("mcp_servers")
        if parsed != data:
            raise ValueError("Edited TOML. Remove only the BakTune entry manually.")
        return new
    data = json.loads(old)
    table = data.get("mcpServers", {})
    if "baktune" not in table:
        return old
    if table.pop("baktune") != entry:
        raise ValueError(f"Custom BakTune server in {path.name}. Remove it manually.")
    return json.dumps(data, ensure_ascii=False, indent=2).encode()


def retire_runtimes(home, root, keep=None):
    for path in root.glob("runtime.*"):
        if (
            path == keep
            or path.is_symlink()
            or not re.fullmatch(r"runtime\.[A-Za-z0-9]{8}", path.name)
        ):
            continue
        if all(
            (path / item).is_file()
            for item in (
                "tools/connect.py",
                "scripts/mcp_server.py",
                "tools/mac/launch",
                ".venv/pyvenv.cfg",
            )
        ):
            retire(home, path)
