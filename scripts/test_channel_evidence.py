"""Read-only measurements operate on channels, independently of instrument names."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from core.tracks import checked_groups
from delivery import write_mic
from dry_report import report
from fill_audit import _audit_verified
from seam_audit import clipping_runs
from studio import audio_io
from test_phase_windows import fixture


class ChannelEvidence(unittest.TestCase):
    def group(self, recordings, edits, rate=48000, groups=None):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        spec = {
            "rate": rate,
            "start": 0,
            "frames": len(recordings[0]),
            "edits": edits,
            "pairs": [],
        }
        if groups is not None:
            spec["groups"] = groups
        for i, signal in enumerate(recordings):
            src, dst = f"录音 {i}.wav", f"수정-{i}.wav"
            audio_io.write(root / src, signal, rate, subtype="PCM_24")
            write_mic(root / src, root / dst, spec)
            spec["pairs"].append([src, dst])
        path = root / "group.json"
        path.write_text(json.dumps(spec))
        return path

    def test_single_mono_with_no_roles(self):
        x, edits = fixture(48000)
        path = self.group([x[:, 0]], edits)
        data = report(path, {"bpm": 94}, phase_windows=True, decay_context=True)
        self.assertTrue(data["pcm"]["map_match"])
        self.assertEqual(data["channels"], 1)
        self.assertEqual(data["phase_windows"]["skipped"], "single_channel")
        self.assertEqual(data["decay_context"]["skipped"], "no_applicable_band")
        self.assertEqual(data["edges"]["seams"][0]["fade_db"], {})
        self.assertTrue(all(v is None for v in data["tail_summary"].values()))
        json.dumps(data, allow_nan=False)

    def test_stereo_file_and_equivalent_split_have_same_evidence(self):
        x, edits = fixture(48000)
        rules = {
            "bpm": 128,
            "phase_bands": [[130, 350], [130, 420]],
            "decay_bands": {"amp pair": {"channels": [0, 1], "band": [45, 130]}},
        }

        def measure(files):
            return report(
                self.group(files, edits), rules, phase_windows=True, decay_context=True
            )

        packed, split = measure([x]), measure([x[:, 0], x[:, 1]])
        self.assertEqual(packed["channels"], 2)
        for field in ("phase_windows", "decay_context", "edges"):
            self.assertEqual(packed[field], split[field])
        warnings = packed["phase_windows"]["warnings"]
        self.assertEqual(
            {tuple(v["band_hz"]) for v in warnings}, {(130, 350), (130, 420)}
        )
        self.assertEqual({tuple(v["pair"]) for v in warnings}, {(0, 1)})
        self.assertEqual(
            {v["mic"] for v in packed["decay_context"]["warnings"]}, {0, 1}
        )
        self.assertEqual(packed["status"], "review")

    def test_channel_map_is_file_order_then_left_right(self):
        rate = 48000
        x, edits = fixture(rate)
        burst = np.zeros_like(x)
        burst[14800:15200, 1] = np.random.default_rng(1).uniform(-0.5, 0.5, 400)
        path = self.group(
            [x[:, 0], burst, x[:, 1]],
            edits,
            groups={"kick": [0], "room": [1, 2], "snare": [3]},
        )
        rules = {
            "bpm": 90,
            "lanes": {
                side: {"index": i, "band": [900, 6000]}
                for i, side in [(1, "L"), (2, "R")]
            },
        }
        data = report(path, rules, phase_windows=True, decay_context=True)
        self.assertEqual(data["channels"], 4)
        self.assertEqual(data["performance"]["tracks"]["L"]["before"], 0)
        self.assertEqual(data["performance"]["tracks"]["R"]["before"], 1)
        self.assertTrue(
            any(w["pair"] == [0, 3] for w in data["phase_windows"]["warnings"])
        )
        self.assertEqual(data["decay_context"]["worst"]["room"]["mic"], 2)
        self.assertEqual(set(data["edges"]["seams"][0]["fade_db"]), {"body"})
        json.dumps(data, allow_nan=False)

    def test_inapplicable_high_band_does_not_hide_lows(self):
        x, edits = fixture(22050)
        path = self.group([x], edits, 22050, {"tom": [0], "oh": [1]})
        data = report(path, {"bpm": 120}, phase_windows=True, decay_context=True)
        self.assertEqual(data["phase_windows"]["skipped_bands_hz"], [[5000, 15000]])
        self.assertGreater(data["phase_windows"]["measured"], 0)
        self.assertIsNone(data["tail_summary"]["high_min_db"])
        self.assertEqual(set(data["decay_context"]["worst"]), {"tom"})

    def test_invalid_selections_fail_before_negative_or_boolean_indexing(self):
        for indices in ([-1], [True], [1, 1], [2], ["0"], [1.0]):
            with self.assertRaisesRegex(ValueError, "channel"):
                checked_groups({"track": indices}, 2)
        x, edits = fixture(48000)
        path = self.group([x], edits)
        for bad in (
            {"lanes": {"amp": {"band": [60, 350], "index": -1}}},
            {"phase_bands": [[20, 24000]]},
            {"decay_bands": {"test": {"channels": [-1], "band": [45, 180]}}},
            {"decay_bands": {"test": {"channels": [], "band": [45, 180]}}},
            {"decay_bands": {"test": {"channels": [1], "band": [500, 200]}}},
        ):
            with self.assertRaises(ValueError):
                report(
                    path, {"bpm": 100, **bad}, phase_windows=True, decay_context=True
                )

    def test_block_boundary_clipping_keeps_relative_positions(self):
        with tempfile.TemporaryDirectory() as base:
            p = Path(base) / "clip.wav"
            x = np.zeros((262170, 2))
            x[262145:262150, 1] = -1
            x[262154, 0] = -1
            audio_io.write(p, x, 48000, subtype="PCM_24")
            self.assertEqual(
                clipping_runs(p, 4, len(x) - 4), [[[262150, 1]], [[262141, 5]]]
            )

    def test_incomplete_context_requires_review_and_next_join_is_measured(self):
        x, edits = fixture(48000)
        edits[0][0] = 480
        path = self.group([x], edits)
        data = report(path, {}, phase_windows=True)
        self.assertEqual(data["status"], "review")
        self.assertIn(480, data["seam_warnings"])
        self.assertEqual(data["edges"]["incomplete"], [480])
        self.assertEqual(len(data["edges"]["seams"]), 1)

    def test_changed_source_between_measurements_aborts_report(self):
        x, edits = fixture(48000)
        path = self.group([x], edits)

        def swap(*args):
            data = _audit_verified(*args)
            path.write_text(path.read_text() + " ")
            return data

        with (
            patch("dry_report.hits", side_effect=swap),
            self.assertRaisesRegex(ValueError, "changed"),
        ):
            report(path, {"bpm": 120})
