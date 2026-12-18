"""Bass waveform refinement and protection against abrupt tails."""

import unittest

import numpy as np

from core.bass_overlap import _bright_tail, backtrack, select_bass


class BassOverlap(unittest.TestCase):
    rate = 48000

    def test_slow_attack_under_previous_tail(self):
        t = np.arange(self.rate) / self.rate
        x = np.sin(2 * np.pi * 110 * t) * np.exp(-8 * t)
        start = 12000
        x[start:] += (
            np.minimum(t[:-start] / 0.045, 1)
            * np.exp(-8 * t[:-start])
            * np.sin(2 * np.pi * 123 * t[:-start])
        )
        x.setflags(write=False)
        point = start + 720
        self.assertLess(abs(backtrack(x, self.rate, point) - start), 96)
        result = select_bass(np.column_stack([x, -x]), self.rate, [point], [point])
        self.assertLess(abs(result[0] - start), 96)

    def test_tonal_tail_uses_spectral_clock_but_hard_cut_does_not(self):
        t = np.arange(self.rate) / self.rate
        x = np.sin(2 * np.pi * 110 * t) + 0.1 * np.sin(2 * np.pi * 2200 * t)
        self.assertTrue(_bright_tail(x, self.rate, 12000))
        self.assertEqual(
            select_bass(x[:, None], self.rate, [12000, 24000], [12064, 24064]),
            [12000, 24000],
        )
        x[11000:] = 0
        self.assertFalse(_bright_tail(x, self.rate, 12000))

    def test_quiet_and_boundary_markers_remain_unchanged(self):
        x = np.zeros((self.rate, 1))
        points = [0, 12000, self.rate - 1]
        self.assertEqual(select_bass(x, self.rate, points, points), points)
        with self.assertRaises(ValueError):
            select_bass(x, self.rate, points, [])
