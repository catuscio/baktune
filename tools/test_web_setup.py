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

    def test_only_uninstall_resets_pack_consent_across_reinstall(self):
        self.run_setup("--connect", "codex")
        folder = self.root / "AnalysisPacks"
        folder.mkdir(mode=0o700)
        prefs = folder / "active.json"
        settings = b'{"small":"enabled","guitar":"enabled"}'
        prefs.write_bytes(settings)
        model = folder / "small0.onnx"
        model.write_bytes(b"retained")
        for args in (("--connect", "codex"), ("--update",), ("--demo", "codex")):
            self.run_setup(*args)
            self.assertEqual(prefs.read_bytes(), settings)
        for args in (("--remove",), ("--connect", "codex"), ("--remove",)):
            self.run_setup(*args)
            self.assertEqual(json.loads(prefs.read_bytes()), {})
            self.assertEqual(model.read_bytes(), b"retained")

    def test_uninstall_rejects_linked_pack_settings(self):
        self.run_setup("--connect", "codex")
        folder = self.root / "AnalysisPacks"
        target = self.home / "keep"
        target.mkdir()
        private = target / "active.json"
        private.write_text("unchanged")
        folder.symlink_to(target)
        self.run_setup("--remove", success=False)
        folder.unlink()
        folder.mkdir()
        (folder / "active.json").symlink_to(private)
        self.run_setup("--remove", success=False)
        self.assertEqual(private.read_text(), "unchanged")
        self.assertIn("baktune", (self.home / ".codex/config.toml").read_text())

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
