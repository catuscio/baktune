"""Check installer merges with temporary client profiles."""

import json
import tempfile
import tomllib
import unittest
from pathlib import Path

from connect import apply_settings, configure


class Setup(unittest.TestCase):
    def test_start_connects_only_the_requested_client_and_preserves_legacy_scope(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        song = home / "song"
        song.mkdir()
        configure(home, song, ["codex", "desktop", "claude"])
        root = home / "Library/Application Support/BakTune"
        codex = home / ".codex/config.toml"
        desktop = home / "Library/Application Support/Claude/claude_desktop_config.json"
        other = desktop.read_bytes()
        prior = (root / "folder.txt").stat()
        self.assertTrue(configure(home, None, ["codex"], chat=True))
        self.assertEqual(
            tomllib.loads(codex.read_text())["mcp_servers"]["baktune"]["args"],
            ["--chat"],
        )
        self.assertEqual(desktop.read_bytes(), other)
        self.assertEqual((root / "folder.txt").stat().st_ino, prior.st_ino)
        ready = root / "player-ready"
        ready.write_text("previous session")
        self.assertFalse(configure(home, None, ["codex"], chat=True))
        self.assertFalse(ready.exists())
        self.assertTrue(configure(home, None, ["desktop"], chat=True))
        self.assertFalse(configure(home, None, ["desktop"], chat=True))
        self.assertEqual(
            json.loads(desktop.read_bytes())["mcpServers"]["baktune"]["args"],
            ["--chat"],
        )
        configure(home, song, ["codex"])
        self.assertEqual(
            tomllib.loads(codex.read_text())["mcp_servers"]["baktune"]["args"], []
        )
        configure(home, None, [], remove=True)
        self.assertNotIn("baktune", json.loads(desktop.read_bytes())["mcpServers"])

    def test_start_does_not_override_a_custom_command(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        path = home / ".claude.json"
        old = b'{"mcpServers":{"baktune":{"command":"custom","args":[]}}}'
        path.write_bytes(old)
        with self.assertRaises(ValueError):
            configure(home, None, ["claude"], chat=True)
        self.assertEqual(path.read_bytes(), old)

    def test_reconnect_expires_snapshot_and_reply_but_preserves_song_notes(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        root = home / "Library/Application Support/BakTune"
        first, second = home / "first", home / "second"
        first.mkdir()
        second.mkdir()
        configure(home, first, ["codex"])
        marker = root / "folder.txt"
        before = marker.stat()
        link = root / "DesktopLink"
        link.mkdir()
        notes = link / "notes-example.json"
        notes.write_text('{"notes": []}')
        for kind in ("shared", "reply"):
            (link / (kind + ".json")).write_text('{"token":"song"}')
        configure(home, first, [])
        self.assertEqual(before.st_ino, marker.stat().st_ino)
        self.assertEqual(before.st_ctime_ns, marker.stat().st_ctime_ns)
        for kind in ("shared", "reply"):
            self.assertIn("song", (link / (kind + ".json")).read_text())
        configure(home, second, [])
        configure(home, first, [])
        for kind in ("shared", "reply"):
            path = link / (kind + ".json")
            self.assertEqual(json.loads(path.read_bytes()), {})
            path.write_text('{"token":"next"}')
        configure(home, first, [], remove=True)
        for kind in ("shared", "reply"):
            self.assertEqual(json.loads((link / (kind + ".json")).read_bytes()), {})
        self.assertEqual(notes.read_text(), '{"notes": []}')

    def test_merge(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            folder = home / "곡 WAV"
            folder.mkdir()
            path = home / ".codex/config.toml"
            path.parent.mkdir()
            original = b'# comment\nmodel = "test"\n'
            path.write_bytes(original)
            claude = home / ".claude.json"
            claude.write_text('{"other":true}')
            clients = ["codex", "desktop", "claude"]
            for _ in range(2):
                configure(home, folder, clients)
            self.assertTrue(path.read_bytes().startswith(original))
            server = tomllib.loads(path.read_text())["mcp_servers"]["baktune"]
            root = home / "Library/Application Support"
            self.assertEqual(server["command"], str(root / "BakTune/launch"))
            for item in [claude, root / "Claude/claude_desktop_config.json"]:
                self.assertEqual(
                    json.loads(item.read_text())["mcpServers"]["baktune"], server
                )
            self.assertTrue(json.loads(claude.read_text())["other"])
            self.assertEqual(
                next((root / "BakTune/Backups").glob("*/config.toml")).read_bytes(),
                original,
            )
            claude.write_text('{"mcpServers":{"baktune":{"command":"custom"}}}')
            with self.assertRaises(ValueError):
                configure(home, folder, clients)

    def test_update_and_disconnect(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            folder = home / "Song"
            folder.mkdir()
            config = home / ".codex/config.toml"
            config.parent.mkdir()
            config.write_text('model="test"\n')
            configure(home, folder, ["codex", "desktop", "claude"])
            root = home / "Library/Application Support/BakTune"
            saved = root / "Reviews/decision.json"
            saved.parent.mkdir()
            saved.write_text("keep")
            custom = home / ".agents/skills/baktune/SKILL.md"
            custom.write_text("changed")
            with config.open("a") as f:
                f.write('[other]\nkey="keep"\n')
            configure(home, folder, [])
            self.assertEqual(custom.read_text(), "changed")
            configure(home, folder, [], remove=True)
            self.assertEqual(custom.read_text(), "changed")
            self.assertEqual(saved.read_text(), "keep")
            self.assertFalse((home / ".claude/skills/baktune").exists())
            self.assertEqual(
                tomllib.loads(config.read_text()),
                {"model": "test", "other": {"key": "keep"}},
            )
            self.assertEqual(
                json.loads((home / ".claude.json").read_text())["mcpServers"], {}
            )
            self.assertFalse((root / "folder.txt").exists())
            configure(home, folder, [], remove=True)

    def test_demo_needs_no_recordings(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            root = home / "Library/Application Support/BakTune"
            configure(home, None, ["codex"])
            self.assertEqual((root / "folder.txt").read_bytes(), b"")
            self.assertFalse((home / ".agents/skills/baktune").exists())
            song = home / "test"
            song.mkdir()
            configure(home, song, ["codex"])
            self.assertEqual((root / "folder.txt").read_text(), str(song))
            configure(home, None, ["codex"])
            self.assertEqual((root / "folder.txt").read_bytes(), b"")

    def test_retry_preserves_another_clients_concurrent_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            first = home / "first"
            second = home / "second"
            third = home / "third"
            first.write_bytes(b"existing")
            third.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Configuration changed"):
                apply_settings(
                    {
                        first: (b"existing", b"update"),
                        second: (None, b"brand new"),
                        third: (b"initial", b"update"),
                    }
                )
            self.assertEqual(first.read_bytes(), b"existing")
            self.assertFalse(second.exists())
            self.assertEqual(third.read_bytes(), b"changed")

    def test_interrupted_skill_install_can_retry(self):
        from unittest.mock import patch

        from install_skill import install

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch("install_skill.shutil.copy2", side_effect=OSError),
                self.assertRaises(OSError),
            ):
                install("baktune", root)
            self.assertFalse((root / "baktune").exists())
            skill = install("baktune", root)
            self.assertTrue((skill / "tools/check_player.js").is_file())
            self.assertTrue((skill / "docs/developer.md").is_file())
            with self.assertRaises(FileExistsError):
                install("baktune", root)
            self.assertTrue((skill / "SKILL.md").is_file())
