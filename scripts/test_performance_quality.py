"""Independent failure cases for every instrument and uncertainty in the evidence."""

import json
import unittest
from unittest.mock import patch

import numpy as np

from core.audio import render
from delivery import render_performance
from performance_quality import check_joins, verify_move
from test_phase_windows import fixture


class PerformanceQuality(unittest.TestCase):
    def test_large_windows_keep_serial_evidence_and_warning_order(self):
        rate = 48000
        stereo, edits = fixture(rate)
        x = np.column_stack((stereo, -stereo, np.zeros(len(stereo))))
        y = render(x, edits)
        for name in ("drums", "guitar", "bass"):

            def check(workers, name=name):
                with patch("performance_quality.os.cpu_count", return_value=workers):
                    return check_joins(
                        x, y, edits, rate, 120, np.array([rate // 2]), {}, name
                    )

            expected = check(1)
            self.assertTrue(expected["phase"]["weak"])
            self.assertTrue(expected["phase"]["flags"])
            self.assertTrue(expected["decay"]["flags"])
            self.assertEqual(expected, check(8))

    def test_structural_corruption_is_never_advisory(self):
        rng = np.random.default_rng(199)
        for channels in (1, 2, 9):
            x = rng.uniform(-0.25, 0.25, size=(2000, channels))
            x[4] = -0.0
            for curve in ("linear_sum", "half", "power"):
                edits = [[263, -91, 127, curve], [1081, 0, 71, curve]]
                z = render(x, edits)
                intent = {"source": 3700, "destination": 3609}
                self.assertEqual(verify_move(x, z, edits, start=3000, intent=intent), 0)
                for where in (4, 263, 385, 716, 1081, 1141, 1800):
                    broken = z.copy()
                    broken[where, -1] *= -1
                    with self.assertRaises(ValueError):
                        verify_move(x, broken, edits)
                with self.assertRaises(ValueError):
                    verify_move(x, z[:, :-1], edits)
                with self.assertRaises(ValueError):
                    verify_move(x, z, edits, intent={"source": 700, "destination": 610})
                with self.assertRaises(ValueError):
                    verify_move(x, z, edits, intent={"source": 299, "destination": 208})
                with self.assertRaises(ValueError):
                    verify_move(x, z, edits[:1])
                z[501] = np.nan
                with self.assertRaises(ValueError):
                    verify_move(x, z, edits)

    def test_repeated_marker_does_not_pass_by_matching_a_dry_sample(self):
        x = np.zeros((2000, 2))
        edits = [[250, 140, 40, "linear_sum"], [1040, 0, 40, "linear_sum"]]
        with self.assertRaisesRegex(ValueError, "exactly once"):
            verify_move(
                x, render(x, edits), edits, intent={"source": 170, "destination": 310}
            )

    def test_measurement_limit_is_visible(self):
        x = np.zeros((24000, 1))
        edits = [[150, -5, 120, "power"], [10000, 0, 120, "half"]]
        for name in ("drums", "guitar", "bass"):

            def report(e, name=name):
                return check_joins(
                    x, render(x, e), e, 24000, 120, np.array([]), {}, name
                )

            self.assertEqual(report([])["status"], "N/A")
            result = report(edits)
            self.assertEqual(result["integrity"], "PASS")
            self.assertEqual(result["phase"]["status"], "N/A")
            self.assertEqual(result["decay"]["incomplete"], 1)
            self.assertGreater(result["decay"]["weak"], 0)
            self.assertEqual(result["status"], "UNKNOWN")
            json.dumps(result, allow_nan=False)

    def test_measurements_stay_separate_from_sample_integrity(self):
        x, edits = fixture(48000)
        for inst in ("drums", "guitar", "bass"):
            q = check_joins(
                x, render(x, edits), edits, 48000, 120, np.array([24000]), {}, inst
            )
            self.assertEqual(q["integrity"], "PASS")
            self.assertEqual(q["status"], "REVIEW")
            self.assertIn("phase", q["warnings"])
            self.assertLessEqual(q["phase"]["worst"]["change_db"], -3)
            self.assertIn("decay", q["warnings"])
            json.dumps(q, allow_nan=False)

    def test_float_above_full_scale_is_unchanged_and_new_peaks_are_disclosed(self):
        x = np.full((24000, 1), 0.85)
        x[1, 0] = 1.25
        edits = [[6000, -55, 200, "power"], [15000, 0, 300, "linear_sum"]]
        z = render_performance(x, edits)
        self.assertEqual(z[1, 0], x[1, 0])
        q = check_joins(x, z, edits, 24000, 120, np.array([]), {}, "guitar")
        self.assertGreater(q["newFullScale"], 0)
        self.assertIn("peak", q["warnings"])
        self.assertEqual(q["status"], "REVIEW")
