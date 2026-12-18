"""Read-only measurements operate on channels, independently of instrument names."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import gap_fades
import gap_guard
import gap_stress
import optimize_fades
from audition import create
from check_group import check
from core.tracks import checked_groups
from delivery import write_mic
from dry_report import report
from fill_audit import _audit_verified
from refine_edges import tune
from seam_audit import audit as audit_seams
from seam_audit import clipping_runs
from studio import audio_io
from test_phase_windows import fixture


class ChannelEvidence(unittest.TestCase):
    def test_pcm_copy_checks_every_byte_and_reports_mismatching_frames(self):
        size = 2 * 65536 + 3
        source = (
            np.random.default_rng(941).integers(
                -(2**23), 2**23, size=(size, 2), dtype=np.int32
            )
            << 8
        )
        group = self.group([source], [])
        src, dst = [
            group.parent / name for name in json.loads(group.read_text())["pairs"][0]
        ]
        self.assertEqual(dst.read_bytes(), src.read_bytes())
        with patch.object(audio_io.WaveReader, "read", side_effect=AssertionError):
            self.assertTrue(check(group)["map_match"])
        bad = source.copy()
        bad[65535, 0] ^= 256
        bad[65536, 1] ^= 256
        bad[-1] ^= 512
        audio_io.write(dst, bad, 48000, subtype="PCM_24")
        result = check(group)
        self.assertFalse(result["map_match"])
        self.assertEqual(
            result["tracks"][0],
            {
                "file": dst.name,
                "bad_frames": 3,
                "first_bad_frame": 65535,
                "max_error_lsb": 2.0,
            },
        )

    def group(
        self,
        recordings,
        edits,
        rate=48000,
        groups=None,
        *,
        floating=(),
        instrument=None,
    ):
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
        if instrument is not None:
            spec["instrument"] = instrument
        for i, signal in enumerate(recordings):
            src, dst = f"录音 {i}.wav", f"수정-{i}.wav"
            subtype = "FLOAT" if i in floating else "PCM_24"
            audio_io.write(root / src, signal, rate, subtype=subtype)
            write_mic(root / src, root / dst, spec, floating=i in floating)
            spec["pairs"].append([src, dst])
        path = root / "group.json"
        path.write_text(json.dumps(spec))
        return path

    def test_mixed_format_groups_keep_all_channels_and_measure_each_instrument(self):
        x, edits = fixture(48000)
        rules = {"bpm": 120, "lanes": {"side": {"index": 1, "band": [45, 300]}}}
        for instrument, role, hz in (
            ("drums", "drum", [45, 15000]),
            ("guitar", "guitar", [50, 3000]),
            ("bass", "bass", [30, 180]),
        ):
            with self.subTest(instrument=instrument):
                path = self.group(
                    [x, x[:, 0]],
                    edits,
                    groups={role: [0, 1, 2]},
                    floating=(0,),
                    instrument=instrument,
                )
                data = report(path, rules, phase_windows=True, decay_context=True)
                self.assertEqual(data["instrument"], instrument)
                self.assertEqual(data["channels"], 3)
                self.assertTrue(data["pcm"]["map_match"])
                self.assertIn("side", data["performance"]["tracks"])
                self.assertEqual(data["edges"], audit_seams(path))
                self.assertEqual(data["decay_context"]["bands_hz"], {role: hz})
                self.assertEqual(data["decay_context"]["measured"], 12)
                self.assertTrue(data["phase_windows"]["warnings"])
                self.assertEqual(data["status"], "review")
                if instrument != "drums":
                    self.assertIn(hz, data["phase_windows"]["bands_hz"])
                    self.assertIsNotNone(data["tail_summary"][role + "_min_db"])
                    self.assertIn(role, data["edges"]["seams"][0]["relative_pair_db"])
                json.dumps(data, allow_nan=False)

    def test_focused_bands_find_cancellation_missed_by_a_body_only_probe(self):
        t = np.arange(48000) / 48000
        for role, hz, band in (("guitar", 1000, [50, 3000]), ("bass", 40, [30, 180])):
            with self.subTest(role=role):
                # A half-cycle shift cancels the shared fundamental at the middle
                # of the fade, leaving the opposite-polarity second harmonics.
                common = 0.3 * np.sin(2 * np.pi * hz * t)
                side = 0.2 * np.sin(4 * np.pi * hz * t)
                edits = [
                    [12000, 24000 // hz, 5760, "linear_sum"],
                    [30000, 0, 5760, "linear_sum"],
                ]
                path = self.group(
                    [common + side, common - side],
                    edits,
                    groups={role: [0, 1]},
                    floating=(1,),
                    instrument=role,
                )
                result = report(path, {}, phase_windows=True, decay_context=True)
                warnings = result["phase_windows"]["warnings"]
                self.assertTrue(any(w["band_hz"] == band for w in warnings))
                self.assertLess(result["decay_context"]["worst"][role]["change_db"], -3)
                self.assertEqual(result["status"], "review")
                custom = report(path, {"phase_bands": [[130, 350]]}, phase_windows=True)
                self.assertEqual(custom["phase_windows"]["bands_hz"], [[130, 350]])
                self.assertEqual(custom["phase_windows"]["warnings"], [])

    def test_mono_float_uses_confirmed_role_and_respects_explicit_probes(self):
        x, edits = fixture(22050)
        path = self.group(
            [x[:, 0]], edits, 22050, {"bass": [0]}, floating=(0,), instrument="bass"
        )
        data = report(path, {}, phase_windows=True, decay_context=True)
        self.assertEqual(data["phase_windows"]["skipped"], "single_channel")
        self.assertEqual(data["phase_windows"]["measured"], 0)
        self.assertEqual(data["decay_context"]["bands_hz"], {"bass": [30, 180]})
        rules = {"decay_bands": {"body": {"channels": [0], "band": [50, 400]}}}
        custom = report(path, rules, decay_context=True)
        self.assertEqual(custom["decay_context"]["bands_hz"], {"body": [50, 400]})

    def test_rail_thresholds_are_per_channel_and_pcm_mismatch_blocks_audit(self):
        near = np.nextafter(np.float32(1), np.float32(0))
        x = np.zeros((48000, 2))
        x[12000:12010, 0] = near
        x[12002:12004, 1] = [1, -1.2]
        y = np.zeros(48000)
        y[12004] = 1 - 2**-23
        edits = [[12000, 0, 240, "linear_sum"]]
        path = self.group([x, y], edits, floating=(0,))
        data = report(path, {})
        self.assertEqual(data["edges"]["seams"][0]["fade_fullscale"], 3)
        self.assertEqual(
            [row["after"] for row in data["edges"]["clipping"]],
            [[], [[12002, 2]], [[12004, 1]]],
        )
        self.assertEqual(data["seam_warnings"], [12000])
        x[0, 0] = -0.0
        dst = path.parent / json.loads(path.read_text())["pairs"][0][1]
        audio_io.write(dst, x, 48000, subtype="FLOAT")
        bad = report(path, {}, phase_windows=True, decay_context=True)
        self.assertEqual(bad["status"], "pcm_mismatch")
        self.assertNotIn("edges", bad)
        with self.assertRaisesRegex(ValueError, "dry group"):
            audit_seams(path)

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

    def test_preview_tools_keep_sparse_file_layout_and_shared_delays(self):
        for rate, widths, groups in [
            (22050, [1], {}),
            (48000, [2, 1], {"room": [0, 1], "kick": [2]}),
            (44100, [1, 2, 1], {"tom": [0], "oh": [1, 2], "close": [3]}),
        ]:
            with self.subTest(rate=rate, widths=widths):
                t = np.arange(rate) / rate
                signals = [
                    np.column_stack(
                        [0.08 * np.sin(2 * np.pi * 90 * t + k) for k in range(width)]
                    )
                    for width in widths
                ]
                shift = round(rate * 0.005)
                edits = [
                    [round(rate * pos), delay, round(rate * 0.012), "linear_sum"]
                    for pos, delay in [(0.28, shift), (0.71, 0)]
                ]
                path = self.group(signals, edits, rate, groups)
                root = path.parent
                rules = {
                    "bpm": 120,
                    "lanes": {"track": {"index": sum(widths) - 1, "band": [50, 2500]}},
                }

                def verified(folder, root=root, shift=shift, widths=widths):
                    dest = root / folder / "group.json"
                    self.assertTrue(check(dest)["map_match"])
                    data = json.loads(dest.read_text())
                    self.assertEqual([e[1] for e in data["edits"]], [shift, 0])
                    self.assertEqual(
                        [
                            audio_io.info(dest.parent / f).channels
                            for _, f in data["pairs"]
                        ],
                        widths,
                    )
                    return dest

                with (
                    contextlib.redirect_stdout(io.StringIO()),
                    np.errstate(invalid="raise"),
                ):
                    op = {"index": 0, "window_ms": [270, 302], "lengths_ms": [12]}
                    create(path, {"operations": [op]}, rules, root / "take")
                    verified("take")
                    optimize_fades.run(path, root / "fades")
                    verified("fades")
                    tune(
                        path,
                        root / "refine",
                        {"tracks": {"probe": {"extra": [[286]], "missing": []}}},
                    )
                    verified("refine")
                    gap_fades.run(path, rules, root / "gap")
                    proposal = verified("gap")
                    gap_guard.run(path, proposal, rules, root / "guard")
                    guarded = verified("guard")
                    result = gap_stress.run(path, guarded, None)
                    self.assertEqual("oh_60" in result[0], "oh" in groups)
                    json.dumps(result, allow_nan=False)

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
