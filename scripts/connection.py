"""A connection can only see the directory chosen in its own native picker."""

import os
import re
from pathlib import Path

SUPPORT = Path.home().resolve() / "Library/Application Support/BakTune"


def installation(home):
    if home.parent.name == "Connections" and re.fullmatch(r"[0-9a-f]{32}", home.name):
        return home.parent.parent
    return home


def desktop_home():
    key = os.environ.get("BAKTUNE_CONNECTION")
    if key is None:
        return SUPPORT
    if not re.fullmatch(r"[0-9a-f]{32}", key):
        raise ValueError("Invalid BakTune session")
    home = SUPPORT / "Connections" / key
    if home.resolve() != home or not home.is_dir():
        raise ValueError("Reopen the player from your assistant.")
    return home


def active(home, runtime):
    base = installation(home)
    marker = base / "active"
    return (
        runtime.parent == base
        and home.is_dir()
        and runtime.is_dir()
        and base.resolve() == base
        and home.resolve() == home
        and not runtime.is_symlink()
        and not marker.is_symlink()
        and marker.is_file()
        and marker.read_text() == str(runtime)
    )
