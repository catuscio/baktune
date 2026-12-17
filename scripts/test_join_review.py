import unittest

import numpy as np

from core.audio import render
from core.join_review import attacks, risks
from measurement_view import render as explain
from project_link import validate


class JoinTests(unittest.TestCase):
    def test_proposals(self):
        rows = [
            {"first": i, "last": i, "bar": i, "beat": 2, "ms": -76.25}
            for i in range(1, 101)
        ]
        self.assertIn("-76.25 ms", explain("<move 100>", validate(rows)))

    def test_shared_edges(self):
        x = np.zeros((10000, 2))
        edits = [[2000, 800, 200, "linear_sum"], [6000, 0, 200, "linear_sum"]]
        x[[1500, 2050, 5500]] = [0.5, -0.5]
        hits = attacks(x, 10000, 120)
        result = risks(x, render(x, edits), hits, edits, 10000, 120)
        self.assertEqual(result, ["attack", "repeat", "skip"])
        x.fill(0.3)
        self.assertFalse(risks(x, render(x, edits), [], [], 10000, 120))
        x[1200:1400] *= -1
        self.assertEqual(
            risks(x, render(x, edits), np.array([]), edits, 10000, 120), ["tail"]
        )

    def test_spacing(self):
        x = np.zeros((10000, 2))
        edits = [[2000, -800, 200, "linear_sum"], [6000, 0, 200, "linear_sum"]]
        hits = np.array([1800, 3100])
        z = render(x, edits)
        self.assertEqual(risks(x, z, hits, edits, 10000, 120), ["spacing"])
        self.assertFalse(risks(x, z, hits, edits, 10000, 240))

    def test_unmixed_reuse_without_peaks(self):
        x = np.arange(1000)[:, None] * np.array([0.0002, -0.0002])
        for sign in (-1, 1):
            for jump in (19, 20, 21, 22, 80):
                edits = [[300, sign * jump, 20, "half"], [700, 0, 20, "half"]]
                z = render(x, edits)
                cues = risks(x, z, np.array([]), edits, 1000, 120)
                self.assertEqual("reused" in cues, jump >= 22)
                np.testing.assert_array_equal(z, render(x, edits))
                for level in (0, 0.03):
                    dc = np.full_like(x, [level, -level])
                    silent = risks(
                        dc, render(dc, edits), np.array([]), edits, 1000, 120
                    )
                    self.assertNotIn("reused", silent)

    def test_adjacent_fades_can_remove_or_combine_reuse(self):
        x = np.linspace(0.1, 0.2, 1000)[:, None]

        def check(moves):
            edits = [[start, delay, 20, "linear_sum"] for start, delay in moves]
            return risks(x, render(x, edits), np.array([]), edits, 1000, 120)

        self.assertNotIn("reused", check([(300, 80), (320, 0)]))
        self.assertNotIn("reused", check([(300, 80), (321, 0)]))
        self.assertIn("reused", check([(300, 80), (322, 0)]))
        self.assertIn("reused", check([(300, 21), (320, 42), (700, 0)]))

    def test_reuse_follows_source_positions_not_identical_notes(self):
        x = np.tile([0.15, 0.2], 500)[:, None]
        edits = [[300, 20, 20, "power"], [700, 0, 20, "power"]]
        self.assertNotIn(
            "reused", risks(x, render(x, edits), np.array([]), edits, 1000, 120)
        )
