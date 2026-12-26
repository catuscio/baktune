"""Rate and translation invariants for finger-bass marker refinement."""

import unittest

import numpy as np

from core.bass_contact import _later, contacts


class BassClock(unittest.TestCase):
    def test_rounded_decimation_never_advances_more_than_eight_ms(self):
        for rate in (11025, 22050, 44100, 48000):
            with self.subTest(rate=rate):
                step = round(rate / 4000)
                points = np.arange(1, 7) * rate // 4
                x = np.zeros(2 * rate)
                for start in points - 64 * step:
                    x[start : start + (rate // 12)] = np.sin(
                        np.arange(rate // 12) * 400 * np.pi / rate
                    )
                refined = contacts(x[:, None], rate, points.tolist())
                advance = points - refined
                np.testing.assert_array_equal(advance, min(32 * step, rate * 8 // 1000))

    def test_tied_phases_are_independent_of_padding(self):
        rate = 48000
        points = np.arange(1, 9) * 12000 + np.tile([0, 48], 4)
        x = np.zeros(3 * rate)
        for start in points + 384:
            x[start : start + 1200] = np.cos(np.arange(1200) * 400 * np.pi / rate)
        for pad in (0, 48):
            markers = (points + pad).tolist()
            y = np.pad(x, (pad, 0))
            self.assertEqual(_later(y, rate, markers, markers), markers)
            subset = markers[::2]
            self.assertTrue(np.all(np.array(_later(y, rate, subset, subset)) > subset))
