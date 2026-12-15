"""Exercise platform operations against synthetic files only."""

import os
import tempfile
import unittest
from pathlib import Path, PureWindowsPath
from unittest.mock import patch

import platform_io
from delivery import publication_lock
from platform_io import acquire, check_running, lock_file, relative_path


class PlatformIO(unittest.TestCase):
    def test_cross_drive(self):
        with patch.object(platform_io, "Path", PureWindowsPath):
            self.assertEqual(relative_path(r"D:\song.wav", r"C:\out"), r"D:\song.wav")

    def test_process_check(self):
        check_running(os.getpid())
        for pid in (0, -1, "1", None, True, 2**32):
            with self.assertRaises(ProcessLookupError):
                check_running(pid)

    def test_lock_and_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "Song.baktune" / "decisions"
            base.mkdir(parents=True)
            path = base / "write.lock"
            snapshot = base / "snapshot.json"
            snapshot.touch()
            with self.assertRaises(FileNotFoundError), publication_lock(snapshot):
                self.fail("Publication must fail if the lock file is missing")
            path.touch()
            with (
                publication_lock(snapshot),
                lock_file(path) as other,
                self.assertRaises(BlockingIOError),
            ):
                acquire(other, wait=False)
            with lock_file(path) as other:
                acquire(other, wait=False)
            self.assertEqual(path.read_bytes(), b"")

    @unittest.skipIf(os.name == "nt", "Creating symlinks may need extra permissions")
    def test_refuse_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "alias"
            path.symlink_to(Path(tmp) / "real")
            with self.assertRaises(OSError):
                lock_file(path)
            self.assertFalse(path.exists())
