"""Exercise timing invariants using only generated signals."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from band import annotate, rank
from core.audio import render
from core.events import contour, detect, landmarks
from core.splice import edit, short_loss
from strings_review import review
from studio import audio_io


class Tests(unittest.TestCase):
    def test_subwindow_loss(self):
        y = self.x.copy()
        self.assertEqual(short_loss(y, y, y, self.rate), 0)
        y[1600:1920] *= 0.5
        self.assertAlmostEqual(short_loss(self.x, self.x, y, self.rate), -6.02)
        y.fill(0)
        self.assertEqual(short_loss(y, y, y, self.rate), 0)

    def setUp(self):
        self.rate = 16000
        t = np.arange(32000) / self.rate
        y = 0.22 * np.sin(2 * np.pi * 55 * t)
        self.x = np.column_stack((y, -y, np.roll(y, 9)))
        self.moves = [[1600, 6000, 200], [17000, 24000, 0]]

    def test_shared_moves_and_zero_return(self):
        for stretch in (False, True):
            y, edits, audit = edit(
                self.x, self.rate, self.moves, [10000], True, stretch
            )
            self.assertEqual(len(edits), len(audit))
            self.assertEqual(len(edits) > 2, stretch)
            np.testing.assert_array_equal(y, render(self.x, edits))
            np.testing.assert_array_equal(y[:, 0], -y[:, 1])
            np.testing.assert_array_equal(y[10200:11200], self.x[10000:11000])
            np.testing.assert_array_equal(y[:1600], self.x[:1600])
            np.testing.assert_array_equal(y[24000:], self.x[24000:])

    def test_large_linked_moves(self):
        from core.phrase import phrase

        for d in (-1200, 1200):
            self.moves[0][2] = d
            y, _, _ = edit(self.x, self.rate, self.moves, [10000], True)
            np.testing.assert_array_equal(y[10000 + d : 11000 + d], self.x[10000:11000])
            x = self.x.copy()
            x[:3000] = x[-3000:] = 0
            z, _ = phrase(x, self.rate, d * 1000 / self.rate)
            np.testing.assert_array_equal(z[10000 + d : 11000 + d], x[10000:11000])

    def test_unsafe_joins(self):
        for moves, locked in [
            (self.moves, [3000]),
            (self.moves, [1500]),
            (self.moves[:1], []),
            ([[0, 10, 100], [200, 400, 0]], []),
        ]:
            with self.assertRaises(ValueError):
                edit(self.x, self.rate, moves, locked, True)

    def test_contour_and_releases(self):
        pitch = contour(self.x, self.rate, True)
        self.assertAlmostEqual(np.median([p for _, p in pitch]), 55, delta=1)
        x = self.x.copy()
        x[6000:8000] = 0
        rows = landmarks(x, self.rate, [0, 8000], [10, 7990, 8120], 400)
        self.assertEqual(rows[0]["release"], 6000)
        self.assertEqual(rows[0]["gap_ms"], 125)
        self.assertIsNone(rows[1]["ref"])
        self.assertIsNone(rows[1]["release"])
        self.assertIsNone(landmarks(x, self.rate, [800, 1000], [900], 300)[0]["ref"])

    def test_fast_picking_and_silence(self):
        x = np.zeros_like(self.x)
        self.assertEqual(detect(x, self.rate, 120, 32, "picked"), [])
        x[2000:8000:1000] = 0.7
        self.assertEqual(len(detect(x, self.rate, 120, 32, "picked")), 6)

    def test_fft_chunks_keep_boundary_attacks(self):
        rate = 96000
        x = np.zeros((2 * rate, 2))
        for style, factor, lag in [("finger", 24, 6), ("picked", 10, 3)]:
            x.fill(0)
            hop = round(rate * 0.002)
            boundary = min(256, 512_000 // (factor * hop * 2))
            samples = [(i * boundary + lag) * hop for i in (2, 4, 6)]
            x[samples, :] = [0.7, -0.7]
            points = detect(x, rate, 120, 32, style)
            self.assertEqual(len(points), len(samples))
            for peak, point in zip(points, samples, strict=True):
                self.assertLess(abs(peak - point), int(rate * 0.025))

    def test_annotations(self):
        spec = {"storage": "old", "sections": [{"style": "slide"}]}
        snapshot = {
            "project": "old",
            "performance": {"1": {"style": "legato", "expected": 7, "accents": 4}},
        }
        result = annotate(spec, snapshot, "new")
        self.assertEqual(result["sections"][0]["expected_notes"], 7)
        self.assertEqual(result["sections"][0]["expected_accents"], 4)
        self.assertEqual(spec["sections"][0]["style"], "slide")
        with self.assertRaises(ValueError):
            annotate(spec, snapshot, "old")

    def test_private_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i in range(3):
                audio_io.write(root / f"{i}.wav", self.x[:, i], self.rate)
            section = {
                "first": 1,
                "last": 1,
                "title": "Landing",
                "target": root / "0.wav",
                "linked": [root / "2.wav"],
                "backing": {"kick": root / "1.wav"},
                "reference": "kick",
                "reference_samples": [9999],
                "marker_samples": [10000],
                "division": 24,
                "expected_accents": 1,
                "phrase": "Answer",
                "variants": [
                    {"label": "Move", "transitions": [[100, 370, 12], [1100, 1500, 0]]}
                ],
            }
            spec = {
                "song": "Study",
                "storage": "test",
                "bpm": 120,
                "sections": [section],
            }
            review(spec, root / "measure", "bass", True)
            self.assertFalse((root / "measure/index.html").exists())
            measured = json.loads((root / "measure/analysis.json").read_text())[0]
            self.assertEqual(measured["channels"], [1, 1])
            dest = root / "player"
            review(spec, dest, "bass")
            report = json.loads((dest / "analysis.json").read_text())[0]
            self.assertEqual(rank([report])[0]["sample"], 10000)
            self.assertEqual(report["channels"], [1, 1])
            self.assertEqual(report["evidence"], measured["evidence"])
            self.assertEqual(report["evidence"]["notes"][0]["ref"], 9999)
            self.assertIn("Bass only", (dest / "index.html").read_text())
            self.assertNotIn(str(root), (dest / "01/data.js").read_text())
            with self.assertRaises(FileExistsError):
                review(spec, dest, "bass")
            alias = root / "other name.wav"
            alias.hardlink_to(root / "0.wav")
            section["linked"] = [alias]
            with self.assertRaises(ValueError):
                review(spec, root / "bad", "bass")

    def test_moving_sustained_audio_twice_warns_only_on_that_option(self):
        from review_plan import decode

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "21.wav"
            audio_io.write(target, self.x[:, :2], self.rate, subtype="PCM_24")
            for instrument in ("guitar", "bass"):
                section = {
                    "first": 1,
                    "last": 1,
                    "title": "Test",
                    "target": target,
                    "marker_samples": [10000],
                    "variants": [
                        {
                            "label": str(ms),
                            "transitions": [[100, 370, ms], [1100, 1500, 0]],
                        }
                        for ms in [1, 70]
                    ],
                }
                spec = {
                    "song": "Test",
                    "storage": "trial",
                    "bpm": 120,
                    "sections": [section],
                }
                dest = root / instrument
                review(spec, dest, instrument)
                meta, _, _ = decode(dest / "01/data.js", "C")
                options = meta["alternatives"]
                self.assertNotIn("warnings", options["B"])
                self.assertTrue(options["C"]["review"])
                self.assertEqual(options["C"]["warnings"], ["reused"])
                result = json.loads((dest / "analysis.json").read_text())[0]
                self.assertEqual(result["variants"]["C"]["warnings"], ["reused"])
