"""Exercise translation at the desktop boundary without altering source messages."""

import errno
import unittest

from desktop_errors import message
from group_edits import sections
from string_sessions import _settings
from timing_map import SongGrid


class ErrorMessages(unittest.TestCase):
    def test_tempo_map(self):
        with self.assertRaises(ValueError) as invalid:
            SongGrid(["1:120:7/3"], 48000, 0, 48000)
        self.assertIn("마디", message(invalid.exception, "ko"))
        self.assertEqual(message(invalid.exception, None), str(invalid.exception))
        with self.assertRaises(ValueError) as bad_beat:
            SongGrid(["1:120:7/8"], 48000, 0, 96000).sample(1, 8)
        self.assertEqual(
            message(bad_beat.exception, "en"),
            "Bar 1 has 7 beats. Check the beat position.",
        )

    def test_drum_and_string_errors(self):
        with self.assertRaises(ValueError) as late:
            sections([{"first": 1, "last": 2}], 120, 48000, 96000, "en")
        self.assertEqual(
            message(late.exception, "en"), "Bar 2 extends past the recording."
        )
        for instrument in ("guitar", "bass"):
            with self.assertRaises(ValueError) as bpm:
                _settings({"instrument": instrument, "bpm": 0})
            self.assertIn("입력", message(bpm.exception, "ko"))
        self.assertIn(
            "12번 구간", message(ValueError("Resolve section 12 first"), "ko")
        )
        self.assertIn(
            "cancelled", message(InterruptedError("작업을 취소했어요."), "en")
        )

    def test_paths_and_fallbacks(self):
        name = "연주 파일/{1} ~ Lead.wav"
        value = ValueError(
            f"{name}의 형식 또는 길이가 달라요. DAW에서 같은 시작·끝과 48000Hz로 다시 내보내세요."
        )
        translated = message(value, "en")
        self.assertIn(name, translated)
        self.assertIn("48000 Hz", translated)
        for exc in (
            FileExistsError(name),
            PermissionError(errno.EACCES, "denied", name),
        ):
            for locale in ("ko", "en"):
                self.assertTrue(message(exc, locale).endswith(name))
        self.assertIn("공간", message(OSError(errno.ENOSPC, "full"), "ko"))
        for locale in ("en", "ko", None):
            self.assertEqual(message(ValueError(name), locale), name)
            self.assertEqual(message(RuntimeError(), locale), "RuntimeError")
