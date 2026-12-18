"""Local, bounded transport-independent timing counters for the macOS player."""

import contextlib
import os
import sqlite3
import stat
import time
from pathlib import Path

LIMIT = 256
RETENTION = 14 * 86400
ACTIONS = frozenset(
    [
        "comparison_draft",
        "passage",
        "scan",
        "setup_hint",
        "archive_inspect",
        "archive_create",
        "web_local_prompt",
        "web_local_propose",
        "take_analyze",
        "take_prepare",
        "take_list",
        "take_open",
        "take_data",
        "take_save",
        "take_export",
        "strings_inspect",
        "strings_export",
        "share",
        "share_status",
        "unshare",
        "inbox",
        "song_note",
        "cache_location",
        "create",
        "open",
        "relink",
        "storage",
        "clean",
        "cancel",
        "analyze",
        "song_prepare",
        "song_open",
        "song_data",
        "song_save",
        "song_export",
        "inspect_manifest",
        "restore_manifest",
    ]
)


def _database(home: Path) -> Path:
    base = home / "Library/Application Support/BakTune/Diagnostics"
    if base.resolve() != base:
        raise ValueError("Unexpected diagnostic path")
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = base.lstat()
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
    ):
        raise ValueError("Insecure diagnostic directory")
    db = base / "engine.sqlite3"
    for suffix in ("-wal", "-shm", "-journal"):
        if db.with_name(db.name + suffix).is_symlink():
            raise ValueError("Unexpected SQLite link")
    fd = os.open(db, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_nlink != 1
            or info.st_mode & 0o077
            or info.st_size > 1024 * 1024
        ):
            raise ValueError("Unexpected diagnostic file")
    finally:
        os.close(fd)
    return db


def record(action: object, success: bool, elapsed_ns: int) -> None:
    """Never pass request bodies, filenames or exception messages to SQLite."""
    if not isinstance(action, str) or action not in ACTIONS:
        return
    try:
        path = _database(Path.home().resolve())
        now = int(time.time())
        with contextlib.closing(sqlite3.connect(path, timeout=0)) as db, db:
            db.execute("PRAGMA trusted_schema = OFF")
            db.execute("PRAGMA secure_delete = ON")
            db.execute("PRAGMA max_page_count = 128")
            db.execute("BEGIN IMMEDIATE")
            db.execute("""
                CREATE TABLE IF NOT EXISTS events(
                    at INTEGER NOT NULL, action TEXT NOT NULL,
                    elapsed_ms INTEGER NOT NULL, outcome TEXT NOT NULL
                )
            """)
            db.execute(
                "INSERT INTO events VALUES(?, ?, ?, ?)",
                (now, action, elapsed_ns // 1_000_000, "ok" if success else "error"),
            )
            db.execute(
                """DELETE FROM events WHERE at < ? OR rowid NOT IN
                (SELECT rowid FROM events ORDER BY rowid DESC LIMIT ?)""",
                (now - RETENTION, LIMIT),
            )
    except (OSError, sqlite3.Error, ValueError, RuntimeError, OverflowError):
        # A busy, read-only or damaged store must never block an edit.
        return
