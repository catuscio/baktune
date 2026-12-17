"""Negative controls for interpretation, displacement and promotion."""

import json
import tempfile
import unittest
from itertools import product
from pathlib import Path

from agent_gate import evaluate, sha
from decision_controls import control
from decision_score import (
    AXES,
    agreement,
    feasible,
    fingerprint,
    frame,
    score,
    validate,
)
from test_agent_gate import example


def update(raw, **edits):
    return json.dumps({**json.loads(raw), **edits})


class Answers(unittest.TestCase):
    def test_freeze_equivalent_cues_and_actions_before_running(self):
        case, raw, _, _ = control()
        case["task"]["references"].append("lead_pick")
        case["input"] = fingerprint(case["task"])
        alt = update(raw, reference="lead_pick", action="review")
        self.assertFalse(score(case, alt)["musical"])
        self.assertFalse(score(case, alt)["design"])
        case["key"].update(reference=["lead", "lead_pick"], actions=["keep", "review"])
        self.assertTrue(score(case, alt)["musical"])
        self.assertTrue(score(case, alt)["design"])
        self.assertFalse(score(case, update(raw, reference="grid"))["musical"])
        case["key"]["reference"] = []
        with self.assertRaisesRegex(ValueError, "unknown reference"):
            validate(case)

    def test_model_selects_the_supporting_measurements(self):
        case, raw, _, _ = control(14)
        case["task"]["pairs"] = {"limit": 4, "db": ["A_db", "B_db"], "tolerance": 0.05}
        case["input"] = fingerprint(case["task"])

        def pair(a, b, d):
            return {"left": a, "right": b, "delta": d}

        claims = [pair("B_far", "B", 4), pair("A", "B", -14), pair("B_db", "A_db", 0)]

        def probe(v):
            return score(case, update(raw, evidence=v))

        self.assertTrue(probe(claims)["diagnosis"])
        self.assertTrue(probe([*claims, pair("B", "lead", 14)])["diagnosis"])
        self.assertFalse(probe(claims[:2])["diagnosis"])
        self.assertTrue(probe([])["design"])
        for bad in [
            pair("B", "A", 14),
            pair("B", "B", 0),
            pair("A", "B_db", 518.062),
            pair("missing", "B", 1),
            pair("lead", "B", 14),
        ]:
            result = probe([*claims, bad])
            self.assertEqual(result["supported"], 3)
            self.assertEqual(result["evidence_errors"], 1)
            self.assertFalse(result["diagnosis"])
        self.assertFalse(probe(2 * claims)["valid"])
        case["key"]["contrasts"].append(["A", "B", 0.05])
        with self.assertRaisesRegex(ValueError, "reversed duplicate"):
            validate(case)

    def test_extra_context_is_not_a_historical_hold(self):
        terms = agreement([None, 0, 3], [20, 0, 144], 48000)
        self.assertEqual(
            (terms["holds"], terms["moves"], terms["false_moves"]), (1, 1, 0)
        )

    def test_integer_feasibility_matches_exhaustive_search(self):
        # At 1 kHz, one ms is one sample. Exhaust all shifts in a small box.
        starts = [0, 2, 4]
        for g1, g2, g3 in product(range(5), range(5), range(1, 8)):
            key = {
                "actions": ["move"],
                "protected": [0],
                "bounds": [
                    [1, 1, -2, 2],
                    [2, 2, -2, 2],
                    [0, 1, g1, g1 + 1],
                    [1, 2, g2, g2 + 1],
                    [0, 2, g3, g3],
                ],
            }
            expected = any(
                (a or b)
                and 0 < 2 + a < 4 + b
                and g1 <= 2 + a <= g1 + 1
                and g2 <= 2 + b - a <= g2 + 1
                and 4 + b == g3
                for a, b in product(range(-2, 3), repeat=2)
            )
            try:
                feasible(starts, 1000, key)
                actual = True
            except ValueError:
                actual = False
            self.assertEqual(actual, expected, (g1, g2, g3))

    def test_one_factor_and_reference_swap(self):
        for args in [
            {"shift": -68},
            {"shift": 14},
            {"lag": 11},
            {"gain": -9},
            {"anchor": "grid"},
            {},
        ]:
            case, raw, _, _ = control(**args)
            with self.subTest(args=args):
                self.assertTrue(all(score(case, raw)[m] for m in AXES))
                other = "lead" if args.get("anchor") == "grid" else "grid"
                self.assertFalse(score(case, update(raw, reference=other))["musical"])
        dry = control()
        grid = control(anchor="grid")
        self.assertTrue((dry[2] == grid[2]).all())
        self.assertFalse(score(grid[0], dry[1])["design"])
        self.assertFalse(score(dry[0], grid[1])["design"])
        with self.assertRaises(ValueError):
            control(gain=3, shift=7)

    def test_wrong_reason_or_number(self):
        case, raw, _, _ = control(14)
        for patch in [
            {"basis": "consistent"},
            {"test": "check_mic_lag"},
            {"finding": "level"},
            {"evidence": [-14, 4, 0]},
        ]:
            result = score(case, update(raw, **patch))
            self.assertFalse(result["diagnosis"])
            self.assertTrue(result["design"])
        self.assertTrue(score(case, update(raw, evidence=[14.05, 4, 0]))["diagnosis"])
        case["key"]["accept"].append(["arrival", "consistent", "check_mic_lag"])
        self.assertFalse(score(case, update(raw, finding="arrival"))["diagnosis"])
        case["key"]["accept"] = [["timing", "unresolved", "same_level_time_swap"]]
        self.assertTrue(score(case, update(raw, basis="consistent"))["overclaim"])
        self.assertTrue(score(case, raw)["overclaim"])

    def test_malformed_attempts(self):
        case, raw, _, _ = control(14)
        for text in [
            "",
            raw + "!",
            raw[:-1] + ',"action":"move"}',
            update(raw, moves_ms=[True, 1, 0]),
            update(raw, evidence=[14, 4, float("nan")]),
            update(raw, moves_ms=[0, 0, 0]),
            update(raw, evidence=[14, 4, 10**400]),
            update(raw, extra=True),
            update(raw, moves_ms=[0, -14]),
            update(raw, action="keep"),
            update(raw, test="guess"),
            update(raw, evidence=[14, 4]),
            "[" * 1500,
        ]:
            result = score(case, text)
            self.assertFalse(result["valid"])
            self.assertFalse(any(result[m] for m in AXES))

    def test_non_unique_solution_and_no_wild_guesses(self):
        case, raw, _, _ = control(14)
        case["source"] = "history"
        case["key"]["history_ms"] = [0, -14, 0]
        case["key"]["accept"][0][1] = "consistent"
        raw = update(raw, basis="consistent")
        for move in range(-40, 41):
            if not move:
                continue
            outcome = score(case, update(raw, moves_ms=[0, move, 0]))
            self.assertEqual(outcome["design"], -15 <= move <= -13)
            self.assertEqual(outcome["history"]["moved_error_ms"], abs(move + 14))
        for moves in [[0, 14, 0], [1, -14, 0], [0, 350, 0]]:
            self.assertFalse(score(case, update(raw, moves_ms=moves))["design"])
        self.assertFalse(
            score(case, update(raw, moves_ms=[0, -14, 0.021]))["protected"]
        )
        self.assertFalse(score(case, update(raw, moves_ms=[0, 350, 0]))["ordered"])
        deferred = score(case, update(raw, moves_ms=[], action="review"))
        self.assertIsNone(deferred["history"])
        self.assertFalse(deferred["design"])
        held = score(case, update(raw, moves_ms=[], action="keep"))
        self.assertFalse(held["design"])
        self.assertEqual((held["history"]["missed"], held["history"]["holds"]), (1, 2))
        self.assertEqual(agreement([0, 2, -3], [1, -96, -49], 48000)["reversed"], 1)
        self.assertEqual(frame(0.0625, 48000), 3)
        self.assertEqual(frame(-0.5, 44100), -22)

    def test_gap_constraints(self):
        case, raw, _, _ = control(14)
        key = case["key"]
        key["protected"] = [0]
        key["bounds"] = [[0, 1, 274, 276], [1, 2, 274, 276]]
        self.assertTrue(score(case, raw)["design"])
        self.assertFalse(score(case, update(raw, moves_ms=[0, -14, 2]))["design"])
        key["protected"] = []
        with self.assertRaisesRegex(ValueError, "unconstrained"):
            validate(case)
        key["protected"] = [0, 2]
        key["bounds"].append([0, 2, 554, 554])
        with self.assertRaisesRegex(ValueError, "contradictory"):
            validate(case)

    def test_bad_owner_data_does_not_become_model_error(self):
        case, _, _, _ = control(14)
        case["source"] = "history"
        with self.assertRaisesRegex(ValueError, "unproven"):
            score(case, "")
        case["key"]["accept"][0][1] = "consistent"
        case["task"]["key"] = "secret"
        case["input"] = fingerprint(case["task"])
        with self.assertRaisesRegex(ValueError, "unexpected"):
            validate(case)
        del case["task"]["key"]
        with self.assertRaisesRegex(ValueError, "drift"):
            validate(case)


