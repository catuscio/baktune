"""Blind, event-level inspection. No accounts or personal recordings required."""

import json
import unittest

from agent_gate import sha
from decision_audio import anchors, preview, source_hash
from decision_bench import check_audit, decision_result
from decision_controls import control, observe
from decision_inspect import PAGE, query, respond
from decision_score import fingerprint, score, validate


def setup():
    data = {
        "k1": 225,
        "k2": 516,
        "k3": 775,
        "r1": 504,
        "g1": 250,
        "g2": 500,
        "g3": 750,
        "d1": -4,
        "d2": -1,
    }
    sheet = {
        "lanes": {
            "kick": [["k1", 67, "g1"], ["k2", 100, "g2"], ["k3", 89, "g3"]],
            "right": [["r1", 59, "g2"]],
        },
        "start": 0,
        "frames": 48000,
        "tails": [[14400, "d1", "d2"]],
    }
    task = {
        "question": "What is going on in the middle?",
        "events": ["k1", "k2", "k3"],
        "rate": 48000,
        "readings": data,
        "findings": ["late", "same"],
        "references": ["kick", "click"],
        "tests": ["timing", "level"],
        "pairs": {"limit": 5, "db": ["d1", "d2"], "tolerance": 0.1},
        "inspect": sheet,
    }
    key = {
        "accept": [["late", "consistent", "timing"]],
        "reference": "click",
        "actions": ["move"],
        "protected": [0, 2],
        "bounds": [[1, 1, -17, -15]],
        "history_ms": None,
        "contrasts": [["k2", "g2", 0.1]],
        "aliases": {"r1": "k2"},
        "routes": [[["k2", "r1"]]],
    }
    case = {
        "task": task,
        "first": "base",
        "input": fingerprint(task),
        "unit": "one",
        "key": key,
        "source": "history",
        "audio": None,
    }
    reply = {
        "finding": "late",
        "basis": "consistent",
        "test": "timing",
        "reference": "click",
        "action": "move",
        "moves": [{"id": "k2", "ms": -16}],
        "evidence": [{"left": "k2", "right": "g2", "delta": 16}],
    }
    return case, reply


def args(*lanes):
    return {"lanes": list(lanes), "from_ms": 0, "to_ms": 1000, "offset": 0}


def call(case, name, params, visible=None):
    task = case["task"]
    return respond(
        task["inspect"], task["readings"], task["rate"], name, params, visible or set()
    )


def trace(case, reply, lanes=("kick",), tool="measure"):
    params = args(*lanes)
    result = call(case, tool, params)[0]
    return json.dumps(
        {
            "calls": [{"tool": tool, "args": params, "result": fingerprint(result)}],
            "reply": json.dumps(reply),
        }
    )


