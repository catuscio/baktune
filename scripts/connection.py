"""A connection can only see the directory chosen in its own native picker."""

import os
import re
import tempfile
from contextlib import contextmanager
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


def progress(home, stage, runtime):
    """Best-effort setup feedback. Never create a session or expose song data."""
    if installation(home) == home:
        return
    try:
        if not active(home, runtime) or not (home / "folder.txt").is_file():
            return
        with tempfile.NamedTemporaryFile(dir=home, delete=False) as marker:
            marker.write(f"{runtime.name}\n{stage}".encode())
        Path(marker.name).replace(home / "progress")
    except OSError:
        # The musician may close a connection while a player task finishes.
        return


_MEASURE = ("analyzing", "measured", "interrupted")
_PROGRESS = {
    "analyze": _MEASURE,
    "screen_performance": _MEASURE,
    "measure_window": _MEASURE,
    "inspect_passage": _MEASURE,
    "song_prepare": ("preparing", "comparison", "comparison_stopped"),
    "preview_performance": ("preparing", "preview", "comparison_stopped"),
}


@contextmanager
def reporting(home, runtime, action):
    """Only completed work can announce a measurement or a playable version."""
    stages = _PROGRESS.get(action)
    if not home or not stages:
        yield
        return
    started, finished, stopped = stages
    progress(home, started, runtime)
    try:
        yield
    except BaseException:
        progress(home, stopped, runtime)
        raise
    else:
        progress(home, finished, runtime)
