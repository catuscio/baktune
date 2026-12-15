"""Keep stereo channels visible and only reuse unchanged measurements."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from analyze import analyze, attack_cache, phase, phase_rows
from studio import audio_io


class Screening(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.rate = 44100
        self.tone = np.sin(2 * np.pi * np.arange(self.rate) * 80 / self.rate) * 0.2
        self.main = self.root / "kick.wav"
        self.other = self.root / "pair.wav"
        audio_io.write(self.main, self.tone, self.rate)
        audio_io.write(self.other, np.column_stack([self.tone, -self.tone]), self.rate)

    def test_stereo_cancellation(self):
        band = [45, 115]
        rows = phase_rows(
            self.main, self.other, [0, 0.2, 0.9], band, self.rate, "kick1", "oh1"
        )
        self.assertEqual(
            [r[:2] for r in rows],
            [["kick1", "oh1.L"], ["kick1", "oh1.R"], ["oh1.L", "oh1.R"]],
        )
        self.assertEqual([r[-1] for r in rows], [0, 2, 2])
        self.assertLess(rows[0][-2], -20)
        self.assertGreater(rows[1][-2], 20)
        self.assertEqual(
            phase(self.main, self.main, [0.2, 0.9], band, self.rate), rows[0][3:]
        )
        self.assertEqual(phase(self.main, self.main, [], band, self.rate), [0, None, 0])

    def test_per_connection_cache_and_changed_input(self):
        cache = attack_cache()
        cfg = self.root / "drums.json"

        def screen(index, bpm, measure):
            cfg.write_text(
                json.dumps(
                    {
                        "tracks": {"kick": [self.main.name], "lead": [self.other.name]},
                        "downbeat_sec": 0,
                        "bpm": bpm,
                    }
                )
            )
            out = self.root / str(index)
            analyze(cfg, out, cache=measure)
            return (out / "hits.csv").read_text()

        with (
            patch("analyze.events", return_value=[(0.5, 1.0)]) as detect,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertNotEqual(screen(1, 120, cache), screen(2, 60, cache))
            self.assertEqual(detect.call_count, 2)
            audio_io.write(self.other, self.tone, self.rate)
            screen(3, 60, cache)
            self.assertEqual(detect.call_count, 3)
            screen(4, 60, attack_cache())
            self.assertEqual(detect.call_count, 5)
