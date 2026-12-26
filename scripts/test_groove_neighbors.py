"""Grid-only recovery requires independent, local evidence on the same voice."""

import unittest

from core.groove import _grid_guard, groupings
from core.quantize import plan

RATE = 48000
MS = RATE // 1000


def strike(index, offset, *, hat=False):
    return {
        "sample": (1000 + 500 * index + (250 if hat else 0) + offset) * MS,
        "source": "hat" if hat else "snare",
        "sub": "&" if hat else "1",
        "bar": index // 4 + 1,
        "beat": index % 4 + 1,
        "vs_grid_ms": offset,
        "flags": "",
        "editable": 1,
    }


def phrase(value, neighbor=0):
    """A repeated quarter-note phrase with 10 ms local scatter around bar 13."""
    rows = []
    for index in range(100):
        gap = abs(index - 48)
        offset = 10 if gap <= 8 else 0
        if gap == 1:
            offset = neighbor
        elif gap == 0:
            offset = value
        rows.append(strike(index, offset))
    return rows


def shift(rows, index=48, protected=()):
    return plan(rows, [], RATE, 60 * RATE, protected)[index][2]


class GrooveNeighbors(unittest.TestCase):
    def test_steady_second_voice_cannot_clear_first_voice_veto(self):
        # The hats dilute the pooled short-window jitter. The snare alone
        # still fails the short check even though it passes the long one.
        for hats in (False, True):
            rows = []
            for bar in range(25):
                gap = abs(bar - 12)
                offset = 0
                if gap == 0:
                    offset = 24
                elif gap <= 4:
                    offset = -12 if gap % 2 else 12
                rows.append(strike(4 * bar, offset))
                if hats:
                    rows.append(strike(4 * bar, 0, hat=True))
            self.assertEqual(shift(rows, 24 if hats else 12), 0)

    def test_isolated_excursion_and_coherent_neighbor_motion(self):
        for sign in (-1, 1):
            rows = phrase(30)
            for row in rows:
                row["sample"] += (sign - 1) * row["vs_grid_ms"] * MS
                row["vs_grid_ms"] *= sign
            self.assertEqual(shift(rows), -sign * 18 * MS)
        self.assertEqual(shift(phrase(30, neighbor=14)), 0)
        self.assertEqual(shift(phrase(35, neighbor=25)), 0)

    def test_recovery_cannot_override_protection(self):
        rows = phrase(30)
        for delta in (-54, 54):
            self.assertEqual(
                shift(rows, protected=[rows[48]["sample"] + delta * MS]), 0
            )
        for field, value in (("flags", "multiple_hits"), ("editable", 0)):
            rows = phrase(30)
            rows[48][field] = value
            self.assertEqual(shift(rows), 0)
        self.assertEqual(shift(phrase(7)), 0)

    def test_distant_bars_cannot_validate_local_duplicates(self):
        # Test the guard directly so invalid rows are not hidden by the
        # detector's multiple-hit filter.
        offsets = [10.0] * 41
        offsets[19:22] = [0.0, 24.0, 0.0]
        rows = [strike(4 * i, value) for i, value in enumerate(offsets)]
        for case in (
            "distinct",
            "one_duplicate",
            "unknown",
            "crowded",
            "short_section",
        ):
            with self.subTest(case=case):
                bars = [r["bar"] for r in rows]
                if case == "one_duplicate":
                    bars[19] = bars[20]
                elif case == "unknown":
                    bars[20] = None
                elif case == "crowded":
                    bars[12:29] = [21] * 17
                elif case == "short_section":
                    for i, row in enumerate(rows):
                        row["section"] = int(12 <= i <= 28)
                        if 12 <= i <= 28 and not 19 <= i <= 22:
                            row["beat"] = 2
                blocked = [False] * len(rows)
                _grid_guard(groupings(rows), offsets, bars, [0.0] * len(rows), blocked)
                self.assertEqual(blocked[20], case != "distinct")
