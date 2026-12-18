"""Independent attack and editing safeguards on synthetic strings."""

import csv
import io
import unittest

import numpy as np

from core.events import detect, string_event
from core.onsets import select
from performance_analysis import _rows


class StringOnsets(unittest.TestCase):
    def test_same_pitch_repeated_slow_attacks(self):
        rate = 24000
        x = np.zeros(2 * rate)
        t = np.arange(rate // 3) / rate
        for start in (6000, 18000, 30000):
            x[start : start + len(t)] = (
                np.sin(2 * np.pi * 62 * t) * np.minimum(t / 0.032, 1) * np.exp(-8 * t)
            )
        x = np.column_stack((x, -x))
        before = x.copy()
        points = detect(x, rate, 100, 16, "finger")
        np.testing.assert_allclose(points, [6000, 18000, 30000], atol=0.005 * rate)
        np.testing.assert_array_equal(x, before)

    def test_slide_without_new_attack(self):
        rate = 24000
        t = np.arange(rate) / rate
        phase = np.cumsum(2 * np.pi * (65 + 50 * np.clip((t - 0.3) / 0.2, 0, 1)) / rate)
        x = np.sin(phase) * np.exp(-1.2 * t)
        points = detect(
            np.r_[np.zeros(4000), x, np.zeros(4000)][:, None], rate, 100, 16, "slide"
        )
        np.testing.assert_allclose(points, [4000], atol=0.005 * rate)

    def test_protection_is_independent_of_movement(self):
        events = [
            string_event(i, "bass1", style, level, flags, delay)
            for i, (style, level, flags, delay) in enumerate(
                [
                    ("finger", 1, [], 5),
                    ("slide", 1, [], 5),
                    ("finger", 0.09, [], 5),
                    ("finger", 1, ["multiple_notes"], 5),
                    ("finger", 1, [], 50),
                ]
            )
        ]
        self.assertEqual(select(events, "protect"), events)
        self.assertEqual(select(events, "edit"), events[:1])

    def test_timing_rows_carry_source_and_preserve_slides(self):
        stream = io.StringIO()
        data = ([12000], np.ones(200), [1.0])
        _rows(stream, data, [], "guitar1", 24000, 24000, 120, None, 0, style="slide")
        stream.seek(0)
        row = next(csv.DictReader(stream))
        self.assertEqual(row["articulation"], "slide")
        self.assertEqual(row["editable"], "0")
        self.assertEqual(row["evidence"], "guitar1")
        self.assertLess(float(row["confidence"]), 0.8)
        self.assertGreater(float(row["uncertainty_ms"]), 0)
