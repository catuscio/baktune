"""Cross-check sparse alignment, constrained timing and physical mic evidence."""

import csv
import itertools
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from core.alignment import align
from core.fusion import fuse, lag
from core.groove import p_center
from core.onsets import OnsetEvent
from core.quantize import _playable, optimize, plan
from studio import audio_io


def row(sample, offset=24, editable=True):
    return {
        "sample": sample,
        "sub": "1",
        "source": "kick1",
        "flags": "",
        "editable": str(int(editable)),
        "vs_grid_ms": offset,
    }


class TimingPlan(unittest.TestCase):
    def test_alignment_against_all_ordered_subsets(self):
        for samples in itertools.combinations(range(7), 3):
            refs = [1, 3, 4, 6]
            actual = align(samples, refs, 3)
            chosen = [v for v in actual if v is not None]
            self.assertEqual(chosen, sorted(set(chosen)))
            score = sum(
                9 - (t - u) ** 2
                for t, u in zip(samples, actual, strict=True)
                if u is not None
            )
            optimum = max(
                sum(9 - (t - u) ** 2 for t, u in zip(a, b, strict=True))
                for n in range(4)
                for a in itertools.combinations(samples, n)
                for b in itertools.combinations(refs, n)
            )
            self.assertEqual(score, optimum)
        self.assertEqual(align([0, 10, 30], [10], 5), [None, 10, None])

    def test_exhaustive_order_and_optimum(self):
        times = [3, 5, 6, 10]
        for target in itertools.product(range(-2, 3), repeat=2):
            options = [{d: (d - t) ** 2 for d in range(-2, 3)} for t in target] + [
                {0: 0},
                {0: 0, 2: float("inf")},
            ]
            shifts = optimize(times, options, 1000)

            def cost(path, options=options):
                return sum(
                    o[d] + 0.035 * (d - p) ** 2
                    for o, d, p in zip(options, path, [0, *path[:-1]], strict=True)
                )

            def ordered(path):
                actual = [t + d for t, d in zip(times, path, strict=True)]
                return all(a < b for a, b in itertools.pairwise(actual))

            self.assertTrue(ordered(shifts))
            self.assertEqual(shifts[-2:], [0, 0])
            self.assertAlmostEqual(
                cost(shifts),
                min(
                    cost(path) for path in itertools.product(*options) if ordered(path)
                ),
            )

    def test_keep_pocket_correct_outlier_protect_ornaments(self):
        times = [1024, 2024, 3024, 4024, 5050]
        rows = [row(t, t % 1000) for t in times]
        result = plan(rows, list(range(1000, 6000, 1000)), 1000, 6000)
        self.assertEqual([d for _, _, d in result[:4]], [0] * 4)
        self.assertEqual(result[-1][:2], (5000, 24))
        self.assertTrue(-26 < result[-1][-1] < 0)
        for items in (
            [row(20)],
            [row(1000, editable=False)],
            [row(1000), row(1025)],
            [row(1000), row(1000)],
        ):
            self.assertTrue(all(d == 0 for _, _, d in plan(items, [], 1000, 2000)))
        self.assertEqual(
            plan([row(1000)], [], 1000, 2000, require_match=True)[0][-1], 0
        )
        self.assertEqual(plan([row(1000)], [], 1000, 2000, [1020])[0][-1], 0)
        self.assertLess(plan([row(1000)], [], 1000, 2000)[0][-1], 0)

    def test_proposals_respect_first_downbeat_and_complete_bars(self):
        import analyze
        import performance_analysis

        rate = 24000
        t = np.arange(4800) / rate
        rng = np.random.default_rng(49)
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cfg = root / "config.json"
        for instrument, role in (("drums", "snare"), ("guitar", "guitar")):
            wave = np.zeros(6 * rate)
            for point in (0.98, 1.52, 2.98, 5.52):
                source = (
                    rng.normal(size=len(t))
                    if instrument == "drums"
                    else np.sin(2 * np.pi * 220 * t)
                )
                start = round(rate * point)
                wave[start : start + len(t)] = source * 0.15 * np.exp(-30 * t)
            audio_io.write(root / "take.wav", wave, rate, subtype="PCM_24")
            spec = {
                "instrument": instrument,
                "tracks": {role: ["take.wav"]},
                "bpm": 120,
                "downbeatFrame": rate,
                "downbeat_sec": 0,
            }
            cfg.write_text(json.dumps(spec))
            out = root / instrument
            if instrument == "drums":
                analyze.analyze(cfg, out, announce=False)
            else:
                performance_analysis.analyze(cfg, out)
            with (out / "hits.csv").open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([int(r["bar"]) for r in rows], [1, 1, 2, 3])
            self.assertTrue(all(r["editable"] == "1" for r in rows))
            shifts = [int(r["suggested_samples"]) for r in rows]
            self.assertEqual(shifts[0], 0)
            self.assertLess(shifts[1], 0)
            self.assertGreater(shifts[2], 0)  # Can borrow bar one.
            self.assertEqual(shifts[3], 0)

    def test_fade_handles_can_borrow_only_complete_bars(self):
        late = {"bar": 1, "beat": 4, "sub": "a", "sample": 30528}
        self.assertFalse(_playable(late, -317, 24000, 63999, 180, None))
        self.assertTrue(_playable(late, -317, 24000, 64000, 180, None))

    def test_grid_cannot_worsen_a_matched_reference_residual(self):
        for sign in (-1, 1):
            conflict = row(1000, -55 * sign)
            self.assertEqual(
                plan([conflict], [1000 - 9 * sign], 1000, 2000, require_match=True),
                [(1000 - 9 * sign, 0, 0)],
            )
            # An unreferenced performance can still move toward the grid.
            self.assertGreater(plan([conflict], [], 1000, 2000)[0][-1] * sign, 0)

            times = list(range(1000, 6000, 1000))
            rows = [row(t, 0) for t in times[:-1]] + [row(5000, -55 * sign)]
            refs = [t - 12 * sign for t in times[:-1]] + [5000 - 21 * sign]
            self.assertEqual(
                plan(rows, refs, 1000, 6000, require_match=True)[-1],
                (refs[-1], 12 * sign, 0),
            )
            # The same 9 ms residual can improve when grid and pocket agree.
            rows[-1] = row(5000, 0)
            shift = plan(rows, refs, 1000, 6000, require_match=True)[-1][-1]
            self.assertLess(abs(9 * sign + shift), 9)
            # A 9 ms lag is early against a learned 24 ms pocket. Pulling
            # closer to that pocket can increase the raw gap to the guide.
            refs = [t - 24 * sign for t in times[:-1]] + [5000 - 9 * sign]
            shift = plan(rows, refs, 1000, 6000, require_match=True)[-1][-1]
            self.assertLess(abs(-15 * sign + shift), 15)

    def test_pocket_cannot_displace_a_unison(self):
        times = list(range(1000, 6000, 1000))
        for ms in (-7, 0, 7):
            rows = [row(t, 20 if t < 5000 else ms) for t in times]
            for refs in ([], [980, 1980, 2980, 3980, 5000 - ms]):
                self.assertEqual(plan(rows, refs, 1000, 6500)[-1][-1], 0)

    def test_dont_move_on_ambiguous_or_displaced_matches(self):
        for jitter in range(-3, 4):
            items = [row(1000 + jitter), row(1100)]
            for rows, refs in ((items, [1050]), ([row(1050)], [1000 + jitter, 1100])):
                proposals = plan(rows, refs, 1000, 2000)
                self.assertTrue(all(m is None and d == 0 for m, _, d in proposals))
        reassigned = plan([row(1000), row(1060)], [940, 1000], 1000, 2000)
        self.assertTrue(all(d == 0 for _, _, d in reassigned))
        self.assertLess(plan([row(1000)], [980], 1000, 2000)[0][-1], 0)

    def test_inverted_delay_is_analysis_only(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        rate = 24000
        x = np.zeros(rate)
        x[3000:3450] = np.random.default_rng(1).normal(0, 0.1, 450)
        y = -np.roll(x, 60)
        self.assertEqual(lag(x, y, 100)[0], 60)
        paths = {
            "snare1": base / "a.wav",
            "bottom1": base / "b.wav",
            "tom1": base / "c.wav",
        }
        for path, data in zip(paths.values(), (x, y, y * 0.1), strict=True):
            audio_io.write(path, data, rate)

        def hit(t, role, strength):
            return OnsetEvent(t, role, strength, 0.9, 1, (), None, True, True)

        groups = {
            "snare1": [hit(3000, "snare", 1)],
            "bottom1": [hit(3060, "snare", 1)],
            "tom1": [hit(3060, "tom", 0.2)],
        }
        merged = fuse(groups, paths, rate)
        self.assertEqual(len(merged), 2)
        self.assertEqual(merged[0][1].sample, 3000)
        self.assertEqual(merged[0][1].sources, ("snare1", "bottom1"))
        self.assertEqual(merged[1][1].articulation, "bleed")
        self.assertFalse(merged[1][1].editable)

    def test_p_center_is_experimental(self):
        fast = np.ones(100)
        slow = np.minimum(1, np.arange(100) / 40)
        self.assertEqual(p_center(fast, 1000, 0), 0)
        self.assertAlmostEqual(p_center(slow, 1000, 0), 20, delta=2)

    def test_smaller_move_rechecks_and_never_exposes_a_warning(self):
        from unittest.mock import patch

        from prepare import _smaller_move

        intent = {"source": 24000, "destination": 24240}
        statuses = iter(("REVIEW", "PASS", "UNKNOWN", "REVIEW"))

        def render(x, edits, *args, **kwargs):
            decision = {"source": 24000, "destination": 24000 + edits[0][1]}
            return (
                edits,
                x,
                {"intent": decision, "status": next(statuses), "warnings": []},
            )

        with patch("prepare.refine", side_effect=render):
            args = (np.zeros((48000, 2)), 24000, [], "drums", intent, {}, 120, 0)
            retry = _smaller_move(*args)
            assert retry is not None
            self.assertEqual(retry[0][0][1], 84)
            self.assertEqual(retry[2]["intent"]["destination"], 24084)
            self.assertIsNone(_smaller_move(*args))
            self.assertEqual(intent["destination"], 24240)
