import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from guitar import audio_io, phrase, picks, review


class GuitarTest(unittest.TestCase):
    def setUp(self):
        self.x = np.zeros((16000, 2))
        self.x[4000:5800, 0] = 0.35 * np.cos(np.arange(1800) * 0.25)
        self.x[4007:5807, 1] = -self.x[4000:5800, 0]

    def test_group_delay(self):
        for ms in (-20, 12):
            y, edits = phrase(self.x, 8000, ms)
            self.assertEqual(edits[0][1], ms * 8)
            np.testing.assert_array_equal(y, np.roll(self.x, ms * 8, axis=0))

    def test_quiet_handles(self):
        for i in [0, -1]:
            x = self.x.copy()
            x[i, 1] = 0.001
            with self.assertRaises(ValueError):
                phrase(x, 8000, -10)
        with self.assertRaises(ValueError):
            phrase(np.zeros_like(self.x), 8000, 20)

    def test_opposite_polarity(self):
        x = self.x.copy()
        x[:, 1] = -x[:, 0]
        self.assertLess(abs(picks(x, 8000)[0] - 4000), 100)

    def test_studio(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "phrase.wav"
            audio_io.write(target, self.x, 8000)
            section = {
                "target": target,
                "first": 8,
                "source_first": 8,
                "last": 8,
                "title": "Break",
                "marker_samples": [4000],
                "ms": 10,
            }
            dest = root / "studio"
            review(
                {"song": "Demo", "bpm": 120, "sections": [section], "storage": "demo"},
                dest,
            )
            report = json.loads((dest / "analysis.json").read_text())[0]
            self.assertEqual(report["marker_samples"], [4000])
            self.assertTrue(report["estimated_picks"])
            self.assertIn("Guitar only", (dest / "index.html").read_text())
            self.assertEqual(
                json.loads((dest / "analysis.json").read_text())[0]["edits"][0][1], 80
            )
