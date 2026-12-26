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

    def test_models_only_corroborate_and_never_rewrite_suggestions(self):
        tracks = {"guitar": [self.wav("one", self.plucks(220))]}
        with patch("models.registry.active", return_value={}):
            default, rows = self.run_screen("guitar", tracks)
        self.assertNotIn("model_evidence", default)
        with patch(
            "models.registry.active",
            return_value={"small": "digest", "guitar": "digest"},
        ):
            with patch(
                "models.runtime.infer",
                side_effect=[
                    {"bpm": 60, "beats": [0.5], "downbeats": [0.5]},
                    {"onsets": [12000], "sustained": [12000]},
                ],
            ):
                summary, observed = self.run_screen("guitar", tracks)
            self.assertEqual(observed, rows)
            self.assertEqual(
                summary["model_evidence"]["beats"]["status"], "half_double"
            )
            self.assertEqual(summary["model_supported"], [int(rows[0]["sample"])])
            self.assertEqual(summary["model_evidence"]["guitar"]["sustained"], 1)
            with patch("models.runtime.infer", side_effect=OSError):
                failure, unchanged = self.run_screen("guitar", tracks)
            self.assertEqual(unchanged, rows)
            self.assertNotIn("model_supported", failure)
            self.assertEqual(
                [e["status"] for e in failure["model_evidence"].values()],
                ["dsp_fallback"] * 2,
            )

    def test_bass_listening_cues_cannot_change_dsp_markers_or_proposals(self):
        tracks = {"bass": [self.wav("line", self.plucks(82))]}
        with (
            patch("models.registry.active", return_value={"guitar": "digest"}),
            patch("models.runtime.infer") as infer,
        ):
            default, rows = self.run_screen("bass", tracks)
            infer.assert_not_called()
            self.assertNotIn("model_evidence", default)
        self.assertTrue(rows)
        hit = int(rows[0]["sample"])
        later = round(2.5 * self.rate)
        with patch("models.registry.active", return_value={"bass": "digest"}):
            with patch("models.runtime.infer", return_value=[hit, later]) as infer:
                result, current = self.run_screen("bass", tracks)
                self.assertEqual(infer.call_args.args[0], "bass")
            self.assertEqual(current, rows)
            self.assertNotIn("model_supported", result)
            evidence = result["model_evidence"]["bass"]
            self.assertEqual(evidence["corroborated"], 1)
            self.assertTrue(evidence["review_only"])
            self.assertEqual(evidence["review_samples"], [later])
            with patch("models.runtime.infer", side_effect=ValueError):
                fallback, unchanged = self.run_screen("bass", tracks)
            self.assertEqual(rows, unchanged)
            self.assertEqual(
                fallback["model_evidence"]["bass"]["status"], "dsp_fallback"
            )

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

    def test_identical_noisy_pick_uses_the_same_detector_on_both_sides(self):
        # Bass and guitar share a style name, but the latter uses a
        # different body verification pass after an isolated noise spike.
        x = np.random.default_rng(0).normal(0, 0.01, self.rate)
        t = np.arange(self.rate // 2) / self.rate
        x[self.rate // 2 :] += 0.3 * np.sin(2 * np.pi * 220 * t) * np.exp(-7 * t)
        for instrument in ("guitar", "bass"):
            _, rows = self.run_screen(
                instrument,
                {instrument: [self.wav("one", x)], "reference": [self.wav("two", x)]},
                style="picked",
            )
            self.assertTrue(rows)
            for row in rows:
                self.assertEqual(float(row["vs_reference_ms"]), 0)
                self.assertEqual(int(row["suggested_samples"]), 0)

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

    def test_late_window_writes_final_csv_once_even_for_a_silent_reference(self):
        silence = np.zeros(4 * self.rate)
        main, ref = self.wav("main", silence), self.wav("ref", silence)
        cfg = self.root / "config.json"
        main_data = ([36500, 48000, 60000], np.ones(600), [1.0, 0.7, 0.4])
        # None of these three positions repeats. Neither an empty guide nor
        # an unsupported grid can justify changing the first note.
        for name, reference in (("grid", False), ("silent", True)):
            out = self.root / name
            tracks = {"bass": [main]}
            measurements = [main_data]
            if reference:
                tracks["reference"] = [ref]
                measurements.append(([], None, []))
            cfg.write_text(
                json.dumps({"instrument": "bass", "tracks": tracks, "bpm": 120})
            )
            with (
                patch.object(screen, "_measure", side_effect=measurements),
                patch.object(
                    Path, "open", autospec=True, side_effect=Path.open
                ) as opened,
                patch("models.registry.active", return_value={}),
            ):
                screen.analyze(cfg, out, window=(self.rate, len(silence)))
            writes = [
                call
                for call in opened.call_args_list
                if call.args[0] == out / "hits.csv"
            ]
            self.assertEqual(len(writes), 1)
            self.assertEqual(writes[0].args[1], "x")
            expected = (
                "seconds,bar,beat,sub,source,vs_grid_ms,flags,reference,vs_reference_ms,"
                "sample,hold_ms,gap_ms,attack_db_rel,confidence,uncertainty_ms,"
                "articulation,editable,evidence,matched_sample,groove_ms,suggested_samples,detection_basis,location_basis,timing_basis,edit_basis\r\n"
                "1.5208,1,4,1,bass1,20.8,,,,36500,,,0.0,0.96,2.5,,1,bass1,,0.0,0,marker,estimated,unresolved,held\r\n"
                "2.0,2,1,1,bass1,0.0,,,,48000,,,-3.1,0.96,2.5,,1,bass1,,0.0,0,marker,estimated,unresolved,held\r\n"
                "2.5,2,2,1,bass1,0.0,,,,60000,,,-8.0,0.92,2.5,,1,bass1,,0.0,0,marker,estimated,unresolved,held\r\n"
            )
            self.assertEqual(
                (out / "hits.csv").read_bytes(), expected.encode("utf-8-sig")
            )

    def test_repeated_grid_can_justify_a_move_but_silent_guide_cannot(self):
        silence = np.zeros(10 * self.rate)
        main, ref = self.wav("main", silence), self.wav("ref", silence)
        positions = [36500, 84000, 132000, 180000]
        for guide, expected in ((False, -300), (True, 0)):
            tracks = {"bass": [main]}
            readings = [(positions.copy(), np.ones(2000), [1.0] * 4)]
            if guide:
                tracks["reference"] = [ref]
                readings.append(([], None, []))
            with (
                patch.object(screen, "_measure", side_effect=readings),
                patch("models.registry.active", return_value={}),
            ):
                _, rows = self.run_screen("bass", tracks)
            self.assertEqual([int(r["sample"]) for r in rows], positions)
            self.assertEqual(
                [int(r["suggested_samples"]) for r in rows], [expected, 0, 0, 0]
            )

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

    def test_model_evidence_starts_at_first_reportable_pickup(self):
        # The last pulse precedes the first pickup. No hidden marker can
        # corroborate a note, even when the independent tempo check fails.
        spec = {"tempoChanges": ["1:120:4/4"], "downbeatFrame": 48000}
        first = 48000 - self.rate // 16
        for instrument in ("guitar", "bass"):
            tracks = {instrument: [self.wav(instrument, self.plucks(110))]}
            with patch("models.registry.active", return_value={}):
                _, baseline = self.run_screen(instrument, tracks, **spec)
            self.assertEqual(baseline, [])
            with (
                self.subTest(instrument=instrument),
                patch(
                    "models.registry.active",
                    return_value={"small": "s", instrument: "m"},
                ),
                patch(
                    "models.runtime.infer",
                    side_effect=[
                        OSError(),
                        {"onsets": [], "sustained": []}
                        if instrument == "guitar"
                        else [],
                    ],
                ) as infer,
            ):
                summary, rows = self.run_screen(instrument, tracks, **spec)
                self.assertEqual(rows, baseline)
                for call in infer.call_args_list:
                    self.assertEqual(len(call.args[1]), 3 * self.rate - first)
                evidence = summary["model_evidence"]
                self.assertEqual(evidence["beats"]["status"], "dsp_fallback")
                self.assertEqual(evidence[instrument]["dsp"], 0)
                self.assertEqual(evidence[instrument]["corroborated"], 0)
                if instrument == "bass":
                    self.assertEqual(evidence[instrument]["review_samples"], [])
                else:
                    self.assertEqual(summary["model_supported"], [])

    def test_pickup_coordinates_are_absolute_and_lead_in_is_not_inferred(self):
        first = 4500
        spec = {"tempoChanges": ["1:120:4/4"], "downbeatFrame": 6000}
        for instrument in ("guitar", "bass"):
            tracks = {instrument: [self.wav(instrument, self.plucks(110))]}
            with (
                self.subTest(instrument=instrument),
                patch.object(screen, "markers", return_value=[first - 1, first]),
                patch(
                    "models.registry.active",
                    return_value={"small": "s", instrument: "m"},
                ),
                patch(
                    "models.runtime.infer",
                    side_effect=[
                        {"bpm": 120, "beats": [0.5], "downbeats": [0.5]},
                        {"onsets": [0], "sustained": [0]}
                        if instrument == "guitar"
                        else [0, 6000],
                    ],
                ) as infer,
            ):
                summary, rows = self.run_screen(instrument, tracks, **spec)
                self.assertEqual([int(r["sample"]) for r in rows], [first])
                evidence = summary["model_evidence"]
                self.assertEqual(evidence["beats"]["beats"], [first + self.rate // 2])
                self.assertEqual(evidence[instrument]["dsp"], 1)
                self.assertEqual(evidence[instrument]["corroborated"], 1)
                if instrument == "bass":
                    self.assertEqual(
                        evidence[instrument]["review_samples"], [first + 6000]
                    )
                else:
                    self.assertEqual(summary["model_supported"], [first])
                infer.reset_mock()
                out = self.root / (instrument + "-lead")
                screen.analyze(self.root / "config.json", out, window=(0, first))
                infer.assert_not_called()
                self.assertNotIn(
                    "model_evidence", json.loads((out / "summary.json").read_bytes())
                )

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
