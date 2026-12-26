"""Keep the other linked seam intact when rescuing a severe null."""

import unittest
from unittest.mock import patch

import numpy as np

from adaptive_joins import refine
from delivery import render_performance
from test_adaptive_joins import HITS, RATE, TARGET, layout, pulse_train


class RepairSeam(unittest.TestCase):
    def test_single_seam_requires_no_new_risk_and_measurable_decay(self):
        x = pulse_train()
        original = layout()
        for side in range(2):
            trial = [[p + 10, d, w, "power"] for p, d, w, _ in original]
            decay = {
                "status": "REVIEW",
                "flags": 4,
                "worst": {"frame": original[side][0], "change_db": -9},
                "weak": 1,
                "incomplete": 0,
            }
            before = {
                "status": "REVIEW",
                "warnings": ["tail", "decay"],
                "phase": {"status": "PASS", "flags": 0},
                "decay": decay,
                "newFullScale": 0,
            }
            unknown = dict(before, status="UNKNOWN")
            fixed = dict(before, warnings=["decay"], decay=dict(decay, flags=2))
            for result in [
                fixed,
                unknown,
                dict(fixed, decay=dict(decay, flags=2, weak=2)),
                dict(fixed, decay=dict(decay, flags=2, incomplete=1)),
                dict(fixed, warnings=["attack", "decay"]),
                dict(fixed, newFullScale=1),
                dict(fixed, decay=decay),
            ]:
                with (
                    patch("adaptive_joins._placement", return_value=trial),
                    patch(
                        "adaptive_joins.check_joins",
                        side_effect=[before, unknown, result],
                    ),
                ):
                    chosen, y, review = refine(
                        x, original, RATE, HITS, "drums", TARGET, with_audio=True
                    )
                expected = layout()
                if result is fixed:
                    expected[side][0] += 10
                self.assertEqual(chosen, expected)
                self.assertIs(review, fixed if result is fixed else before)
                np.testing.assert_array_equal(y, render_performance(x, expected))
