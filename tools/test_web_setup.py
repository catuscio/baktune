"""Check web-only setup in an empty HOME without contacting an AI or relay."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from connect import configure

REPO = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.name == "posix", "Mac installer")
class WebSetup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home / "Library/Application Support/BakTune"
        self.song = self.home / "합성 WAV"
        self.song.mkdir()

    def run_setup(self, *args, success=True):
        result = subprocess.run(
            [sys.executable, "-EsB", "tools/connect.py", *args],
            check=False,
            cwd=REPO,
            env={"HOME": str(self.home), "PATH": "/usr/bin:/bin"},
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(result.returncode == 0, success, result.stderr)

    def test_fresh_web_update_and_uninstall_leave_profiles_untouched(self):
        profile = self.home / ".claude.json"
        profile.write_bytes(b'{"mcpServers": {"existing": {}}}')
        before = profile.read_bytes()
        self.run_setup("--web", self.song)
        self.assertTrue(os.access(self.root / "launch", os.X_OK))
        self.assertEqual((self.root / "active").read_text(), str(REPO))
        self.run_setup("--demo", "codex", success=False)
        self.run_setup("--update")
        self.assertTrue((self.root / "web-only").is_file())
        self.assertEqual((self.root / "folder.txt").read_text(), str(self.song))
        self.assertEqual(profile.read_bytes(), before)
        for name in (".agents", ".codex", "Library/Application Support/Claude"):
            self.assertFalse((self.home / name).exists())
        self.run_setup("--remove")
        self.assertEqual(profile.read_bytes(), before)
        for name in ("web-only", "active", "launch", "folder.txt"):
            self.assertFalse((self.root / name).exists())

    def test_ambiguous_scope_fails_before_activation(self):
        self.run_setup("--web", self.home, success=False)
        self.run_setup("--web", ".", success=False)
        self.run_setup("--web", self.song, "codex", success=False)
        profile = self.home / ".claude.json"
        alias = {"command": str(self.root / "launch")}
        profile.write_text(json.dumps({"mcpServers": {"alias": alias}}))
        self.run_setup("--web", self.song, success=False)
        self.assertFalse((self.root / "active").exists())
        self.assertFalse((self.root / "folder.txt").exists())

    def test_cannot_rescope_local_demo(self):
        configure(self.home, None, ["codex"])
        self.run_setup("--web", self.song, success=False)
        self.assertEqual((self.root / "folder.txt").read_bytes(), b"")
        self.assertFalse((self.root / "web-only").exists())
