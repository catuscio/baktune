"""Low drum RMS timing requires independent rises."""

import unittest

import numpy as np

from core.drum_edge import refine


class TomTimingTests(unittest.TestCase):
    def test_isolated_low_head_rise_can_precede_the_loudest_cycle(self):
        for rate in (24000, 44100, 48000):
            hop = round(rate * 0.001)
            start = 25 * hop
            x = np.zeros((100 * hop, 2))
            t = np.arange(len(x) - start) / rate
            x[start:, 1] = np.sin(2 * np.pi * 128 * t)
            positions = [start + 3 * hop]
            self.assertEqual(
                refine(x, rate, "tom", positions, [start + hop]).tolist(), [start]
            )
            self.assertEqual(
                refine(x, rate, "snare", positions, [start + hop]).tolist(), positions
            )

    def test_faint_tom_keeps_contact_clock_when_a_louder_accent_is_present(self):
        rate = 48000
        hop = 48
        start = 25 * hop
        x = np.zeros(100 * hop)
        x[start : start + 10 * hop] = 0.12
        x[75 * hop : 80 * hop] = 0.9
        raw = [start + 3 * hop]
        self.assertEqual(refine(x, rate, "tom", raw, [start + hop]).tolist(), raw)
