"""Reject new remote installs and allow removal of legacy markers."""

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

    def test_preserve_existing_profiles_when_removing_legacy_mode(self):
        profile = self.home / ".claude.json"
        before = b'{"mcpServers":{"existing":{}}}'
        profile.write_bytes(before)
        self.root.mkdir(parents=True)
        marker = self.root / "web-only"
        marker.write_text("1")
        (self.root / "folder.txt").write_text(str(self.song))
        self.run_setup("--update", success=False)
        self.run_setup("--demo", "codex", success=False)
        self.run_setup("--remove")
        self.assertFalse(marker.exists())
        self.assertEqual(profile.read_bytes(), before)

    def test_ambiguous_scope_fails_before_activation(self):
        self.run_setup("--web", self.song, success=False)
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
