"""Separate raw and pocket-relative evidence for a grid-only outlier."""

import unittest

from core.groove import _grid_guard, groupings
from test_groove_neighbors import strike


class PocketContrast(unittest.TestCase):
    def test_raw_separation_is_required_even_when_learned_offsets_explain_neighbors(
        self,
    ):
        for sign in (-1, 1):
            for gap in (7, 8):
                offsets = [10.0 * sign] * 41
                near = (24 - gap) * sign
                offsets[19:22] = [near, 24 * sign, near]
                bias = [0.0] * 41
                bias[19] = bias[21] = near
                rows = [strike(4 * i, v) for i, v in enumerate(offsets)]
                blocked = [False] * len(rows)
                _grid_guard(
                    groupings(rows), offsets, [r["bar"] for r in rows], bias, blocked
                )
                self.assertEqual(blocked[20], gap <= 7)

    def test_small_excursion_in_scattered_passage_is_held(self):
        for jitter, value, expected in [(4, 21, True), (4, 22, False), (3, 21, False)]:
            offsets = [jitter] * 41
            offsets[20] = value
            rows = [strike(4 * i, v) for i, v in enumerate(offsets)]
            blocked = [False] * len(rows)
            _grid_guard(
                groupings(rows),
                offsets,
                [r["bar"] for r in rows],
                [0] * len(rows),
                blocked,
            )
            self.assertEqual(blocked[20], expected)
