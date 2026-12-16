"""A second-kick regression suite using a short synthetic performance."""

import unittest
from itertools import product

from check_onset_context import compare


class OnsetContext(unittest.TestCase):
    def test_same_audio_same_first_bar(self):
        for rate, bpm, onset in product(
            (44100, 48000, 96000), (60, 72, 90, 120), (-40, -20, -10, 10, 40)
        ):
            with self.subTest(rate=rate, bpm=bpm, onset=onset):
                rows = compare(rate, bpm, onset)
                self.assertEqual(rows["mapped"], rows["fixed"])
                # The earlier pickup must not enter the first bar.
                self.assertEqual(len(rows["fixed"]), 3)
                for actual, target in zip(
                    rows["fixed"], (onset, 420, 1380), strict=True
                ):
                    self.assertAlmostEqual(actual, target, delta=10)
                if onset < 0:
                    self.assertEqual(len(rows["cut"]), 2)
                    self.assertAlmostEqual(rows["cut"][1], 1380, delta=10)
