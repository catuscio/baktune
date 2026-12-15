"""Language preferences for the desktop handoff and standalone MCP player."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from measurement_view import render
from project_link import exchange, player_language
from ui_language import preferences


class LanguageTests(unittest.TestCase):
    def test_fallback_and_override(self):
        with patch.dict(os.environ, {"LANG": "ko_KR.UTF-8"}, clear=True):
            self.assertEqual(preferences({}), {"locale": "ko", "language": "ko"})
            self.assertEqual(
                preferences({}, "en-CA"), {"locale": "en", "language": "en-CA"}
            )
            self.assertEqual(
                preferences({"language": "zh-Hant-TW"}),
                {"locale": "en", "language": "zh-Hant-TW"},
            )
            self.assertEqual(
                preferences({"locale": "en", "language": "ko-KR"}),
                {"locale": "en", "language": "ko-KR"},
            )
            os.environ["LC_ALL"] = "C"
            self.assertEqual(preferences({})["locale"], "en")

    def test_unshare_and_folder_scope(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch.dict(os.environ, {"LANG": "en_US.UTF-8"}, clear=True),
        ):
            home = Path(d).resolve()
            folder = home / "session"
            (home / "folder.txt").write_text(str(folder))
            exchange(
                {"action": "share", "summary": {"token": "one", "locale": "ko"}}, home
            )
            self.assertEqual(player_language(home, folder)["locale"], "ko")
            self.assertEqual(player_language(home, home / "other")["locale"], "en")
            self.assertEqual(
                player_language(home, folder, "fr-CA")["language"], "fr-CA"
            )
            exchange({"action": "unshare"}, home)
            self.assertEqual(player_language(home, folder)["locale"], "en")

    def test_language_attributes_and_user_labels(self):
        rows = [{"ms": -12}]
        view = render("<p>تقديم Snare 1 <move 1></p>", rows, language="ar-SA")
        self.assertIn('lang="ar-SA" dir="auto"', view)
        self.assertIn("تقديم Snare 1", view)
        self.assertIn('dir="ltr">#1 · -12 ms', view)
        attack = 'en" onload="alert(1)'
        self.assertNotIn("onload", render("<move 1>", rows, language=attack))
        with self.assertRaises(ValueError):
            preferences({}, attack)
