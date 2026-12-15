"""Compact timing evidence never prescribes edits or infers a technique."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

from note_window import note_window, pitch_change
from strings_review import review
from studio import audio_io


class NoteWindow(unittest.TestCase):
    def test_pitch_confidence(self):
        times = [i / 100 for i in range(16)]
        self.assertEqual(pitch_change(times, [110] * 16, 0, 1, 0.04), 0)
        self.assertIsNone(pitch_change(times, [110] * 8 + [220] * 8, 0, 1, 0.04))
        self.assertIsNone(pitch_change(times[:6] + times[11:], [110] * 11, 0, 1, 0))
        self.assertIsNone(pitch_change(times, [110] * 16, 0, 0.09, 0.045))

    def test_attack_motion_and_ghosts(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        rate = 16000
        for instrument, hz in [("bass", 80), ("guitar", 200)]:
            with self.subTest(instrument=instrument):
                wave = np.zeros(rate * 2)
                tone = np.sin(
                    2 * np.pi * np.cumsum(np.linspace(hz, 1.2 * hz, 8000)) / rate
                )
                for position, gain in [(0, 0.2), (10000, 0.02), (20000, 0.2)]:
                    wave[position : position + len(tone)] = tone * gain
                path = root / f"{instrument}.wav"
                audio_io.write(
                    path, np.column_stack((wave, -wave)), rate, subtype="PCM_24"
                )
                spec = {
                    "song": "test",
                    "bpm": 120,
                    "storage": "tmp",
                    "sections": [
                        {
                            "title": "test",
                            "first": 1,
                            "last": 1,
                            "target": path,
                            "marker_samples": [0, 10000, 20000],
                            "reference_samples": [0, 9900, 19900],
                            "expected_notes": 4,
                        }
                    ],
                }
                out = root / instrument
                review(spec, out, instrument, True)
                report = json.loads((out / "analysis.json").read_text())[0]
                page = note_window(report, 1, 1)
                self.assertEqual(
                    (page["next"], page["expected"], page["total"]), (2, 4, 3)
                )
                self.assertEqual(page["rows"][0][:6], [10000, 0, 6.2, 500, 125, -20])
                self.assertGreater(page["rows"][0][-1], 1)
                self.assertIsNone(note_window(report, 2)["next"])
                for args in [(-1, 1), (0, 0), (0, 129)]:
                    with self.assertRaises(ValueError):
                        note_window(report, *args)
                self.assertEqual(
                    json.loads(
                        subprocess.check_output(
                            [
                                sys.executable,
                                str(Path(__file__).with_name("note_window.py")),
                                str(out),
                                "--offset",
                                "1",
                                "--limit",
                                "1",
                            ]
                        )
                    ),
                    page,
                )
                del report["attack_db"]
                self.assertIsNone(note_window(report)["rows"][0][-2])
