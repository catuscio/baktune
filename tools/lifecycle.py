"""Keep local edits and retire only BakTune-owned files."""

import hashlib
import json
import re
import tempfile
import tomllib
from contextlib import ExitStack
from pathlib import Path
from uuid import uuid4

from install_skill import NAMES, install


def digest(folder):
    if not folder.is_dir() or folder.is_symlink():
        return None
    result = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            return None
        if (
            path.is_file()
            and not ("__pycache__" in path.parts and path.suffix == ".pyc")
            and path.name != ".DS_Store"
        ):
            result.update(path.relative_to(folder).as_posix().encode() + b"\0")
            with path.open("rb") as stream:
                result.update(hashlib.file_digest(stream, "sha256").digest())
    return result.hexdigest()


def retire(home, path):
    if (home / ".Trash").is_symlink():
        raise ValueError("Linked Trash directory")
    trash = home / ".Trash" / ("BakTune-" + uuid4().hex)
    trash.mkdir(mode=0o700, parents=True)
    return path.rename(trash / path.name)


def _restore(source, destination, expected):
    # Never roll an install back over an independently changed copy.
    if (
        not destination.exists()
        and not destination.is_symlink()
        and digest(source) == expected
    ):
        source.rename(destination)


def _receipt(record):
    if record.is_symlink():
        raise ValueError("Linked skill receipt")
    return record.read_bytes() if record.exists() else None


def _record(write, record, expected, new):
    if _receipt(record) != expected:
        raise ValueError("Skill receipt changed during setup")
    if new is None:
        record.unlink()
    else:
        write(record, new)


def _stage(staging, location):
    location.mkdir(parents=True, exist_ok=True)
    temp = staging.enter_context(
        tempfile.TemporaryDirectory(dir=location, prefix=".baktune-")
    )
    staged = install("baktune", Path(temp), managed=True)
    current = digest(staged)
    if current is None:
        raise ValueError("Incomplete staged skill")
    return staged, current


def _change(home, path, tracked, wanted, staging, rollback):
    key = str(path.relative_to(home))
    if (not wanted and key not in tracked) or path.is_symlink():
        return
    previous = tracked.get(key)
    if path.exists() and not previous:
        print(f"직접 설치한 스킬을 보존했어요 · {key}")
        return
    candidate = _stage(staging, path.parent) if wanted else None
    if path.exists():
        if not previous or digest(path) != previous:
            print(f"수정한 스킬을 보존했어요 · {key}")
            return
        if candidate and previous == candidate[1]:
            return
        backup = retire(home, path)
        rollback.callback(_restore, backup, path, previous)
    tracked.pop(key, None)
    if candidate:
        staged, current = candidate
        if path.exists() or path.is_symlink():
            raise ValueError("Skill changed during setup")
        staged.rename(path)
        rollback.callback(_restore, path, staged, current)
        tracked[key] = current


def skills(home, root, clients, remove, write, *, activate=None):
    """Stage one skill per client, restoring old receipts and files on failure."""
    record = root / "installed-skills.json"
    old = _receipt(record)
    tracked = json.loads(old) if old is not None else {}
    if not isinstance(tracked, dict):
        raise ValueError("Invalid skill receipt")
    with ExitStack() as staging, ExitStack() as rollback:
        for client, parent in [("codex", ".agents"), ("claude", ".claude")]:
            location = home / parent / "skills"
            if location.resolve() != location:
                continue
            if client not in clients and not remove:
                # A receipt can outlive an intentionally removed skill. Only
                # an explicit connection may create a missing installation.
                # An old alias alone does not authorize another trigger.
                main = location / "baktune"
                owned = tracked.get(str(main.relative_to(home)))
                if not owned or digest(main) != owned:
                    continue
            for name in NAMES:
                wanted = not remove and name == "baktune"
                path = location / name
                _change(home, path, tracked, wanted, staging, rollback)
                if remove:
                    # A retained user edit must not cause an installation when
                    # another client is connected after uninstalling.
                    tracked.pop(str(path.relative_to(home)), None)
        new = json.dumps(tracked).encode() if tracked else None
        if old != new:
            _record(write, record, old, new)
            rollback.callback(_record, write, record, new, old)
        if activate:
            activate()
        rollback.pop_all()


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
            + "\nargs = "
            + json.dumps(entry["args"])
            + "\n"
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
            )
        ) and (
            (path / ".venv/pyvenv.cfg").is_file()
            or (
                (path / ".embedded").is_file()
                and (path / ".player.json").is_file()
                and (path / ".venv/bin/python").is_symlink()
            )
        ):
            retire(home, path)
