"""Adaptive timing under predictable and discontinuous bass tails."""

import unittest

import numpy as np

from core.bass_overlap import backtrack, select_bass


class BassPrediction(unittest.TestCase):
    def test_low_contrast_pluck_across_rates_and_polarities(self):
        for rate in (24000, 44100, 48000):
            with self.subTest(rate=rate):
                t = np.arange(rate) / rate
                start = rate // 4
                x = np.sin(2 * np.pi * 87 * t) * np.exp(-5 * t)
                u = t[:-start]
                x[start:] += (
                    0.6
                    * np.minimum(u / 0.03, 1)
                    * np.exp(-6 * u)
                    * np.sin(2 * np.pi * 123 * u)
                )
                point = start + round(0.012 * rate)
                x.setflags(write=False)
                refined = backtrack(x, rate, point)
                self.assertLess(abs(refined - start), rate * 0.002)
                self.assertEqual(backtrack(-x, rate, point), refined)
                self.assertEqual(
                    select_bass(np.column_stack([x, -x]), rate, [point], [point]),
                    [refined],
                )

    def test_hard_release_and_tail_with_no_new_note(self):
        rate = 48000
        t = np.arange(rate) / rate
        point = rate // 4
        x = np.sin(2 * np.pi * 93 * t) * np.exp(-5 * t)
        self.assertEqual(backtrack(x, rate, point), point)
        x[point - 240 :] = 0
        self.assertEqual(backtrack(x, rate, point), point)