class Search(unittest.TestCase):
    def test_distinct_traces_bind_the_same_linked_audio(self):
        case, reply = setup()
        _, _, pcm, spec = control(16)
        task = case["task"]
        close, far, _ = observe(pcm, spec["rate"])
        self.assertEqual((close, far), (516, 520))
        task["readings"].update(k2=close, r1=far)
        task["inspect"]["tails"] = []
        task["pairs"]["db"] = []
        del task["readings"]["d1"], task["readings"]["d2"]
        case.update(input=fingerprint(task), audio=source_hash(pcm, spec))
        raw = trace(case, reply, ("kick", "right"))
        other = trace(case, reply, ("kick", "right"), "phrase")
        previous, current = (preview(case, s, pcm, spec)[0] for s in (raw, other))
        self.assertEqual(previous["status"], "pass")
        self.assertEqual(previous["report"], current["report"])
        self.assertNotEqual(previous["binding"], current["binding"])
        changed = {"answer": other, "audit": previous}
        with self.assertRaisesRegex(ValueError, "unrelated"):
            check_audit(case, changed, score(case, other))

    def test_no_combining_incomplete_routes(self):
        case, reply = setup()
        case["key"]["contrasts"].append(["k2", "k1", 0.1])
        case["key"]["routes"][0].append(["k2", "k3"])
        reply["evidence"].append({"left": "k3", "right": "k2", "delta": 259})
        result = score(case, trace(case, reply, ("kick", "right")))
        self.assertEqual(result["supported"], 1)
        self.assertFalse(result["diagnosis"])
        reply["evidence"].append({"left": "k2", "right": "r1", "delta": 12})
        self.assertTrue(score(case, trace(case, reply, ("kick", "right")))["diagnosis"])

    def test_file_clock_and_clip_guards_are_distinct(self):
        case, _ = setup()
        task = case["task"]
        task["inspect"]["start"] = 4800
        marks = anchors(task, {"zero": 0, "rate": 48000, "fixed": [800]}, [0, -768, 0])
        self.assertEqual(marks, [(800, 0), (6000, 0), (19968, -768), (32400, 0)])

    def test_unfiltered_coincidence_is_an_observation_in_both_views(self):
        case, _ = setup()
        windows = args("kick", "right", "tails")
        a, sa = call(case, "measure", windows)
        b, sb = call(case, "phrase", windows)
        self.assertEqual(sa, sb)
        self.assertEqual(sb, set(case["task"]["readings"]))
        self.assertEqual(b["near"], [["k2", "r1", 12]])
        self.assertEqual(b["lanes"]["kick"][1][-3:], [16, 291, 259])
        self.assertEqual(b["lanes"]["tails"][0][-1], -3)
        self.assertNotIn("near", a)
        self.assertNotIn("protected", str(b))
        self.assertNotIn("aliases", str(b))

    def test_only_selected_window_and_page_are_visible(self):
        case, _ = setup()
        params = args("kick")
        params.update(from_ms=515, to_ms=775)
        out, seen = call(case, "phrase", params)
        self.assertEqual(seen, {"k2", "g2"})
        self.assertEqual(out["lanes"]["kick"][0][-2:], [None, None])
        sheet = {"lanes": {"close": [[f"k{i}", 100, "g"] for i in range(55)]}}
        v = {f"k{i}": i * 10 for i in range(55)} | {"g": 500}
        out, ids = query(sheet, v, 48000, "measure", args("close"), set())
        self.assertEqual(out["next"], PAGE)
        second, more = query(
            sheet, v, 48000, "measure", args("close") | {"offset": PAGE}, set()
        )
        self.assertIsNone(second["next"])
        self.assertEqual(ids & more, {"g"})
        self.assertEqual(ids | more, set(v))

    def test_planner_never_supplies_hidden_positions(self):
        case, reply = setup()
        request = {"fixed": ["k1", "k3"], "moves": reply["moves"]}
        self.assertIn("error", call(case, "try_move", request, {"k2"})[0])
        out, seen = call(case, "try_move", request, {"k1", "k2", "k3"})
        self.assertFalse(seen)
        self.assertEqual(out["gaps"], [["k1", "k2", 291, 275], ["k2", "k3", 259, 275]])
        self.assertEqual(out["shared_cuts"], 2)
        request["moves"][0]["ms"] = -280
        self.assertIsNone(
            call(case, "try_move", request, {"k1", "k2", "k3"})[0]["shared_cuts"]
        )

    def test_provenance_and_cost(self):
        case, reply = setup()
        raw = trace(case, reply)
        self.assertTrue(score(case, raw)["diagnosis"])
        self.assertFalse(score(case, trace(case, reply, ("right",)))["valid"])
        self.assertFalse(score(case, trace(case, reply, ("absent",)))["valid"])
        record = json.loads(raw)
        record["calls"][0]["result"] = sha(b"changed")
        with self.assertRaisesRegex(ValueError, "drift"):
            score(case, json.dumps(record))
        with self.assertRaisesRegex(ValueError, "cost"):
            decision_result(case, {"answer": raw, "calls": 2, "errors": 0})
        record["calls"] = []
        self.assertFalse(score(case, json.dumps(record))["valid"])

    def test_note_does_not_change_score_or_supply_missing_evidence(self):
        case, reply = setup()
        expected = score(case, trace(case, reply))
        reply["note"] = "Compare the kick with the nearby hits."
        self.assertEqual(expected, score(case, trace(case, reply)))
        reply["evidence"] = []
        self.assertFalse(score(case, trace(case, reply))["diagnosis"])
        for value in (None, False, [], "  ", "a" * 1201):
            reply["note"] = value
            self.assertFalse(score(case, trace(case, reply))["valid"])

    def test_alias_requires_observation_and_cannot_double_move(self):
        case, reply = setup()
        reply["moves"] = [{"id": "r1", "ms": -16}]
        reply["evidence"] = [{"left": "r1", "right": "k2", "delta": -12}]
        result = score(case, trace(case, reply, ("kick", "right")))
        self.assertTrue(result["diagnosis"] and result["design"])
        self.assertFalse(score(case, trace(case, reply))["valid"])
        reply["moves"].append({"id": "k2", "ms": -16})
        rejected = score(case, trace(case, reply, ("kick", "right")))
        self.assertTrue(rejected["diagnosis"])
        self.assertFalse(rejected["design"] or rejected["protected"])
        self.assertIsNone(rejected["history"])

    def test_prevent_relaxed_keys_and_wrong_units(self):
        for change in (
            {"routes": [[["d1", "g2"]]]},
            {"routes": [[["g2", "k2"]]]},
            {"aliases": {"g1": "k1"}},
            {"aliases": {"r1": "k1"}},
        ):
            case, _ = setup()
            case["key"].update(change)
            with self.assertRaises(ValueError):
                validate(case)
        case, reply = setup()
        reply["evidence"].append({"left": "d1", "right": "g2", "delta": -504})
        self.assertFalse(
            score(case, trace(case, reply, ("kick", "tails")))["diagnosis"]
        )
