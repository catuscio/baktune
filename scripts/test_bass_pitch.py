"""Optional read-only bass evidence cannot insert an editable event."""

import unittest
from unittest.mock import patch

import numpy as np

from models import basic_pitch, bass_pitch


class BassPitch(unittest.TestCase):
    def test_no_inference_for_silence_and_bad_inputs(self):
        for rate in (8000, 44100, 384000):
            self.assertEqual(bass_pitch.analyze(None, np.zeros(rate), rate), [])
        for bad in ([np.nan], np.ones((100, 2)), np.array([1], int)):
            with self.assertRaises(ValueError):
                bass_pitch.analyze(None, np.asarray(bad), 44100)

    def test_attack_needs_sustained_change_at_the_same_pitch(self):
        r = 24000
        times = np.arange(142) * basic_pitch.HOP
        i = 43
        p = round(times[i] * r / basic_pitch.RATE)
        t = np.arange(r - p) / r
        x = np.zeros(r)
        x[p:] = (
            np.sin(2 * np.pi * 72 * t) + 0.1 * np.sin(2 * np.pi * 811 * t)
        ) * np.exp(-t * 4)
        onset = np.zeros((len(times), 88), dtype="f")
        note = np.zeros_like(onset)
        onset[i, 17] = 0.9
        note[i : i + 9, 18] = 0.8
        with patch.object(basic_pitch, "matrices", return_value=(times, onset, note)):
            self.assertEqual(bass_pitch.analyze(None, x, r), [])
            note[i : i + 9, 17] = 0.8
            points = bass_pitch.analyze(None, x, r)
            self.assertEqual(len(points), 1)
            self.assertLessEqual(abs(points[0] - p), 0.015 * r)
            # Perfectly periodic playing cannot establish a new pluck.
            y = np.sin(2 * np.pi * 80 * np.arange(r) / r)
            self.assertEqual(bass_pitch.analyze(None, y, r), [])
            note[:i, 17] = 0.8
            self.assertEqual(bass_pitch.analyze(None, x, r), [])
            note[:] = 0
            # A peak in the final model window's padding has no audio.
            onset[110, 17] = 0.99
            note[110:125, 17] = 0.99
            self.assertEqual(bass_pitch.analyze(None, x, r), [])

    def test_review_keeps_absolute_coordinates_and_dsp_rows_separate(self):
        markers = [48000, 48100, 96000]
        candidates = [48050, 96000 + 4320, 120000, 120001, 160000]
        result = bass_pitch.evidence(markers, candidates, 48000)
        self.assertEqual(
            result,
            {
                "pack": "bass",
                "status": "evidence",
                "dsp": 3,
                "model": 5,
                "corroborated": 1,
                "review_only": True,
                "review_count": 2,
                "review_samples": [120000, 160000],
            },
        )
        self.assertEqual(markers, [48000, 48100, 96000])
        many = bass_pitch.evidence([], list(range(0, 4800 * 300, 4800)), 48000)
        self.assertEqual(many["review_count"], 300)
        self.assertEqual(len(many["review_samples"]), 128)
        with self.assertRaises(ValueError):
            bass_pitch.evidence(markers, [100, 90], 48000)
