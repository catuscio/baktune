"""Only measurements of the same, unchanged linked kit can survive regridding."""

import json
import tempfile
import unittest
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
