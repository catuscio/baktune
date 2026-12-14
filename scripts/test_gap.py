import unittest

import numpy as np

from gap_fades import choose, options, pair_db
from gap_stress import modes


class GapTests(unittest.TestCase):
    def test_handles(self):
        for length, gap in [(2496, 576), (1536, 1536), (805, 783)]:
            opts = list(options(length, gap, 48000))
            self.assertTrue(opts)
            for shift, size, _ in opts:
                self.assertGreaterEqual(size, gap)
                self.assertLessEqual(shift + size, length)

    def test_phase(self):
        self.assertAlmostEqual(pair_db(np.eye(2))[0], 0)
        self.assertLess(pair_db(np.array([[1, -1], [-1, 1]]))[0], -100)

    def test_silence(self):
        y = np.zeros((12480, 3))
        result, stats = choose(
            np.pad(y, ((480, 480), (0, 0))),
            y,
            5760,
            0,
            480,
            960,
            48000,
            np.ones(3) / 3,
            [1, 2],
            [0],
        )
        self.assertIsNone(result)
        self.assertEqual(stats["trials"], 0)

    def test_preview(self):
        y = np.random.default_rng(5).normal(size=(12000, 4)) * 0.1
        original = y.copy()
        w, env = modes(y, 48000, np.ones((4, 2)) * 0.25, [2, 3])
        self.assertTrue(np.array_equal(y, original))
        self.assertTrue(np.allclose(w["parallel"], (w["kit"] + w["comp"]) / 2))
        self.assertGreater(env.max(), 0)
