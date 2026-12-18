"""Bind an agent installation to a specific build and its bundled interpreter."""

import hashlib
import json
import sys
from pathlib import Path


def receipt(player: Path):
    with player.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    build = hashlib.sha256((player.parents[1] / "Info.plist").read_bytes()).hexdigest()
    return {"player": str(player), "sha256": checksum, "build": build}


def matches(root: Path, player: Path):
    try:
        python = player.parents[1] / "Resources/runtime/bin/python3"
        return (
            (root / ".venv/bin/python").samefile(python)
            and not (root / ".player.json").is_symlink()
            and json.loads((root / ".player.json").read_bytes()) == receipt(player)
        )
    except (OSError, ValueError):
        return False


if __name__ == "__main__":
    mode, directory, binary = sys.argv[1:]
    root, player = Path(directory), Path(binary).resolve(strict=True)
    if mode == "check":
        sys.exit(0 if matches(root, player) else 1)
    if mode != "bind" or root != Path.cwd():
        sys.exit(64)
    with (root / ".player.json").open("x") as output:
        json.dump(receipt(player), output)
