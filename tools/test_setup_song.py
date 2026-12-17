"""Folder preflight before the Mac installer activates a recording connection."""

import os
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import numpy as np
from mac.probe import song_status

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def write_wav(path: Path, width: int):
    with wave.open(str(path), "wb") as audio:
        audio.setparams((2, width, 48_000, 0, "NONE", ""))
        audio.writeframes(bytes(128 * width * 2))


class SetupSong(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(sys, "path", [str(SCRIPTS), *sys.path]))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.folder = self.root / "한 곡의 녹음"
        self.folder.mkdir()
        stamp = self.folder.stat()
        self.expected = f"{stamp.st_dev}:{stamp.st_ino}"

    def test_empty_invalid_and_unsupported_for_editing(self):
        self.assertEqual(song_status(self.folder), "empty")
        (self.folder / "unfinished.wav").write_bytes(b"not a WAV")
        self.assertEqual(song_status(self.folder), "invalid")
        parts = self.folder / "stems"
        parts.mkdir()
        write_wav(parts / "reference.WAV", 2)
        self.assertEqual(song_status(self.folder), "analysis")
        write_wav(parts / "take.Wav", 3)
        self.assertEqual(song_status(self.folder, self.expected), "ready")
        self.assertEqual(song_status(self.folder, self.expected, "3"), "ready")
        self.assertEqual(song_status(self.folder, self.expected, "2"), "changed")

    def test_stereo_float_is_editable_at_supported_rates(self):
        from studio import audio_io

        take = self.folder / "Recording.wav"
        for rate, expected in [
            (16_000, "analysis"),
            (22_050, "ready"),
            (384_000, "ready"),
        ]:
            with self.subTest(rate=rate):
                audio_io.write(take, np.zeros((64, 2)), rate, subtype="FLOAT")
                self.assertEqual(song_status(self.folder, self.expected, "1"), expected)

    @unittest.skipUnless(os.name == "posix", "The Mac installer checks POSIX links")
    def test_hidden_packages_and_links_are_not_a_song(self):
        for directory in [".hidden", "Song.logicx", "Review.BAKTUNE", "Player.app"]:
            sub = self.folder / directory
            sub.mkdir()
            write_wav(sub / "track.wav", 3)
        write_wav(self.root / "other.wav", 3)
        (self.folder / "link.wav").symlink_to(self.root / "other.wav")
        self.assertEqual(song_status(self.folder, self.expected), "empty")

    @unittest.skipUnless(os.name == "posix", "The Mac installer checks POSIX links")
    def test_missing_replaced_or_linked_during_install(self):
        write_wav(self.folder / "audio.wav", 3)
        previous = self.folder.rename(self.root / "moved")
        self.assertEqual(song_status(self.folder, self.expected), "changed")
        self.folder.symlink_to(previous, target_is_directory=True)
        self.assertEqual(song_status(self.folder, self.expected), "changed")
        self.folder.unlink()
        self.folder.mkdir()
        write_wav(self.folder / "other.wav", 3)
        self.assertEqual(song_status(self.folder, self.expected), "changed")
