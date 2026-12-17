import unittest

import numpy as np

from core.audio import render
from decay_context import _minima, measure_tails, summarize_tails
from tail_windows import low, windows


def screen(x, y, edits, rate):
    def read(start, end):
        return x[start:end], y[start:end]

    groups = {"tom": [0], "oh": [1]}
    return summarize_tails(measure_tails(rate, edits, read, len(x), groups))


class DecayTests(unittest.TestCase):
    def test_clean_hit_on_unused_arm(self):
        r = 48000
        j, d, n = 9600, 960, 1200
        edits = [[j, d, n, "half"], [24000, 0, n, "power"]]
        first = j + n + 96
        x = np.zeros((r, 2))
        time = np.arange(1824) / r
        for mic, hz in enumerate((100, 7634)):
            x[first : first + len(time), mic] = (
                0.25 * np.hanning(len(time)) * np.sin(2 * np.pi * hz * time)
            )
        y = render(x, edits)
        np.testing.assert_array_equal(y, np.roll(x, d, axis=0))
        # The original rolling means see a hit on the unused arm.
        pad = round(0.075 * r)
        raw = low(x[j - pad - d : j + n + pad, 0], r)
        heard = low(y[j - pad : j + n + pad, 0], r)
        legacy = windows(raw[d:], raw[:-d], heard, r, pad, n)
        self.assertLess(legacy["60"]["min_db"], -3)
        self.assertGreater(legacy["60"]["reference_dbfs"], -65)
        data = screen(x, y, edits, r)
        self.assertGreater(data["measured"], 0)
        self.assertFalse(data["warnings"])

    def test_low_and_high_cancellation(self):
        for r in (32000, 44100, 48000, 96000):
            d = round(0.005 * r)
            t = np.arange(r) / d
            x = np.column_stack([np.sin(np.pi * t), -np.sin(81 * np.pi * t)]) * 0.3
            for curve in ("linear_sum", "half", "power"):
                edits = [
                    [round(p * r), delay, round(0.08 * r), curve]
                    for p, delay in ((0.25, d), (0.65, 0))
                ]
                data = screen(x, render(x, edits), edits, r)
                self.assertEqual(data["measured"], 8)
                self.assertEqual(data["weak"], 0)
                self.assertEqual(
                    {(a["frame"], a["role"]) for a in data["warnings"]},
                    {(e[0], role) for e in edits for role in ("tom", "oh")},
                )
                short = [w for w in data["warnings"] if w["window_ms"] == 12]
                self.assertEqual(len(short), 4)
                for row in short:
                    self.assertLess(row["overlap_db"], -10)
                    self.assertLess(row["similarity"], -0.9)
                    self.assertLess(row["min_24ms_db"], -3)
                    self.assertGreater(row["min_60ms_db"], row["change_db"])
                self.assertFalse(screen(x, x, edits, r)["warnings"])

    def test_nearby_joins_and_an_exact_period_move(self):
        r = 48000
        t = np.arange(r) / r
        x = 0.3 * np.column_stack([np.sin(200 * np.pi * t), np.cos(16000 * np.pi * t)])
        edits = [[9600, 480, 768], [10400, -480, 768], [11200, 0, 768]]
        y = render(x, [[*row, "linear_sum"] for row in edits])
        np.testing.assert_allclose(x, y, atol=1e-11)
        report = screen(x, y, edits, r)
        self.assertEqual(report["measured"], 12)
        self.assertEqual(report["warnings"], [])

    def test_quiet_point_cannot_hide_active_loss(self):
        expected = np.array([[1e-10, 0.0], [1e-4, 0.0], [1e-4, 0.0]])
        heard = expected * np.array([[0], [0.1], [1]])
        first, second = _minima(expected, heard, 1, slice(None))
        self.assertEqual(first[0], 1)
        self.assertAlmostEqual(first[1], -10.0)
        self.assertIsNone(second)

    def test_silence_and_missing_context_are_reported(self):
        x = np.zeros((48000, 2))
        data = screen(x, x, [[100, 0, 24], [12000, 0, 480]], 48000)
        self.assertEqual(data["weak"], 4)
        self.assertEqual(data["measured"], 0)
        self.assertEqual(data["incomplete"], [100])
        self.assertFalse(data["warnings"])
