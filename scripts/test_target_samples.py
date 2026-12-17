"""A measured note is pinned to the original WAV, even across a meter change."""

import unittest

import numpy as np

from core.audio import render
from group_edits import sections
from project_link import _preflight, validate
from timing_map import SongGrid


class ExactTarget(unittest.TestCase):
    rate = 48000

    def setUp(self):
        self.row = {"first": 2, "last": 2, "bar": 2, "beat": 1, "ms": -13.5}

    def build(self, item, grid=None):
        return sections([item], 120, self.rate, 240000, "en", grid)["1"]

    def test_exact_early_downbeat(self):
        for grid in (
            None,
            SongGrid(["1:120:4/4", "2:160:7/8"], self.rate, 500, 240000),
        ):
            nominal = 96000 if grid is None else grid.sample(2)
            for offset in (-2733, -1, 0, 125):
                with self.subTest(grid=grid, offset=offset):
                    sample = nominal + offset
                    section = self.build({**self.row, "sample": sample}, grid)
                    x = np.zeros((section["end"] - section["start"], 3))
                    x[sample - section["start"]] = [0.5, -0.25, 0.25]
                    for key, shift in (("B", -648), ("C", -324)):
                        intent = section["intents"][key]
                        self.assertEqual(
                            intent, {"source": sample, "destination": sample + shift}
                        )
                        left, right = section["versions"][key]
                        self.assertEqual(
                            left[0] + left[2] + right[0],
                            2 * (sample - section["start"]),
                        )
                        moved = render(x, section["versions"][key])
                        np.testing.assert_array_equal(
                            np.flatnonzero(moved[:, 0]),
                            [sample + shift - section["start"]],
                        )

    def test_malformed_or_off_beat_sample(self):
        for sample in (True, -1, 0, 96000.0, 2**53, 240000, 108000):
            with self.subTest(sample=sample), self.assertRaises(ValueError):
                self.build({**self.row, "sample": sample})
        for extra in (
            {"at": 1.0},
            {
                "variants": [
                    {
                        "edits": [
                            [30000, 10, 200, "power"],
                            [40000, 0, 200, "linear_sum"],
                        ]
                    }
                ]
            },
        ):
            with self.assertRaises(ValueError):
                self.build({**self.row, "sample": 96000, **extra})

    def test_shared_proposal_preserves_position(self):
        request = [{**self.row, "sample": 95819}]
        data = {"rate": self.rate, "bpm": 120, "frames": 240000}
        self.assertEqual(_preflight(request, data), request)
        with self.assertRaises(ValueError):
            _preflight(request, {})
        with self.assertRaises(ValueError):
            _preflight(request, {**data, "bpm": 90})
        for field, value in (("sample", 1.5), ("sample", False), ("approve", True)):
            with self.assertRaises(ValueError):
                validate([{**self.row, field: value}])

    def test_grid_only_proposals_obey_the_same_ownership_and_file_bounds(self):
        data = {"rate": self.rate, "bpm": 120, "frames": 240000}
        self.assertEqual(_preflight([self.row], data), [self.row])
        for bad in ([self.row, self.row], [{**self.row, "last": 3}]):
            with self.assertRaises(ValueError):
                _preflight(bad, data)
