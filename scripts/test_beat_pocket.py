"""Groove protection on repeated phrases, changing grids and sparse anchors."""

import unittest

from core.groove import groupings, tendencies
from core.quantize import plan
from timing_map import SongGrid


def phrase(pattern, bars, error=0):
    rows = []
    refs = []
    for i in range(bars * len(pattern)):
        bar, beat = divmod(i, len(pattern))
        offset = pattern[beat] + (error if i == 8 else 0)
        t = 500 * (i + 1)
        rows.append(
            {
                "source": "snare1",
                "sub": "1",
                "beat": beat + 1,
                "bar": bar + 1,
                "vs_grid_ms": offset,
                "editable": "1",
                "flags": "",
                "sample": t + offset,
            }
        )
        refs.append(t)
    return rows, refs


class BeatPocket(unittest.TestCase):
    def test_stable_guide_refines_existing_slip_only(self):
        rows, refs = phrase((12, -15, 12, -15), 4, 30)
        guided = plan(rows, refs, 1000, 10000)
        grid = plan(rows, [], 1000, 10000)
        self.assertEqual([i for i, (_, _, d) in enumerate(guided) if d], [8])
        self.assertLess(abs(30 + guided[8][2]), abs(30 + grid[8][2]))
        prior = plan(
            rows, refs, 1000, 10000, origins={rows[8]["sample"]: rows[8]["sample"] - 1}
        )
        self.assertEqual(prior[8][2], grid[8][2])
        # One fewer qualifying bar cannot strengthen an existing correction.
        rows[0]["editable"] = "0"
        sparse = plan(rows, refs, 1000, 10000)
        self.assertLessEqual(abs(sparse[8][2]), abs(grid[8][2]))

    def test_refinement_cannot_pull_a_note_further_from_raw_unison(self):
        rows, refs = phrase((-15, 15, -15, 15), 4, 30)
        guided = plan(rows, refs, 1000, 10000)
        grid = plan(rows, [], 1000, 10000)
        self.assertEqual(guided[8][2], grid[8][2])
        self.assertLess(abs(15 + guided[8][2]), 15)
        rows[8]["editable"] = "0"
        self.assertEqual(plan(rows, refs, 1000, 10000)[8][2], 0)

    def test_no_guideless_moves_without_a_repeat(self):
        for pattern in ((24,), (0, 20, -20, 0)):
            rows, refs = phrase(pattern, 1)
            self.assertFalse(any(d for _, _, d in plan(rows, [], 1000, 4000)))
            self.assertTrue(any(d for _, _, d in plan(rows, refs, 1000, 4000)))
            # The presence of a distant guide cannot license a grid move.
            self.assertFalse(any(d for _, _, d in plan(rows, [3600], 1000, 4000)))

    def test_normal_nearby_scatter_vetoes_grid_moves_but_not_clear_slips(self):
        for slip in (15, 36):
            rows, refs = phrase((0, 8, -9, 11), 5)
            for i, r in enumerate(rows):
                offset = r["vs_grid_ms"] * (1 if i // 4 % 2 else -1)
                if i == 8:
                    offset = slip
                r.update(vs_grid_ms=offset, sample=refs[i] + offset)
            grid = plan(rows, [], 1000, 14000)
            paired = plan(rows, refs, 1000, 14000)
            self.assertEqual(
                [i for i, (_, _, d) in enumerate(grid) if d], [8] if slip > 30 else []
            )
            self.assertEqual([i for i, (_, _, d) in enumerate(paired) if d], [8])
            self.assertLess(abs(slip + paired[8][2]), slip)

    def test_repeat_and_isolated_error(self):
        for pattern in (
            (12, 12, 12, 12),
            (0, 20, 0, 20),
            (15, -15, 15, -15),
            (8, -19, 13),
        ):
            for error in (0, 30):
                rows, refs = phrase(pattern, 4, error)
                for guide in ([], refs):
                    with self.subTest(pattern=pattern, error=error, guide=bool(guide)):
                        shifts = [d for _, _, d in plan(rows, guide, 1000, 10000)]
                        self.assertEqual(
                            [i for i, d in enumerate(shifts) if d], [8] if error else []
                        )
                        if error:
                            self.assertLess(abs(shifts[8] + error), error)

    def test_two_and_three_bar_repeat_vetoes_pooled_correction(self):
        for pattern in ((17, -11, 12, -16), (17, -13)):
            for bars in (2, 3):
                rows, refs = phrase(pattern, bars)
                self.assertFalse(any(d for _, _, d in plan(rows, refs, 1000, 8000)))

    def test_a_two_bar_grid_needs_repeated_positions_outside_the_slip(self):
        rows, _ = phrase((16, 22, -17, -28), 2)
        for r in rows[4:]:
            r["vs_grid_ms"] -= 31
            r["sample"] -= 31
        self.assertFalse(any(d for _, _, d in plan(rows, [], 1000, 6000)))
        # A pair of stable beats on the same source permits a clear exception.
        rows, _ = phrase((0, 10, -9, 13), 2)
        rows[4]["vs_grid_ms"] += 34
        rows[4]["sample"] += 34
        shifts = [d for _, _, d in plan(rows, [], 1000, 6000)]
        self.assertEqual([i for i, d in enumerate(shifts) if d], [4])
        rows[5]["section"] = rows[6]["section"] = "bridge"
        self.assertFalse(any(d for _, _, d in plan(rows, [], 1000, 6000)))

    def test_two_observations_cannot_break_a_tie_or_move_the_closer_one(self):
        for before, after in ((17, -17), (17, -21), (12, 42), (-12, -42)):
            rows, refs = phrase((before, 0, -19, 11), 2)
            rows[4].update(sample=refs[4] + after, vs_grid_ms=after)
            for guide in ([], refs):
                shifts = [d for _, _, d in plan(rows, guide, 1000, 6000)]
                self.assertEqual(shifts[0], 0)
                self.assertEqual(
                    [i for i, d in enumerate(shifts) if d],
                    [4] if abs(after) == 42 else [],
                )
                if shifts[4]:
                    self.assertLess(
                        abs(after + shifts[4] - before), abs(after - before)
                    )

    def test_alternating_bars_and_natural_jitter(self):
        for offsets in (
            [18, -18, 18, -18],
            [0, 20, 0, 20, 0],
            [18, -18, 19, -17, 19],
            [18, -18, 18, -18] * 4,
            [53, 51, 54, 52],
            [25, 15, 19, 16, 23, 21, 14, 24],
        ):
            rows, refs = phrase((0,), len(offsets))
            for r, v in zip(rows, offsets, strict=True):
                r.update(sample=r["sample"] + v, vs_grid_ms=v)
            for guide in ([], refs):
                self.assertFalse(any(d for _, _, d in plan(rows, guide, 1000, 10000)))

    def test_unique_fill_and_contaminated_peer_cannot_create_a_new_target(self):
        rows, refs = phrase((0, 15, 0, -15), 5)
        rows[1]["sub"] = "&"
        rows[5].update(sub="&", editable=0)
        rows[9].update(sub="&", flags="edge")
        for guide in (refs, []):
            self.assertEqual(plan(rows, guide, 1000, 12000)[1][2], 0)

    def test_explicit_sections_do_not_pull_one_another(self):
        rows, refs = phrase((0, 15, 0, 11), 8)
        for i, r in enumerate(rows):
            r["section"] = "verse" if i < 16 else "chorus"
            if i >= 16:
                r.update(vs_grid_ms=-r["vs_grid_ms"], sample=refs[i] - r["vs_grid_ms"])
        for guide in (refs, []):
            result = plan(rows, guide, 1000, 18000)
            self.assertEqual([b for _, b, _ in result], [r["vs_grid_ms"] for r in rows])
            self.assertFalse(any(d for _, _, d in result))

    def test_evidence_stays_inside_tempo_segment_and_meter(self):
        grid = SongGrid(["1:120:4/4", "5:96:4/4", "9:96:3/4"], 1000, 0, 30000)
        rows = []
        for bar, bias in enumerate([15] * 4 + [-15] * 4 + [23] * 4, 1):
            rows.append(
                {
                    "bar": str(bar),
                    "beat": "2",
                    "sub": "&",
                    "source": "guitar1",
                    "vs_grid_ms": str(bias),
                    "sample": grid.sample(bar, 2.5) + bias,
                    "flags": "",
                    "editable": "1",
                }
            )
        result = plan(rows, [], 1000, 30000, grid=grid)
        self.assertEqual([b for _, b, _ in result], [15] * 4 + [-15] * 4 + [23] * 4)
        self.assertFalse(any(d for _, _, d in result))
        # Sparse 3/4 must not inherit a center from 4/4.
        sparse = plan(rows[:9], [], 1000, 30000, grid=grid)
        self.assertEqual(sparse[-1][1], 0)

    def test_uncertain_is_distinct_from_a_stable_zero(self):
        rows, refs = phrase((0,), 5)
        for r, delta in zip(rows, (-20, -20, 20, 20, 30), strict=True):
            r["sample"] += delta
            r["vs_grid_ms"] = delta
        self.assertEqual(plan(rows, refs, 1000, 4000)[-1][-1], 0)
        for r, t in zip(rows[:4], refs[:4], strict=True):
            r.update(sample=t, vs_grid_ms=0)
        self.assertLess(plan(rows, refs, 1000, 4000)[-1][-1], 0)

    def test_fallback_and_specific_zero_ignore_rejected_observations(self):
        rows, _ = phrase((12, 12, 12, 0), 4)
        levels = groupings(rows)
        offsets = [r["vs_grid_ms"] for r in rows]
        self.assertEqual(tendencies(levels, offsets)[0], offsets)
        offsets[3] = offsets[7] = None
        # Three other positions support a broad median. The two remaining
        # repetitions at the last beat agree with each other and veto it.
        biases, blocked = tendencies(levels, offsets)
        self.assertEqual(biases[-1], 12)
        self.assertTrue(blocked[-1])
        self.assertEqual(biases[3], 0)