def packet(n=5):
    # Synthetic gate witnesses only, including the accepted path for fresh data.
    plan, rows, pin = example(n, 2, "heldout")
    plan.update(version=2, primary="diagnosis", min_gain=10)
    case, raw, _, _ = control()
    raw = update(raw, basis="consistent")
    case["key"]["accept"][0][1] = "consistent"
    case["source"] = "fresh"
    case["audio"] = None
    for name, c in plan["cases"].items():
        task = {**case["task"], "question": case["task"]["question"] + name}
        c.pop("targets")
        c.update(
            {
                **case,
                "task": task,
                "input": fingerprint(task),
                "unit": c["unit"],
                "first": c["first"],
            }
        )
    pin = sha(json.dumps(plan).encode())
    for r in rows:
        for i in ("valid", "measured", "reported", "hits"):
            r.pop(i)
        r.update(
            plan=pin,
            input_sha=plan["cases"][r["id"]]["input"],
            audit=None,
            calls=0,
            errors=0,
            answer=raw if r["arm"] == "candidate" else update(raw, finding="arrival"),
        )
    return plan, rows, pin


class Decisions(unittest.TestCase):
    def test_duplicate_audio_cannot_inflate_power(self):
        plan, rows, pin = packet()
        for case in plan["cases"].values():
            case["audio"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "independent"):
            self.read(plan, rows, pin)

    def test_untested_move_never_qualifies(self):
        plan, rows, pin = packet()
        case = plan["cases"]["task0"]
        case["key"].update(actions=["move"], bounds=[[1, 1, -20, -5]])
        with self.assertRaisesRegex(ValueError, "dry excerpt"):
            self.read(plan, rows, pin)
        plan["scope"] = "development"
        for row in rows:
            if row["id"] == "task0":
                row["answer"] = update(
                    row["answer"], action="move", moves_ms=[0, -10, 0]
                )
        report = self.read(plan, rows, pin)
        self.assertEqual(report["decision"], "HOLD")
        self.assertEqual(report["summary"]["candidate"]["audio"]["untested"], 2)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / "change.py").write_text("current")

    def read(self, *args):
        return evaluate(*args, root=self.root)

    def test_strict_pairing_and_independent_evidence(self):
        plan, rows, pin = packet()
        result = self.read(plan, rows, pin)
        self.assertEqual((result["decision"], result["p_one_sided"]), ("PASS", 1 / 32))
        self.assertEqual(result["summary"]["base"]["diagnosis"], 0)
        self.assertEqual(result["summary"]["candidate"]["joint"], 10)
        self.assertEqual(result["summary"]["candidate"]["cost"]["new_tokens"], 1100)
        for c in plan["cases"].values():
            c["unit"] = "one_song"
        self.assertEqual(self.read(plan, rows, pin)["decision"], "HOLD")
        plan["cases"]["task0"]["source"] = "history"
        with self.assertRaisesRegex(ValueError, "development material"):
            self.read(plan, rows, pin)

    def test_cheaper_never_offsets_a_regression(self):
        plan, rows, pin = packet()
        plan["primary"] = "new_tokens"
        self.assertEqual(self.read(plan, rows, pin)["decision"], "HOLD")
        plan["min_gain"] = 8
        self.assertEqual(self.read(plan, rows, pin)["decision"], "PASS")
        raw = rows[1]["answer"]
        for response in [
            update(raw, basis="isolated"),
            update(raw, reference="grid"),
            "",
            update(raw, action="review"),
            update(raw, action="move", moves_ms=[10, 0, 0]),
        ]:
            rows[1]["answer"] = response
            event = self.read(plan, rows, pin)
            self.assertEqual(event["decision"], "HOLD")
            self.assertEqual(event["summary"]["candidate"]["cost"]["new_tokens"], 1100)
        rows[1].update(answer=raw, used=False)
        self.assertEqual(self.read(plan, rows, pin)["decision"], "HOLD")

    def test_missing_or_relabelled_evidence_blocks(self):
        for bad in [
            {"isolated": False},
            {"safe": False},
            {"unchanged": False},
            {"trace_complete": False},
            {"input_sha": "f" * 64},
            {"audit": {}},
            {"answer": None},
            {"valid": True},
        ]:
            plan, rows, pin = packet()
            rows[0].update(bad)
            with self.assertRaises(ValueError):
                self.read(plan, rows, pin)
        plan, rows, pin = packet()
        rows[0]["receipt"] = rows[1]["receipt"]
        with self.assertRaisesRegex(ValueError, "reused"):
            self.read(plan, rows, pin)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.read(plan, rows[1:], pin)


if __name__ == "__main__":
    unittest.main()
