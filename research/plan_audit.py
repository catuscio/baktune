"""Independent timing-plan and rendered preview checks on synthetic inputs.

Run PYTHONPATH=scripts python research/plan_audit.py from the repository root.
TimingPlan.tla abstracts one delay per physical action, so simultaneous mics
are grouped here before checking strict ordering. Its omitted constraints
are exercised against actual DSP geometry and renders as well.
"""

import itertools
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from core.quantize import plan
from delivery import render_performance
from performance_quality import check_joins, verify_move
from prepare import prepare
from studio import audio_io


def row(sample, offset=0, editable=True):
    return {
        "sample": sample,
        "sub": "1",
        "source": "snare1",
        "flags": "",
        "editable": str(int(editable)),
        "vs_grid_ms": offset,
    }


class TimingAudit(unittest.TestCase):
    def test_ornaments_and_dry_points(self):
        for gap in (0, 1, 8, 9, 17, 31, 54):
            for left, right in itertools.product((True, False), repeat=2):
                with self.subTest(gap=gap, left=left, right=right):
                    rows = [row(1000, 24, left), row(1000 + gap, -21, right)]
                    moves = plan(rows, [], 1000, 2000)
                    self.assertEqual([m[-1] for m in moves], [0, 0])
        for hidden in (965, 1025):
            self.assertEqual(plan([row(1000, 30)], [], 1000, 2000, [hidden])[0][-1], 0)
        for edge in (8, 35, 91, 1910, 1999):
            self.assertEqual(plan([row(edge, 30)], [], 1000, 2000)[0][-1], 0)

    def test_order_and_monotone_correspondence_with_gaps(self):
        rng = np.random.default_rng(731)
        for _ in range(150):
            times = np.cumsum(rng.integers(10, 190, size=12)) + 200
            offsets = rng.integers(-40, 41, size=len(times))
            rows = [
                row(int(t), int(d), i % 3 != 0)
                for i, (t, d) in enumerate(zip(times, offsets, strict=True))
            ]
            refs = sorted(int(v) for v in (times - offsets)[::2])
            proposals = plan(rows, refs, 1000, 3000, require_match=True)
            assigned = []
            destinations = []
            for item, (match, _, delta) in zip(rows, proposals, strict=True):
                if not int(item["editable"]) or match is None:
                    self.assertEqual(delta, 0)
                if match is not None:
                    self.assertIn(match, refs)
                    assigned.append(match)
                destinations.append(item["sample"] + delta)
            for sequence in (assigned, destinations):
                self.assertTrue(all(a < b for a, b in itertools.pairwise(sequence)))
        missing = plan([row(1000, 33)], [], 1000, 2000, require_match=True)
        self.assertEqual(missing[0][-1], 0)

    def test_raw_unison_survives_local_pocket(self):
        times = list(range(1000, 6000, 1000))
        rows = [row(t) for t in times]
        self.assertEqual(
            plan(rows, [980, 1980, 2980, 3980, 5000], 1000, 6500)[-1][-1], 0
        )
        rows = [row(t, 20 if t < 5000 else 0) for t in times]
        self.assertEqual(plan(rows, [], 1000, 6500)[-1][-1], 0)

    def test_unstable_and_reassigned_reference(self):
        # One millisecond of jitter around an equidistant pair must not
        # flip an audible automatic correction from earlier to later.
        for refs in ([950, 1050], [949, 1050], [950, 1051]):
            with self.subTest(refs=refs):
                self.assertEqual(plan([row(1000)], refs, 1000, 2000)[0][-1], 0)
        result = plan([row(1000), row(1060)], [940, 1000], 1000, 2000)
        self.assertEqual(result[0][-1], 0)

    def test_linked_mics_keep_relative_arrival(self):
        rate = 24000
        dry = np.zeros((2 * rate, 2))
        dry[rate, 0] = 0.72
        dry[rate + 81, 1] = -0.38
        for d in (-420, 420):
            edits = [[20000, d, 600, "linear_sum"], [29000, 0, 600, "linear_sum"]]
            wet = render_performance(dry, edits)
            self.assertEqual(
                np.argmax(abs(wet), axis=0).tolist(), [rate + d, rate + d + 81]
            )
            intent = {"source": rate, "destination": rate + d}
            self.assertEqual(verify_move(dry, wet, edits, intent=intent), 0)
            wet[:, 1] = dry[:, 1]
            with self.assertRaisesRegex(ValueError, "Changed samples"):
                verify_move(dry, wet, edits, intent=intent)

    def test_new_clipping_cannot_pass(self):
        x = np.full((48000, 2), 0.94)
        edits = [[12000, 100, 600, "power"], [35000, 0, 600, "power"]]
        with self.assertRaisesRegex(ValueError, "Fade overload"):
            render_performance(x, edits)
        # Model an independent renderer passing the same overloaded samples.
        z = x.copy()
        for frame, _, length, _ in edits:
            start, width = int(frame), int(length)
            f = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, width))
            z[start : start + width] /= np.hypot(f, 1 - f)[:, None]
        self.assertGreater(abs(z).max(), 1)
        report = check_joins(x, z, edits, 24000, 120, np.array([24000]), {}, "drums")
        self.assertIn("peak", report["warnings"])
        self.assertNotEqual(report["status"], "PASS")

    def test_automatic_preview_keeps_second_attack_dry(self):
        rate = 24000
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        x = np.random.default_rng(1).normal(0, 0.005, (2 * rate, 1))
        first, second = 24000, 25320
        x[[first, second]] = 0.7
        rows = [row(first, 14), row(second, 0, False)]
        chosen, protected = plan(rows, [], rate, len(x))
        self.assertEqual(protected[-1], 0)
        if chosen[-1] == 0:
            return
        ms = chosen[-1] * 1000 / rate
        audio_io.write(root / "a.wav", x, rate, subtype="FLOAT")
        cfg = {
            "aligned": True,
            "project": "audit",
            "bpm": 120,
            "song": "Synthetic",
            "sources": [{"file": "a.wav", "name": "a.wav"}],
            "matrix": [[1]],
            "sections": [
                {
                    "first": 1,
                    "last": 1,
                    "beat": 3,
                    "sample": first,
                    "variants": [{"ms": ms}],
                    "ms": ms,
                }
            ],
        }
        path = root / "config.json"
        path.write_text(json.dumps(cfg))
        quality = {}
        result = prepare(path, root / "review", quality_out=quality, automatic=True)
        if quality["1"]["B"]["status"] == "PASS":
            edits = result["sections"]["1"]["versions"]["B"]
            rendered = render_performance(x, edits)
            self.assertEqual(
                np.flatnonzero(abs(rendered[:, 0]) > 0.5).tolist(),
                [first + edits[0][1], second],
            )


if __name__ == "__main__":
    unittest.main()
