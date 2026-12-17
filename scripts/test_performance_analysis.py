"""Whole-song guitar and bass timing from synthetic performances."""

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import performance_analysis as screen
from core.events import envelope_landmarks
from studio import audio_io
from timing_map import SongGrid


class PerformanceAnalysis(unittest.TestCase):
    rate = 24000

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.index = 0

    def wav(self, name, signal):
        path = self.root / f"{name}.wav"
        audio_io.write(path, signal, self.rate, subtype="PCM_24")
        return path.name

    def run_screen(self, instrument, tracks, **extra):
        self.index += 1
        cfg = self.root / "config.json"
        out = self.root / str(self.index)
        spec = dict(instrument=instrument, tracks=tracks, bpm=120, **extra)
        cfg.write_text(json.dumps(spec))
        screen.analyze(cfg, out)
        with (out / "hits.csv").open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        summary = json.loads((out / "summary.json").read_bytes())
        self.assertEqual(summary["candidates"], len(rows))
        return summary, rows

    def plucks(self, hz):
        x = np.zeros(3 * self.rate)
        t = np.arange(self.rate // 5) / self.rate
        note = (
            np.sin(2 * np.pi * hz * t) * np.exp(-15 * t) * np.minimum(1, (0.2 - t) * 40)
        )
        for start, gain in [(12000, 0.4), (24000, 0.2), (36000, 0.4)]:
            x[start : start + len(t)] = note * gain
        return x

    def test_reference_sign_dynamics_release_and_companion_channels(self):
        for instrument, hz in [("bass", 80), ("guitar", 220)]:
            x = self.plucks(hz)
            main = self.wav("one", np.column_stack((x, -x)))
            other = self.wav("two", -x + np.roll(x, 30000))
            ref = self.wav("three", np.roll(x, -288))
            result, rows = self.run_screen(
                instrument, {instrument: [main, other], "reference": [ref]}
            )
            self.assertEqual([row["source"] for row in rows], [instrument + "1"] * 3)
            self.assertEqual([float(row["vs_reference_ms"]) for row in rows], [12] * 3)
            self.assertEqual(float(rows[1]["attack_db_rel"]), -6)
            self.assertGreater(float(rows[0]["hold_ms"]), 100)
            self.assertGreater(float(rows[0]["gap_ms"]), 200)
            self.assertEqual(rows[-1]["gap_ms"], "")
            pairs = result["polarity"]
            self.assertEqual(len(pairs), 3)
            self.assertTrue(all("reference1" not in p[:2] for p in pairs))
            self.assertTrue(any(p[3] == 3 and p[4] > 40 for p in pairs))
            # Comparing an identical copy must not introduce a detector delay.
            self.wav("three", x)
            result, rows = self.run_screen(
                instrument, {instrument: [main], "reference": [ref]}
            )
            self.assertEqual([float(row["vs_reference_ms"]) for row in rows], [0] * 3)
            self.assertEqual(len(result["polarity"]), 1)

    def test_silent_main_does_not_promote_a_link_or_a_reference(self):
        quiet = self.wav("silent", np.zeros(3 * self.rate))
        active = self.wav("companion", self.plucks(80))
        result, rows = self.run_screen("bass", {"bass": [quiet, active]})
        self.assertFalse(rows)
        self.assertTrue(result["warnings"])
        self.assertEqual(result["polarity"][0][3:], [0, None, 0])
        result, rows = self.run_screen("bass", {"bass": [active], "reference": [quiet]})
        self.assertFalse(result["polarity"])
        self.assertTrue(all(row["vs_reference_ms"] == "" for row in rows))
        self.assertEqual(len(rows), 3)

    def test_reference_length_may_differ_but_does_not_extend_the_song(self):
        x = self.plucks(80)
        main = self.wav("main", x)
        ref = self.wav("ref", x[: self.rate])
        groups = {"bass": [main], "reference": [ref]}
        _, rows = self.run_screen("bass", groups)
        self.assertEqual([r["vs_reference_ms"] for r in rows], ["0.0", "", ""])
        self.wav("ref", np.r_[x, x])
        result, rows = self.run_screen("bass", groups)
        self.assertEqual([r["vs_reference_ms"] for r in rows], ["0.0"] * 3)
        self.assertEqual(result["frames"], len(x))

    def test_capture_group_and_source_identity(self):
        main = self.wav("lead", self.plucks(220))
        alias = self.root / "double.wav"
        alias.hardlink_to(self.root / main)
        other = self.wav("other", np.zeros(self.rate))
        for groups in [
            {"guitar": [main], "reference": [alias.name]},
            {"guitar": [main], "reference": [main, other]},
            {"guitar": [main, other]},
            {"guitar": [main], "bass": [other]},
            {"bass": [main]},
        ]:
            with self.assertRaises(ValueError):
                self.run_screen("guitar", groups)
        with self.assertRaises(ValueError):
            self.run_screen("guitar", {"guitar": [main]}, style="slap")
        with (
            patch.object(screen, "revision", side_effect=[(1, 2, 3), (1, 2, 4)]),
            self.assertRaisesRegex(ValueError, "Source changed"),
        ):
            self.run_screen("guitar", {"guitar": [main]})
        self.assertFalse((self.root / str(self.index) / "summary.json").exists())

    def test_meter_change_and_first_downbeat(self):
        frames = 8 * self.rate
        grid = SongGrid(["1:120:4/4", "2:120:7/8", "3:80:3/4"], self.rate, 6000, frames)
        radius = int(grid.measure(1)[1] / 8)
        positions = [
            grid.offset - radius - 1,
            grid.offset - radius,
            grid.sample(2, 6.5) + 96,
            grid.sample(3, 2),
        ]
        main = self.wav("lead", np.zeros(frames))
        with patch.object(screen, "markers", return_value=positions):
            _, rows = self.run_screen(
                "guitar",
                {"guitar": [main]},
                tempoChanges=grid.changes,
                downbeatFrame=grid.offset,
            )
        self.assertEqual(
            [(r["bar"], r["beat"], r["sub"], float(r["vs_grid_ms"])) for r in rows],
            [("1", "1", "1", -62.5), ("2", "6", "&", 4.0), ("3", "2", "1", 0)],
        )
        self.assertEqual([int(row["sample"]) for row in rows], positions[1:])

    def test_competing_reference_never_used_twice_across_a_change(self):
        notes = envelope_landmarks(
            np.zeros(400),
            48000,
            self.rate,
            [5000, 5100, 5300],
            [5007, 5300],
            [10, 100, 10],
        )
        self.assertEqual([n["ref"] for n in notes], [None, None, 5300])

    def test_overlapping_reads_keep_one_marker_per_boundary(self):
        self.rate = 44100
        boundary = round(self.rate * 0.005) * 2400
        x = np.zeros(2 * boundary + 2047)
        x[boundary] = x[boundary * 2] = 0.5
        path = self.wav("00", x)
        with patch.object(screen, "markers", wraps=screen.markers) as detect:
            _, rows = self.run_screen("bass", {"bass": [path]})
        self.assertEqual(detect.call_count, 3)
        expected = screen.markers(x[:, None], self.rate, 120, "bass")
        self.assertEqual(len(expected), 2)
        self.assertEqual([int(r["sample"]) for r in rows], expected)
        self.assertLess(max(len(c.args[0]) for c in detect.call_args_list), len(x))
