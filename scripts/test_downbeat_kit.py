"""Observed kit accents stay local and advisory even with a pickup."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from core.downbeat import advise
from studio import audio_io
from tempo_estimate import estimate
from track_index import TrackIndex


def pattern(period=4, start=0.39):
    kick = [(start + i * 0.5, 1.0) for i in range(28) if i % period == 0]
    snare = [
        (start + i * 0.5, 0.7)
        for i in range(28)
        if i % period in ((1, 3) if period == 4 else (1, 2))
    ]
    return kick, snare


class RoleAccentTests(unittest.TestCase):
    def test_observed_kick_not_start_even_after_a_pickup(self):
        for period in (3, 4):
            for origin in (0.43, 51.23, 300.67):
                kick, snare = pattern(period, origin)
                kick.insert(0, (origin - 0.25, 0.7))
                cue = advise([kick], (120,), kits=[(kick, snare)])
                self.assertEqual(cue["period_beats"], period)
                self.assertEqual(cue["status"], "review")
                self.assertIn(cue["accent_seconds"], [round(t, 6) for t, _ in kick[1:]])
                self.assertNotIn("downbeatFrame", cue)

    def test_recording_time_phase_consistency(self):
        first = pattern()
        self.assertIsNotNone(advise([], (120,), kits=[first, pattern(start=40.39)]))
        for second in [pattern(start=40.89), pattern(start=41.39), pattern(3, 40.39)]:
            self.assertIsNone(advise([], (120,), kits=[first, second]))

    def test_sparse_swapped_doubled_and_half_time(self):
        k, s = pattern()
        for bpm in ((), (60, 120), (60,), (240,)):
            self.assertIsNone(advise([k], bpm, kits=[(k, s)]))
        for pair in [
            (k[:3], s),
            (s, k),
            (k, s[::2]),
            (k, [(t + 0.25, w) for t, w in s]),
            (k + [(t + 1, w) for t, w in k], s),
        ]:
            self.assertIsNone(advise([], (120,), kits=[pair]))

    def test_fill_and_duplicates_are_not_additional_repetitions(self):
        k, s = pattern()
        s.extend((5.39 + i * 0.125, 0.25) for i in range(8))
        cue = advise([], (120,), kits=[(k + k, s)])
        self.assertEqual(cue["repetitions"], len(k))

    def test_actual_stem_estimate(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        rate = 24000
        k, s = pattern()
        for role, hits, hz in [("Kick", k, 105), ("Snare", s, 990)]:
            x = np.zeros(16 * rate)
            t = np.arange(rate // 10) / rate
            for at, w in hits:
                i = round(at * rate)
                x[i : i + len(t)] = w * np.sin(2 * np.pi * hz * t) * np.exp(-40 * t)
            audio_io.write(root / (role + ".wav"), x, rate, subtype="FLOAT")
        with patch("tempo_estimate.runtime.beats", return_value=None):
            result = estimate(TrackIndex(root))
        self.assertEqual(result.bpm, 120)
        self.assertEqual(result.downbeat["period_beats"], 4)
        self.assertLess(
            min(abs(result.downbeat["accent_seconds"] - at) for at, _ in k), 0.01
        )
