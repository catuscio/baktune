"""Dry-run the real renderer and inject independent audio defects."""

import unittest
from unittest.mock import patch

import numpy as np
from decision_audio import UNIT, confirm, cuts, flags, preview, render, source_hash
from decision_bench import check_audit
from decision_controls import control
from decision_score import score
from test_decision_score import update


class Audio(unittest.TestCase):
    def test_signed_moves_at_different_rates(self):
        for shift, rate in ((-68, 48000), (17, 44100), (-26, 96000)):
            case, raw, pcm, spec = control(shift, rate=rate)
            with self.subTest(shift=shift, rate=rate):
                original = pcm.copy()
                audit, report = preview(case, raw, pcm, spec)
                self.assertTrue(report["group"]["map_match"])
                self.assertEqual(report["group"]["fades"], 2)
                self.assertTrue(np.array_equal(original, pcm))
                self.assertEqual(audit["status"], "pass")
                row = {"answer": raw, "audit": audit}
                self.assertEqual(check_audit(case, row, score(case, raw)), "pass")
                row["answer"] = raw + " "
                with self.assertRaisesRegex(ValueError, "unrelated"):
                    check_audit(case, row, score(case, raw))

    def test_inaudible_ratios_and_real_warnings(self):
        _, report = preview(*control(-68))
        edge = report["edges"]["seams"][0]
        self.assertEqual(flags(edge), [])
        edge["reference_dbfs"]["low"] = {"group": -44, "channels": [-48, -44]}
        edge["fade_db"]["low"] = -8
        edge["relative_pair_db"]["low"] = {"0-1": -7}
        edge["tom_windows"]["0"]["12"].update(reference_dbfs=-43, min_db=-5)
        edge["click_mics"] = [1]
        self.assertEqual(flags(edge), ["edge", "band", "pair", "tail"])
        edge["fade_fullscale"] = 1
        with self.assertRaisesRegex(ValueError, "rail"):
            flags(edge)

    def test_corruption_and_fade_tolerance(self):
        args = control(16)
        for problem in (
            "drift",
            "polarity",
            "outside",
            "fade_two",
            "fade_one",
            "clipping",
        ):

            def broken(x, edits, defect=problem):
                y = render(x, edits)
                if defect == "drift":
                    y[:, 0] = np.roll(y[:, 0], 1)
                if defect == "polarity":
                    y[:, 1] *= -1
                if defect == "outside":
                    y[0, 0] += 1 / UNIT
                if defect.startswith("fade"):
                    y[edits[0][0] + 8, 1] += (1 if defect == "fade_one" else 2) / UNIT
                if defect == "clipping":
                    y[0, 0] = 1
                return y

            with self.subTest(problem=problem), patch("decision_audio.render", broken):
                if problem == "fade_one":
                    self.assertEqual(preview(*args)[0]["status"], "pass")
                else:
                    with self.assertRaisesRegex(ValueError, "PCM mismatch|overload"):
                        preview(*args)

    def test_guards_and_misplaced_audio(self):
        case, raw, pcm, spec = control(15)
        with self.assertRaisesRegex(ValueError, "wrong dry source"):
            preview(case, raw, pcm[:, ::-1], spec)
        with self.assertRaisesRegex(ValueError, "ineligible"):
            preview(case, update(raw, moves_ms=[1, -15, 0]), pcm, spec)
        spec["fixed"] = [round(0.497 * 48000)]
        case["audio"] = source_hash(pcm, spec)
        audit, _ = preview(case, raw, pcm, spec)
        self.assertEqual(audit["status"], "refused")
        self.assertIsNone(cuts(48000, 48000, [(3500, 400)]))
        with self.assertRaisesRegex(ValueError, "unverified attack"):
            confirm(pcm, pcm, [(24000, -150)], [], 48000)


if __name__ == "__main__":
    unittest.main()
