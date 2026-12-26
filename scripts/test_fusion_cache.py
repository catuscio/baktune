"""Only measurements of the same, unchanged linked kit can survive regridding."""

import csv
import io
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import numpy as np

from analyze import analyze, attack_cache
from core import fusion, onsets
from studio import audio_io


class FusionCache(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.cache = attack_cache()
        self.output = 0
        self.tracks = {"kick": ["first.wav"], "snare": ["second.wav"]}
        self.signature = self.enterContext(
            patch("models.registry.signature", return_value=[])
        )
        self.fuse = self.enterContext(patch("core.fusion.fuse", wraps=fusion.fuse))
        self.record(24000)

    def record(self, rate):
        rng = np.random.default_rng(1631)
        for name, point in (("first.wav", 0.47), ("second.wav", 1.54)):
            audio = np.zeros(4 * rate)
            start = round(point * rate)
            n = rate // 8
            audio[start : start + n] = (
                rng.normal(size=n) * 0.14 * np.exp(-30 * np.arange(n) / rate)
            )
            audio_io.write(self.root / name, audio, rate, subtype="PCM_24")

    def screen(self, bpm=120, *, window=None, tracks=None, **extra):
        settings = {
            "instrument": "drums",
            "bpm": bpm,
            "tracks": tracks or self.tracks,
            "downbeat_sec": 0,
            **extra,
        }
        cfg = self.root / "settings.json"
        cfg.write_text(json.dumps(settings))
        self.output += 1
        out = self.root / str(self.output)
        analyze(cfg, out, cache=self.cache, window=window, announce=False)
        return (out / "hits.csv").read_bytes()

    def test_regrid_replans_but_window_is_independent(self):
        from core.quantize import plan

        with patch("core.quantize.plan", wraps=plan) as planner:
            original = self.screen()
            changed = self.screen(90)
            self.assertNotEqual(original, changed)
            self.assertEqual(self.fuse.call_count, 1)
            self.assertNotEqual(original, self.screen(downbeatFrame=4800))
            self.screen(window=(0, 48000))
            self.assertEqual(original, self.screen())
            self.assertEqual(self.fuse.call_count, 2)
            self.assertEqual(planner.call_count, 5)
            self.cache = attack_cache()
            self.assertEqual(changed, self.screen(90))
            self.assertEqual(self.fuse.call_count, 3)

    def test_exact_report_is_fresh_and_bounded(self):
        from core.quantize import plan

        with patch("core.quantize.plan", wraps=plan) as planner:
            first = self.screen()
            summary = (self.root / "1/summary.json").read_bytes()
            (self.root / "1/hits.csv").write_bytes(b"edited")
            (self.root / "1/summary.json").write_bytes(b"changed")
            self.assertEqual(self.screen(), first)
            self.assertEqual((self.root / "2/summary.json").read_bytes(), summary)
            self.assertEqual(planner.call_count, 1)
            self.screen(120.0)
            self.assertIn(b'"bpm": 120.0', (self.root / "3/summary.json").read_bytes())
            self.screen(120.0, referenceRole="snare")
            self.screen(120.0, referenceRole="snare", beats=3)
            self.assertEqual(planner.call_count, 4)
            with patch("analyze._REPORT_LIMIT", 1):
                self.screen(125)
            self.assertIsNone(self.cache.report)
            self.assertEqual(planner.call_count, 5)
            self.cache = attack_cache(reuse_reports=False)
            self.assertEqual(first, self.screen())
            self.assertIsNone(self.cache.report)
            self.assertEqual(planner.call_count, 6)

    def test_replay_revalidates_inputs_and_model_selection(self):
        self.screen()
        self.signature.side_effect = [[], [("drums", "digest")]]
        with self.assertRaisesRegex(ValueError, "settings changed"):
            self.screen()
        self.signature.side_effect = None
        from analyze import revision

        before = [revision(self.root / name) for name in ("first.wav", "second.wav")]
        with (
            patch("analyze.revision", side_effect=[*before, (0,)]),
            self.assertRaisesRegex(ValueError, "Source changed"),
        ):
            self.screen()

    def test_fallback_is_not_an_exact_cache_hit(self):
        def failing(groups, paths, rate, evidence):
            evidence["drums"] = {"pack": "drums", "status": "dsp_fallback"}
            return []

        self.fuse.side_effect = failing
        # Even a failed model run must belong to a selected pack. A worker
        # reporting a different selection indicates a concurrent settings edit.
        with self.assertRaisesRegex(ValueError, "settings changed"):
            self.screen()
        self.signature.return_value = [("drums", "digest")]
        self.screen()
        self.screen()
        self.assertIsNone(self.cache.report)
        self.assertEqual(self.fuse.call_count, 3)

    def test_input_identity_and_last_kit_only(self):
        self.screen()
        self.screen(tracks={"kick": ["first.wav", "second.wav"]})
        self.screen(tracks={"kick": ["second.wav", "first.wav"]})
        self.screen()
        self.assertEqual(self.fuse.call_count, 4)
        self.record(24000)
        self.screen()
        self.record(44100)
        self.screen()
        (self.root / "first.wav").rename(self.root / "new.wav")
        self.screen(tracks={"kick": ["new.wav"], "snare": ["second.wav"]})
        self.assertEqual(self.fuse.call_count, 7)

    def test_version_and_model_identity(self):
        self.screen()
        self.signature.return_value = [("small", "digest")]
        self.screen()
        with patch.object(onsets, "DETECTOR_VERSION", "later"):
            self.screen()
            self.screen()
        self.assertEqual(self.fuse.call_count, 3)

    def test_no_publication_if_settings_change_mid_pass(self):
        self.signature.side_effect = [[], [("small", "digest")]]
        self.screen()
        self.assertIsNone(self.cache.fused)
        self.signature.side_effect = None
        self.screen()
        self.assertEqual(self.fuse.call_count, 2)

    def test_drum_worker_failure_is_retried_and_success_status_survives_a_regrid(self):
        self.signature.return_value = [("drums", "digest")]

        def result(groups, paths, rate, evidence):
            evidence["drums"] = {
                "pack": "drums",
                "status": "dsp_fallback" if self.output == 1 else "evidence",
            }
            return []

        self.fuse.side_effect = result
        for i, status in enumerate(("dsp_fallback", "evidence", "evidence"), 1):
            self.screen(119 + i)
            summary = json.loads((self.root / str(i) / "summary.json").read_text())
            self.assertEqual(summary["model_evidence"]["drums"]["status"], status)
            self.assertEqual(self.cache.fused is None, i == 1)
        self.assertEqual(self.fuse.call_count, 2)

    def test_removing_a_display_marker_cannot_create_a_timing_proposal(self):
        rate = 24000
        hits = []
        for i in range(1, 16):
            frame = i * (rate // 4) + (480 if i == 8 else 0)
            hits.append(
                (
                    "kick1",
                    onsets.OnsetEvent(
                        frame, "kick", 0.91, 0.93, 1, ("kick1",), None, True, True
                    ),
                )
            )
        neighbor = onsets.OnsetEvent(
            hits[7][1].sample + 96,
            "snare",
            0.5,
            0.68,
            1,
            ("snare1",),
            "ghost",
            True,
            False,
        )

        def decisions(other):
            linked = hits.copy()
            if other:
                linked.insert(8, ("snare1", other))
            self.fuse.return_value = linked
            self.cache = attack_cache()
            stream = io.StringIO(self.screen(240).decode("utf-8-sig"))
            rows = list(csv.DictReader(stream))
            summary = json.loads(
                (self.root / str(self.output) / "summary.json").read_text()
            )
            self.assertEqual(len(rows), summary["candidates"])
            return rows

        self.assertNotEqual(int(decisions(None)[7]["suggested_samples"]), 0)
        before = decisions(neighbor)
        self.assertEqual(int(before[7]["suggested_samples"]), 0)
        vetoed = replace(
            neighbor, confidence=0.55, articulation="bleed", guard_neighbors=True
        )
        self.assertEqual(
            decisions(vetoed), [r for r in before if r["source"] == "kick1"]
        )
        window = self.screen(240, window=(0, 4 * rate))
        self.assertIn(b"bleed", window)

    def test_source_change_during_fusion_rejected(self):
        def rewrite(*args):
            self.record(24000)
            return []

        self.fuse.side_effect = rewrite
        with self.assertRaisesRegex(ValueError, "Source changed"):
            self.screen()
        self.assertIsNone(self.cache.fused)
        self.fuse.side_effect = None
        self.screen()
        self.assertEqual(self.fuse.call_count, 2)
