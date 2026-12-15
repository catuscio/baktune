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
