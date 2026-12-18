"""Source-clock policies and transient tests across changing decay times."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from analyze import attack_cache, onset_events, revision
from core import onsets
from core.join_review import attacks
from studio import audio_io


class DrumOnsets(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "snare.wav"
        self.sr = 48000

    def strokes(self, times, decay=42):
        wave = np.zeros(round((times[-1][0] + 0.45) * self.sr))
        rng = np.random.default_rng(2026)
        t = np.arange(round(0.4 * self.sr)) / self.sr
        for at, gain in times:
            i = round(self.sr * at)
            wave[i : i + len(t)] += (
                gain * rng.normal(0, 0.1, len(t)) * np.exp(-decay * t)
            )
        pair = np.column_stack((wave, -wave))
        audio_io.write(self.path, pair, self.sr, subtype="PCM_24")
        return pair

    def test_protect_grace_notes_and_roll_without_automatic_anchors(self):
        x = self.strokes(
            [
                (0.2, 1.0),
                (0.225, 1.0),
                (0.47, 0.09),
                (0.75, 1.0),
                (0.81, 1.0),
                (0.87, 1.0),
                (1.25, 1.0),
            ]
        )
        hits = onset_events(self.path, "snare")
        self.assertEqual(
            [e.articulation for e in hits],
            ["flam", "flam", "ghost", "roll", "roll", "roll", None],
        )
        self.assertEqual(onsets.select(hits, "protect"), hits)
        for policy in ("edit", "tempo"):
            self.assertEqual(onsets.select(hits, policy), hits[-1:])
        markers = attacks(x, self.sr, 120)
        for e in hits:
            self.assertLessEqual(min(abs(markers - e.sample)), 0.01 * self.sr)

    def test_decay_and_inverse_polarity(self):
        times = [(0.2 + i * 0.0625, 1) for i in range(28)]
        for decay in (42, 20, 14):
            with self.subTest(decay=decay):
                self.strokes(times, decay)
                hits = onset_events(self.path, "snare")
                self.assertEqual(len(hits), len(times))
                for hit, (at, _) in zip(hits, times, strict=True):
                    self.assertAlmostEqual(hit.sample / self.sr, at, delta=0.005)

    def test_long_decay_recovery_preserves_the_primary_flam_stamp(self):
        self.strokes([(0.2, 1), (0.22, 1)], decay=10)
        with patch("core.envelope.confirms", return_value=False):
            before = onsets.select(onset_events(self.path, "snare"), "normal")
        self.assertEqual(len(before), 1)
        hits = onset_events(self.path, "snare")
        pair = onsets.select(hits, "normal")
        self.assertEqual([e.articulation for e in pair], ["flam", "flam"])
        self.assertEqual(pair[0].sample, before[0].sample)
        self.assertAlmostEqual(pair[1].sample / self.sr, 0.22, delta=0.002)
        self.assertTrue(all(e.protected for e in pair))
        self.assertEqual(onsets.select(hits, "edit"), [])

    def test_ringing_tail_does_not_create_a_normal_or_editable_attack(self):
        t = np.arange(self.sr // 2) / self.sr
        ring = (
            0.45 * np.random.default_rng(2026).normal(size=len(t))
            + np.sin(2 * np.pi * 170 * t)
            + 0.28 * np.sin(2 * np.pi * 250 * t + 0.5)
        )
        ring *= 0.1 * (1 + 0.2 * np.cos(2 * np.pi * 41 * t)) * np.exp(-10 * t)
        start = self.sr // 5
        audio_io.write(self.path, np.pad(ring, (start, 0)), self.sr, subtype="PCM_24")
        hits = onset_events(self.path, "snare")
        for policy in ("normal", "edit"):
            chosen = onsets.select(hits, policy)
            self.assertEqual(len(chosen), 1)
            self.assertAlmostEqual(chosen[0].sample / self.sr, 0.2, delta=0.002)

    def test_window_does_not_separate_a_flam_across_block_boundary(self):
        self.strokes([(11.99, 1), (12.015, 1)])
        hits = onset_events(self.path, "snare")
        self.assertEqual(len(hits), 2)
        window = (12 * self.sr, round(12.2 * self.sr))
        self.assertEqual(onset_events(self.path, "snare", window=window), hits[1:])

    def test_version_invalidates_shared_measurement(self):
        self.strokes([(0.2, 1)])
        cache = attack_cache()
        key = (self.path, "snare", revision(self.path))
        with patch("analyze.onset_events", wraps=onset_events) as detect:
            cache(*key)
            cache.candidates(*key)
            self.assertEqual(detect.call_count, 1)
            with patch.object(onsets, "DETECTOR_VERSION", "next"):
                cache(*key)
                self.assertEqual(detect.call_count, 2)
