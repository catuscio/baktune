"""Only exercise generated client profiles and synthetic legacy receipts."""

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import connect
import install_skill
import lifecycle

NAMES = ("baktune", "baktune-bass", "baktune-drums", "baktune-guitar")


def old_digest(folder):
    """Digest format issued before managed skills stopped copying the runtime."""
    value = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        if (
            path.is_file()
            and "__pycache__" not in path.parts
            and path.name != ".DS_Store"
        ):
            value.update(path.relative_to(folder).as_posix().encode() + b"\0")
            value.update(hashlib.sha256(path.read_bytes()).digest())
    return value.hexdigest()


class SkillLifecycle(unittest.TestCase):
    def setUp(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.home = tmp / "임시 홈"
        self.home.mkdir()
        self.song = self.home / "Song"
        self.song.mkdir()
        self.app = self.home / "Library/Application Support/BakTune"
        self.record = self.app / "installed-skills.json"
        self.codex = self.home / ".agents/skills"
        self.claude = self.home / ".claude/skills"

    def configure(self, *clients, remove=False):
        connect.configure(self.home, self.song, list(clients), remove=remove)

    def legacy(self, *profiles):
        ledger = {}
        self.app.mkdir(parents=True)
        for profile in profiles:
            for name in NAMES:
                folder = profile / name
                folder.mkdir(parents=True)
                (folder / "SKILL.md").write_text("Old " + name)
                script = folder / "scripts/core.py"
                script.parent.mkdir()
                script.write_text("# old runtime")
                ledger[str(folder.relative_to(self.home))] = old_digest(folder)
                cache = script.parent / "__pycache__"
                cache.mkdir()
                (cache / "core.pyc").write_bytes(b"cache")
                (folder / ".DS_Store").write_bytes(b"metadata")
        self.record.write_text(json.dumps(ledger, indent=2))
        return ledger

    def test_one_local_skill_without_a_runtime_or_extra_triggers(self):
        self.configure("codex", "claude", "desktop")
        receipt = json.loads(self.record.read_bytes())
        self.assertEqual(
            set(receipt), {".agents/skills/baktune", ".claude/skills/baktune"}
        )
        for profile in (self.codex, self.claude):
            folder = profile / "baktune"
            self.assertEqual(list(profile.iterdir()), [folder])
            self.assertEqual(
                receipt[str(folder.relative_to(self.home))], lifecycle.digest(folder)
            )
            self.assertEqual(
                {
                    p.relative_to(folder).as_posix()
                    for p in folder.rglob("*")
                    if p.is_file()
                },
                {
                    "SKILL.md",
                    "agents/openai.yaml",
                    "references/session.md",
                    "references/listening.md",
                    "references/controls.md",
                    "references/controls.ko.md",
                    "assets/brand/symbol-black.svg",
                    "assets/brand/app-dark.png",
                },
            )
            for doc in folder.rglob("*.md"):
                for ref in re.findall(r"\]\(([^)#]+)", doc.read_text()):
                    if "://" in ref:
                        continue
                    path = (doc.parent / ref).resolve()
                    self.assertTrue(path.is_relative_to(folder) and path.is_file(), ref)
            for asset in re.findall(
                r'icon_\w+: "([^"]+)"', (folder / "agents/openai.yaml").read_text()
            ):
                self.assertTrue((folder / asset).is_file())
        self.configure()
        self.assertFalse((self.home / ".Trash").exists())

    def test_update_retires_only_the_matching_legacy_copies(self):
        self.legacy(self.codex)
        edited = self.codex / "baktune-bass/SKILL.md"
        edited.write_text("User edits")
        self.configure()
        self.assertEqual(
            {p.name for p in self.codex.iterdir()}, {"baktune", "baktune-bass"}
        )
        self.assertEqual(edited.read_text(), "User edits")
        self.assertFalse((self.codex / "baktune/scripts").exists())
        retired = sorted(
            (self.home / ".Trash").glob("BakTune-*/baktune*/scripts/core.py")
        )
        self.assertEqual(len(retired), 3)
        self.assertTrue(all(p.read_text() == "# old runtime" for p in retired))
        self.configure(remove=True)
        self.assertEqual(edited.read_text(), "User edits")
        self.assertFalse(self.record.exists())
        self.configure("claude")
        self.assertFalse((self.codex / "baktune").exists())

    def test_refresh_requires_a_present_unmodified_main_skill(self):
        self.legacy(self.codex, self.claude)
        (self.app / "folder.txt").write_text(str(self.song))
        (self.codex / "baktune").rename(self.home / "Removed")
        (self.claude / "baktune/SKILL.md").write_text("My instructions")
        before = [old_digest(p) for p in (self.codex, self.claude)]
        with patch("lifecycle.install", side_effect=AssertionError):
            connect.configure(self.home, None, [], refresh=True)
            connect.configure(self.home, None, ["desktop"], chat=True)
        self.assertEqual([old_digest(p) for p in (self.codex, self.claude)], before)
        self.assertFalse((self.codex / "baktune").exists())
        self.assertFalse((self.home / ".Trash").exists())
        # Explicit reconnection to the missing client can restore its own copy.
        connect.configure(self.home, None, ["codex"], chat=True)
        self.assertTrue((self.codex / "baktune/SKILL.md").is_file())
        self.assertEqual(
            (self.claude / "baktune/SKILL.md").read_text(), "My instructions"
        )

    def test_manual_installs_keep_all_four_cli_names_and_are_not_claimed(self):
        for name in NAMES:
            subprocess.run(
                [
                    sys.executable,
                    "-EsB",
                    install_skill.ROOT / "tools/install_skill.py",
                    name,
                    "--location",
                    self.codex,
                ],
                check=True,
                capture_output=True,
                cwd=self.home,
                timeout=15,
            )
            skill = self.codex / name
            self.assertIn("name: " + name, (skill / "SKILL.md").read_text())
            self.assertTrue((skill / "scripts/mcp_server.py").is_file())
            self.assertTrue((skill / "tools/check_player.js").is_file())
        before = old_digest(self.codex)
        self.configure("codex")
        self.assertFalse(self.record.exists())
        self.configure(remove=True)
        self.assertEqual(old_digest(self.codex), before)

    def test_client_activation_failure_restores_skills_settings_and_receipt(self):
        self.legacy(self.codex, self.claude)
        old = self.record.read_bytes()
        before = [old_digest(p) for p in (self.codex, self.claude)]
        write = connect.write

        def fail(path, data):
            if path.name == "folder.txt":
                raise OSError("No space")
            write(path, data)

        with patch("connect.write", side_effect=fail), self.assertRaises(OSError):
            self.configure("codex", "claude", "desktop")
        self.assertEqual(self.record.read_bytes(), old)
        self.assertEqual([old_digest(p) for p in (self.codex, self.claude)], before)
        self.assertFalse((self.home / ".codex/config.toml").exists())
        self.assertFalse((self.home / ".claude.json").exists())

    def test_second_stage_failure_reverts_first_upgrade(self):
        self.legacy(self.codex, self.claude)
        old = self.record.read_bytes()
        before = old_digest(self.codex)
        install = install_skill.install

        def fail(name, folder, **options):
            if self.claude in folder.parents:
                raise OSError("Stage failed")
            return install(name, folder, **options)

        with patch("lifecycle.install", side_effect=fail), self.assertRaises(OSError):
            self.configure()
        self.assertEqual(self.record.read_bytes(), old)
        self.assertEqual(old_digest(self.codex), before)

    def test_failed_receipt_write_keeps_previous_installation(self):
        self.legacy(self.codex)
        old = self.record.read_bytes()
        before = old_digest(self.codex)
        with patch("connect.write", side_effect=OSError), self.assertRaises(OSError):
            self.configure()
        self.assertEqual(self.record.read_bytes(), old)
        self.assertEqual(old_digest(self.codex), before)

    def test_rollback_does_not_overwrite_a_concurrent_edit(self):
        self.legacy(self.codex)
        entry = self.codex / "baktune/SKILL.md"

        def fail(_):
            entry.write_text("Edited during activation")
            raise ValueError("Configuration changed")

        with (
            patch("connect.apply_settings", side_effect=fail),
            self.assertRaises(ValueError),
        ):
            self.configure()
        self.assertEqual(entry.read_text(), "Edited during activation")
        backups = list((self.home / ".Trash").glob("BakTune-*/baktune/SKILL.md"))
        self.assertEqual([p.read_text() for p in backups], ["Old baktune"])
        self.configure(remove=True)
        self.assertEqual(entry.read_text(), "Edited during activation")

    def test_uninstall_failure_restores_managed_copies(self):
        self.configure("codex", "claude")
        old = self.record.read_bytes()
        before = [old_digest(p) for p in (self.codex, self.claude)]
        with (
            patch("connect.apply_settings", side_effect=ValueError),
            self.assertRaises(ValueError),
        ):
            self.configure(remove=True)
        self.assertEqual(self.record.read_bytes(), old)
        self.assertEqual([old_digest(p) for p in (self.codex, self.claude)], before)

    def test_linked_receipts_and_linked_or_custom_skills(self):
        self.legacy(self.codex)
        raw = self.record.read_bytes()
        target = self.home / "Private settings"
        self.record.rename(target)
        self.record.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "Linked skill receipt"):
            self.configure()
        self.assertEqual(target.read_bytes(), raw)
        self.record.unlink()
        target.rename(self.record)
        alias = self.codex / "baktune-guitar"
        original = self.home / "Separate"
        alias.rename(original)
        alias.symlink_to(original)
        custom = self.codex / "baktune-drums/scripts/__pycache__/keep.wav"
        custom.write_bytes(b"mine")
        self.configure()
        self.configure(remove=True)
        self.assertEqual(custom.read_bytes(), b"mine")
        self.assertTrue(alias.is_symlink())
        self.assertEqual((alias / "SKILL.md").read_text(), "Old baktune-guitar")
