import unittest

import numpy as np

from approvals import audit
from audition import optimize, render
from performance import clarity, review, slots
from tail_windows import windows


class TestPerformance(unittest.TestCase):
    def test_simultaneous_and_rest(self):
        pat = {
            "times_ms": list(range(0, 700, 100)),
            "lanes": {
                "floor": "xxxxxx-",
                "hat": "xxxxxx-",
                "kick": "x-x-x--",
                "snare": "------x",
            },
            "estimated": ["hat"],
        }
        o = slots(
            pat,
            {
                "kick": [0, 110, 156, 400],
                "floor": [0, 100, 200, 300, 400, 500],
                "snare": [600],
            },
        )
        self.assertEqual(o["slots"][2]["spread_ms"], 44)
        self.assertEqual(o["slots"][0]["notes"]["hat"]["status"], "unobserved")
        self.assertEqual(o["rest_candidates"][0]["slot"], 2)
        self.assertEqual(o["slots"][-1]["notes"]["snare"]["time_ms"], 600)

    def test_no_reuse(self):
        o = slots({"times_ms": [0, 80], "lanes": {"a": "xx", "b": "--"}}, {"a": [32]})
        self.assertEqual(o["slots"][1]["notes"]["a"]["status"], "unresolved")

    def test_weak_stays_unresolved(self):
        p = {"name": "quiet", "times_ms": [100, 200], "lanes": {"hat": "xx"}}
        r = review([p], {"hat": [200]}, {"hat": [98, 200]})["quiet"]["slots"]
        self.assertEqual(r[0]["notes"]["hat"]["weak_candidate_ms"], 98)
        self.assertIsNone(r[0]["notes"]["hat"]["time_ms"])
        self.assertNotIn("weak_candidate_ms", r[1]["notes"]["hat"])

    def test_return(self):
        p = {
            "name": "fill",
            "times_ms": [0, 200, 400],
            "lanes": {"hat": "--x", "kick": "x-x"},
            "estimated": ["hat"],
            "reference": "steady",
            "return_slot": 3,
        }
        q = {
            "name": "steady",
            "times_ms": [800, 1000, 1200],
            "lanes": {"hat": "xxx", "kick": "x-x"},
        }
        r = review([p, q], {"hat": [99, 406, 1202], "kick": [0, 394, 1199]})
        self.assertEqual([v["offset_delta_ms"] for v in r["fill"]["return"]], [4, -5])
        self.assertTrue(r["fill"]["return"][0]["estimated"])

    def test_flams_and_strength(self):
        x = np.zeros(48000)
        x[[4800, 6000, 9600]] = 1, 1, 0.1
        hits = clarity(x, 48000, [100, 200], [1500, 9500])
        self.assertEqual(len(hits[0]["close_candidates_ms"]), 2)
        self.assertTrue(hits[1]["weak_candidate"])

    def test_short_drop(self):
        x = np.ones(7800)
        z = x.copy()
        z[3600:4200] = 0.4
        a = windows(x, x, z, 48000, 3600, 600)
        self.assertLess(a["12"]["min_db"], -7)
        self.assertGreater(a["60"]["min_db"], -1)

    def test_protection(self):
        x = np.zeros((24000, 3))
        for bad in (
            [[0, 80, 80, "power"]],
            [[10, 0, 500, "power"], [500, 0, 90, "half"]],
        ):
            with self.assertRaises(ValueError):
                render(x, bad)
        with self.assertRaises(ValueError):
            optimize(x, 48000, {}, [[500, 0, 12, "power"]], 0, {"window_ms": [4, 5]})

    def test_approval(self):
        choices = [{"sections": [1, 2], "version": "F"}]
        self.assertEqual(
            audit(
                choices,
                {"1": ["F"], "2": ["F"]},
                {"1": {"approved": None}},
                {"1": "F", "2": "F"},
            ),
            [[1, "approval_mismatch", "F", None]],
        )
        self.assertEqual(
            audit(choices, {"1": ["F"], "2": ["D"]}, {"1": {"approved": "F"}}),
            [[2, "missing_audio", "F"], [2, "unverified", "F"]],
        )
