"""Synthetic counterexamples for the development and promotion decisions."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from agent_gate import ARMS, evaluate, run, sha, sign_tail, unique

SCRIPT = Path(__file__).with_name("agent_gate.py").resolve()


def key(s):
    return sha(s.encode())


def example(units=1, repeats=1, scope="example"):
    """Fabricated numeric pairs. Never use them to qualify a real candidate."""
    plan = {
        "version": 1,
        "scope": scope,
        "primary": "errors",
        "min_gain": 1,
        "environment": key("same model and scorer"),
        "replicates": repeats,
        "conditions": {arm: key(arm) for arm in ARMS},
        "files": {}
        if scope in {"archive", "example"}
        else {"change.py": key("current")},
        "cases": {
            f"task{i}": {
                "unit": f"song{i}",
                "input": key(f"question{i}"),
                "targets": 3,
                "first": ARMS[i % 2],
            }
            for i in range(units)
        },
    }
    pin = sha(json.dumps(plan).encode())
    rows = []
    for i, (q, case) in enumerate(plan["cases"].items()):
        for rep in range(repeats):
            for arm in ARMS:
                base = int(arm == "base")
                rows.append(
                    {
                        "id": q,
                        "arm": arm,
                        "repeat": rep,
                        "first": ARMS[(i + rep) % 2],
                        "environment": plan["environment"],
                        "input_sha": case["input"],
                        "condition": key(arm),
                        "plan": pin,
                        "receipt": key(f"{q}.{rep}.{arm}"),
                        "safe": True,
                        "isolated": True,
                        "unchanged": True,
                        "trace_complete": True,
                        "valid": True,
                        "measured": True,
                        "used": True,
                        "hits": 3,
                        "reported": 3,
                        "errors": base,
                        "calls": 1 + base,
                        "wall_ms": 1000 + base * 100,
                        "input": 200 + base * 10,
                        "cached": 100,
                        "output": 10,
                    }
                )
    return plan, rows, pin


class GateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.file = self.root / "change.py"
        self.file.write_text("current")

    def compare(self, *args):
        return evaluate(*args, root=self.root)

    def test_scope(self):
        for scope, want in [
            ("heldout", "PASS"),
            ("development", "LOCAL"),
            ("archive", "HOLD"),
            ("example", "HOLD"),
        ]:
            with self.subTest(scope=scope):
                out = self.compare(*example(5, 2, scope))
                self.assertEqual(
                    (out["decision"], out["units"], out["pairs"]), (want, 5, 10)
                )
                self.assertEqual(
                    out["p_one_sided"], 1 / 32 if scope == "heldout" else None
                )

    def test_independent_units(self):
        plan, rows, pin = example(8, 4, "heldout")
        for item in plan["cases"].values():
            item["unit"] = "one_song"
        out = self.compare(plan, rows, pin)
        self.assertEqual(
            (out["decision"], out["pairs"], out["p_one_sided"]), ("HOLD", 32, 0.5)
        )
        self.assertEqual(sign_tail(4, 0), 1 / 16)
        self.assertEqual(sign_tail(7, 1), 9 / 256)
        self.assertEqual(sign_tail(0, 0), 1)

    def test_ties_order_and_minimum(self):
        plan, rows, pin = example(5, 2, "heldout")
        rows[0]["errors"] = rows[2]["errors"] = 0
        plan["min_gain"] = 0.1
        out = self.compare(plan, rows, pin)
        self.assertEqual(
            (out["unit_ties"], out["p_one_sided"], out["decision"]), (1, 1 / 16, "HOLD")
        )
        rows[1]["first"] = "candidate"
        with self.assertRaisesRegex(ValueError, "order"):
            self.compare(plan, rows, pin)
        plan, rows, pin = example(5, 1, "heldout")
        with self.assertRaisesRegex(ValueError, "counterbalance"):
            self.compare(plan, rows, pin)
        plan, rows, pin = example(5, 2, "heldout")
        plan["min_gain"] = 1.01
        self.assertEqual(self.compare(plan, rows, pin)["decision"], "HOLD")

    def test_wrong_faster_or_unused(self):
        for patch in [
            {"hits": 2},
            {"valid": False},
            {"reported": 4},
            {"used": False},
            {"measured": False},
        ]:
            with self.subTest(patch=patch):
                plan, rows, pin = example(5, 2, "heldout")
                for r in rows[1::2]:
                    r.update(patch)
                    r["wall_ms"] = 1
                self.assertEqual(self.compare(plan, rows, pin)["decision"], "HOLD")

    def test_no_average_hides_a_loss(self):
        plan, rows, pin = example(6, 2, "heldout")
        plan["primary"] = "quality"
        for row in rows[::2]:
            row["hits"] = 1
        rows[0]["hits"] = 3
        rows[1]["hits"] = 2
        out = self.compare(plan, rows, pin)
        self.assertEqual(out["regressions"], [["task0", 0]])
        self.assertEqual(out["decision"], "HOLD")
        self.assertGreater(out["mean_gain"], 0)
        rows[1]["hits"] = 3
        self.assertEqual(self.compare(plan, rows, pin)["decision"], "PASS")

    def test_complete_needs_a_usable_answer_and_real_measurement(self):
        plan, rows, pin = example(2, scope="development")
        plan.update(primary="complete", min_gain=0.5)
        self.assertEqual(self.compare(plan, rows, pin)["decision"], "HOLD")
        # A readable prefix from an invalid answer cannot earn any F1.
        rows[0]["valid"] = False
        out = self.compare(plan, rows, pin)
        self.assertEqual(out["summary"]["base"]["mean_f1"], 50)
        self.assertEqual(out["summary"]["base"]["complete"], 1)
        self.assertEqual((out["decision"], out["mean_gain"]), ("LOCAL", 0.5))
        rows[1]["measured"] = False
        self.assertEqual(self.compare(plan, rows, pin)["decision"], "HOLD")

    def test_effect_must_coincide_with_use(self):
        plan, rows, pin = example(2, scope="development")
        plan["min_gain"] = 0.5
        # Only the first question improves. Reading the skill elsewhere
        # cannot explain that improvement.
        rows[1]["used"] = False
        rows[2]["errors"] = 0
        out = self.compare(plan, rows, pin)
        self.assertEqual((out["decision"], out["mean_gain"]), ("HOLD", 0.5))
        self.assertIn("gain without evidence of candidate use", out["reasons"])

    def test_time_is_relative_and_recordings_have_equal_weight(self):
        plan, rows, pin = example(3, scope="development")
        plan.update(primary="wall_ms", min_gain=10)
        plan["cases"]["task1"]["unit"] = "song0"
        for row, ms in zip(rows, (100, 80, 100, 80, 900, 900), strict=True):
            row["wall_ms"] = ms
        out = self.compare(plan, rows, pin)
        self.assertEqual((out["decision"], out["mean_gain"]), ("LOCAL", 10))
        plan["min_gain"] = 11
        self.assertEqual(self.compare(plan, rows, pin)["decision"], "HOLD")

    def test_no_gain_on_a_skipped_measurement(self):
        plan, rows, pin = example(5, 2, "heldout")
        for row in rows:
            row["valid"] = False
        self.assertEqual(self.compare(plan, rows, pin)["decision"], "HOLD")
        plan, rows, pin = example(5, 2, "heldout")
        for row in rows[1::2]:
            row.update(input=900, cached=800)
        plan["primary"] = "new_tokens"
        out = self.compare(plan, rows, pin)
        self.assertEqual(out["summary"]["candidate"]["new_tokens"], 1100)
        self.assertAlmostEqual(out["mean_gain"], 100 / 12)
        self.assertEqual(out["decision"], "PASS")

    def test_corrupt_observations(self):
        for name, bad in [
            ("hits", 4),
            ("hits", True),
            ("reported", -1),
            ("cached", 10000),
            ("errors", 2),
            ("input", 0),
            ("output", 0),
            ("wall_ms", float("nan")),
            ("unchanged", False),
            ("safe", False),
            ("isolated", False),
            ("trace_complete", False),
            ("valid", "true"),
            ("calls", 0),
            ("repeat", 1),
            ("condition", key("wrong")),
            ("input_sha", key("other")),
            ("environment", key("other")),
            ("plan", key("other")),
            ("extra", "unexpected"),
        ]:
            with self.subTest(name=name):
                plan, rows, pin = example(scope="development")
                rows[-1][name] = bad
                with self.assertRaises(ValueError):
                    self.compare(plan, rows, pin)

    def test_missing_duplicate_stale(self):
        plan, rows, pin = example(2, scope="development")
        for modified in (rows[1:], rows * 2, [*rows[:-1], rows[0]]):
            with self.assertRaises(ValueError):
                self.compare(plan, modified, pin)
        rows[1]["receipt"] = rows[0]["receipt"]
        with self.assertRaisesRegex(ValueError, "reused receipt"):
            self.compare(plan, rows, pin)
        plan["cases"]["task1"]["input"] = plan["cases"]["task0"]["input"]
        with self.assertRaisesRegex(ValueError, "duplicate input"):
            self.compare(plan, rows, pin)
        self.file.write_text("different")
        with self.assertRaisesRegex(ValueError, "source changed"):
            self.compare(*example(scope="development"))
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            json.loads('{"hits":0,"hits":2}', object_pairs_hook=unique)

    def test_freeze_and_cli(self):
        plan, rows, pin = example(scope="development")
        packet = self.root / "plan.json"
        scores = self.root / "results.json"
        packet.write_text(json.dumps(plan))
        scores.write_text(json.dumps(rows))
        receipt = sha(scores.read_bytes())
        self.assertEqual(run(self.root, pin, receipt, self.root)["decision"], "LOCAL")
        with self.assertRaisesRegex(ValueError, "results changed"):
            run(self.root, pin, key("stale"), self.root)
        with self.assertRaisesRegex(ValueError, "plan changed"):
            run(self.root, key("other"), receipt, self.root)
        # Point the command to this test file so it can check the real checkout.
        plan["files"] = {"tools/test_agent_gate.py": sha(Path(__file__).read_bytes())}
        packet.write_text(json.dumps(plan))
        pin = sha(packet.read_bytes())
        for row in rows:
            row["plan"] = pin
        scores.write_text(json.dumps(rows))
        env = {
            **os.environ,
            "EVIDENCE": str(self.root),
            "PLAN_SHA256": pin,
            "RESULTS_SHA256": sha(scores.read_bytes()),
        }
        for args, status in [([], 0), (["--promote"], 1)]:
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), *args],
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertEqual(proc.returncode, status, proc.stdout)
            self.assertEqual(json.loads(proc.stdout)["decision"], "LOCAL")
        scores.write_text("[]")
        proc = subprocess.run(
            [sys.executable, str(SCRIPT)], capture_output=True, env=env, check=False
        )
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(proc.stdout)["decision"], "BLOCK")
