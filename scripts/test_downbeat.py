"""Advisory bar accents must not resolve ambiguous metrical choices."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from analyze import events
from core.downbeat import advise
from studio import audio_io
from tempo_estimate import estimate
from track_index import TrackIndex


class AccentTest(unittest.TestCase):
    def test_repeated_accents_only(self):
        for pattern in ([1], [1, 0.55], [0.55, 1, 0.55, 1], [0.9, 0.85, 0.8, 0.81]):
            hits = [(0.27 + i * 0.5, pattern[i % len(pattern)]) for i in range(30)]
            self.assertIsNone(advise([hits], (120,)))

    def test_conflicting_passages_and_sparse_backbeats(self):
        a = [(0.18 + i * 0.5, 1 if i % 4 == 0 else 0.6) for i in range(32)]
        b = [(t + 18.5, v) for t, v in a]
        self.assertIsNone(advise([a, b], (120,)))
        self.assertIsNone(advise([a[1::2]], (120,)))
        self.assertIsNone(advise([a[:9]], (120,)))
        self.assertIsNone(advise([], (120,)))
        self.assertIsNone(advise([a], ()))

    def test_pulses_in_audio(self):
        rate = 24000
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        path = folder / "Drums.wav"
        t = np.arange(rate // 9) / rate
        note = np.sin(2 * np.pi * 440 * t) * np.exp(-35 * t)
        for bpm in (72, 90, 120, 144):
            for period in (3, 4):
                for start in (0.087, 0.407):
                    x = np.zeros(16 * rate)
                    times = np.arange(start, 15.85, 60 / bpm)
                    for i, at in enumerate(times):
                        if i // period == 2:
                            continue
                        offset = round(at * rate)
                        # One pickup before the first accented beat.
                        x[offset : offset + len(note)] = note * (
                            0.8 if i % period == 1 else 0.35
                        )
                    audio_io.write(path, x, rate, subtype="PCM_24")
                    with (
                        self.subTest(bpm=bpm, period=period, start=start),
                        patch("tempo_estimate.events", wraps=events) as detector,
                        patch("models.registry.active", return_value={}),
                    ):
                        result = estimate(TrackIndex(folder))
                        self.assertEqual(detector.call_count, 1)
                        if bpm in (72, 144):
                            self.assertIsNone(result.bpm)
                            self.assertIsNone(result.downbeat)
                        else:
                            self.assertEqual(result.bpm, bpm)
                            cue = result.summary()["downbeat_advice"]
                            self.assertEqual(cue["period_beats"], period)
                            self.assertAlmostEqual(
                                cue["accent_seconds"], times[1], delta=0.005
                            )
                            self.assertEqual(cue["status"], "review")
                            self.assertNotIn("downbeatFrame", result.summary())
