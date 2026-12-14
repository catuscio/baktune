import unittest

import numpy as np

from fill_audit import match, sequences
from patterns import describe
from seam_audit import runs


class Test(unittest.TestCase):
    def test_missing_extra(self):
        p, z = match([(0, 1), (90, 1), (180, 1)], [(0, 1), (181, 1), (190, 1)], [])
        self.assertIsNone(p[1][1])
        self.assertEqual(z, [(190, 1)])

    def test_previous_fill(self):
        for gap, late in [(117, 160), (103, 140)]:
            self.assertEqual(
                len(
                    sequences([[0, 0, "T"], [gap, late, "F"]], {"bpm": 72})[
                        "interval_flags"
                    ]
                ),
                1,
            )

    def test_sizes(self):
        for n in [3, 4, 5, 6, 7, 9, 11, 17, 32]:
            s = sequences(
                [[100 * i, 100 * i + 30, str(i % 5)] for i in range(n)], {"bpm": 96}
            )
            self.assertEqual(len(s["events"]), n)
            self.assertEqual(len(s["runs"]), 1)
            self.assertFalse(s["interval_flags"])

    def test_tempo_triplet_flam(self):
        r = {
            "bpm": 100,
            "tempo_ms": [[0, 100], [300, 200]],
            "motifs": [
                {
                    "name": "test",
                    "lanes": ["tom", "*", "floor"],
                    "beats": [1 / 6, 1 / 6],
                }
            ],
        }
        v = sequences(
            [
                [t, t, k]
                for t, k in [
                    (0, "tom"),
                    (5, "kick"),
                    (100, "snare"),
                    (200, "floor"),
                    (300, "tom"),
                    (350, "tom"),
                    (375, "snare"),
                ]
            ],
            r,
        )
        d = describe(v["events"], v["runs"], r)[0]
        self.assertIn(["test", 0], d["tags"])
        self.assertEqual([i[0] for i in d["steps"]], ["16T"] * 4 + ["close"])

    def test_clipping(self):
        self.assertEqual(runs(np.array([-1.0, -1.0, 0.0, 1.0])), [[0, 2], [3, 1]])


if __name__ == "__main__":
    unittest.main()
