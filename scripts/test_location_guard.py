"""Paired synthetic planner controls for uncertain string contacts."""

import unittest
from itertools import product

from core.quantize import plan

RATE = 48000
MS = RATE // 1000
FRAMES = 20 * RATE


def phrase(error, pocket=0):
    refs = [(2 * i + 1) * RATE for i in range(9)]
    rows = []
    for bar, t in enumerate(refs, 1):
        offset = pocket + (error if bar == 5 else 0)
        rows.append(
            {
                "source": "bass1",
                "bar": bar,
                "beat": 1,
                "sub": "1",
                "flags": "",
                "editable": 1,
                "sample": t + offset * MS,
                "vs_grid_ms": offset,
                "uncertainty_ms": "12.0",
            }
        )
    return rows, refs


def trials():
    for sign, pocket, error, guided in product(
        (-1, 1), (0, 10), (8, 10, 12, 16, 20, 24), (False, True)
    ):
        rows, refs = phrase(error * sign, pocket * sign)
        yield rows, refs if guided else [], error * sign


class LocationGuard(unittest.TestCase):
    def test_pattern_requires_three_other_bars_and_resolved_clock(self):
        for error, expected in [
            (0, "within_pattern"),
            (10, "unresolved"),
            (20, "deviation"),
        ]:
            rows, refs = phrase(error)
            for clock in ([], refs):
                labels = []
                plan(rows, clock, RATE, FRAMES, timing_basis=labels)
                self.assertEqual(labels[4], expected)
            rows[0]["editable"] = 0
            labels = []
            plan(rows, [], RATE, FRAMES, require_match=True, timing_basis=labels)
            self.assertEqual(labels, ["protected"] + ["unresolved"] * 8)
            labels = []
            plan(rows[1:4], refs, RATE, FRAMES, timing_basis=labels)
            self.assertEqual(labels, ["unresolved"] * 3)

    def test_uncertain_contacts_and_distinct_slips(self):
        for rows, guide, error in trials():
            with self.subTest(
                error=error, guided=bool(guide), pocket=rows[0]["vs_grid_ms"]
            ):
                result = plan(rows, guide, RATE, FRAMES)
                match, bias, shift = result[4]
                self.assertEqual(match, guide[4] if guide else None)
                self.assertEqual(bias, rows[0]["vs_grid_ms"])
                self.assertFalse(any(d for i, (_, _, d) in enumerate(result) if i != 4))
                if abs(error) <= 12:
                    self.assertEqual(shift, 0)
                else:
                    self.assertLess(abs(error * MS + shift), abs(error * MS))

    def test_both_clocks_and_raw_unison(self):
        for guided in (False, True):
            rows, refs = phrase(20, -10)
            guide = refs if guided else []
            self.assertEqual(plan(rows, guide, RATE, FRAMES)[4][2], 0)
            rows, refs = phrase(20)
            origins = {rows[4]["sample"]: refs[4] + 12 * MS}
            self.assertEqual(plan(rows, guide, RATE, FRAMES, origins=origins)[4][2], 0)
            self.assertLess(plan(rows, guide, RATE, FRAMES)[4][2], 0)

    def test_decimal_pocket_tie(self):
        rows, _ = phrase(12, 10)
        rows[4].update(
            vs_grid_ms=22.1, sample=rows[4]["sample"] + 5, uncertainty_ms=12.1
        )
        self.assertEqual(plan(rows, [], RATE, FRAMES)[4][2], 0)

    def test_legacy_and_invalid_estimates(self):
        rows, refs = phrase(10)
        del rows[4]["uncertainty_ms"]
        prior = plan(rows, refs, RATE, FRAMES)
        self.assertLess(prior[4][2], 0)
        for value in (None, "", 0, 2.5, 7):
            rows[4]["uncertainty_ms"] = value
            self.assertEqual(plan(rows, refs, RATE, FRAMES), prior)
        for value in (-1, "nan", "inf", "unknown"):
            rows[4]["uncertainty_ms"] = value
            self.assertEqual(plan(rows, refs, RATE, FRAMES)[4][2], 0)
