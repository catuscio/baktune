"""Check paired owner-scored agent trials. No audio, network, or model access."""

import argparse
import hashlib
import json
import math
import os
import re
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
ARMS = ("base", "candidate")
HIGHER = ("quality", "complete")
OBJECTIVES = (*HIGHER, "errors", "calls", "new_tokens", "wall_ms")
COUNTS = ("hits", "reported", "errors", "calls", "input", "cached", "output", "wall_ms")
FLAGS = ("valid", "measured", "used", "isolated", "unchanged", "trace_complete", "safe")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON field")
    return obj


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def identifier(x):
    require(isinstance(x, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", x), "bad id")
    return x


def digest(x):
    require(isinstance(x, str) and re.fullmatch(r"[a-f0-9]{64}", x), "expected SHA-256")
    return x


def count(x, least=0):
    require(type(x) is int and x >= least, "invalid count")
    return x


def fields(obj, names):
    require(
        isinstance(obj, dict) and set(obj) == set(names), "unexpected or missing fields"
    )


def check_files(files, root: Path):
    require(isinstance(files, dict) and files, "missing candidate files")
    for name, expected in files.items():
        path = root / name
        require(
            name
            and not Path(name).is_absolute()
            and ".." not in Path(name).parts
            and path.resolve() == path
            and path.is_file()
            and path.suffix in {".py", ".md", ".yaml", ".toml", ".ts", ".js", ".rs"},
            "invalid candidate source",
        )
        require(sha(path.read_bytes()) == digest(expected), "candidate source changed")


def validate_plan(plan, root):
    fields(
        plan,
        (
            "version",
            "scope",
            "primary",
            "min_gain",
            "replicates",
            "environment",
            "conditions",
            "cases",
            "files",
        ),
    )
    version = count(plan["version"])
    require(version in (1, 2), "unsupported version")
    require(
        plan["scope"] in ("development", "heldout", "archive", "example"),
        "invalid scope",
    )
    if version == 2:
        from decision_score import AXES

        objectives = (*AXES, "new_tokens", "wall_ms")
    else:
        objectives = OBJECTIVES
    require(plan["primary"] in objectives, "unknown primary metric")
    gain = plan["min_gain"]
    require(
        type(gain) in (int, float) and math.isfinite(gain) and gain > 0,
        "specify a positive minimum gain",
    )
    digest(plan["environment"])
    fields(plan["conditions"], ARMS)
    require(
        len({digest(v) for v in plan["conditions"].values()}) == 2,
        "identical conditions",
    )
    rounds = count(plan["replicates"], 1)
    if plan["scope"] in ("development", "heldout"):
        check_files(plan["files"], root)
    else:
        require(plan["files"] == {}, "examples and archives do not validate a checkout")
    if plan["scope"] == "heldout":
        require(rounds % 2 == 0, "counterbalance held-out repetitions per case")
    cases = plan["cases"]
    require(isinstance(cases, dict) and cases, "empty plan")
    inputs = set()
    audio_units = {}
    for key, case in cases.items():
        identifier(key)
        if version == 1:
            fields(case, ("unit", "input", "targets", "first"))
            count(case["targets"], 1)
        else:
            from decision_score import validate

            validate(case)
            if case["audio"] is not None:
                unit = audio_units.setdefault(case["audio"], case["unit"])
                require(unit == case["unit"], "shared excerpt counted as independent")
            if plan["scope"] == "heldout":
                require(
                    case["source"] == "fresh", "development material in held-out test"
                )
                if "move" in case["key"]["actions"]:
                    require(case["audio"] is not None, "missing dry excerpt")
        identifier(case["unit"])
        require(case["first"] in ARMS, "invalid order")
        inputs.add(digest(case["input"]))
    require(len(inputs) == len(cases), "duplicate input, use replicates")


def check_row(row, plan, frozen):
    fixed = plan["version"] == 2
    counts = COUNTS[2:] if fixed else COUNTS
    flags = FLAGS[2:] if fixed else FLAGS
    fields(
        row,
        (
            "id",
            "repeat",
            "arm",
            "first",
            "plan",
            "input_sha",
            "condition",
            "environment",
            "receipt",
            *flags,
            *counts,
            *(("answer", "audit") if fixed else ()),
        ),
    )
    key = identifier(row["id"])
    arm = row["arm"]
    require(key in plan["cases"] and arm in ARMS, "unplanned run")
    case = plan["cases"][key]
    rep = count(row["repeat"])
    require(rep < plan["replicates"], "unplanned repetition")
    first = ARMS[(ARMS.index(case["first"]) + rep) % 2]
    require(row["first"] == first, "run order mismatch")
    require(
        row["plan"] == frozen
        and row["condition"] == plan["conditions"][arm]
        and row["input_sha"] == case["input"]
        and row["environment"] == plan["environment"],
        "plan, condition, input or environment mismatch",
    )
    for name in flags:
        require(type(row[name]) is bool, "expected boolean")
    for name in ("isolated", "unchanged", "trace_complete", "safe"):
        require(row[name], "missing or failed check: " + name)
    for name in counts:
        count(row[name])
    require(
        row["wall_ms"] and row["input"] and row["output"], "missing resource evidence"
    )
    require(
        row["cached"] <= row["input"] and row["errors"] <= row["calls"],
        "inconsistent costs",
    )
    if fixed:
        require(isinstance(row["answer"], str), "missing raw response")
    else:
        require(
            not row["measured"] or row["calls"] > row["errors"],
            "measurement without a successful call",
        )
        require(
            row["hits"] <= min(row["reported"], case["targets"]),
            "impossible match count",
        )
    return (key, rep, arm)


def project(row, targets):
    # The owner's scorer matches events once. An invalid response is always a miss.
    good = row["valid"] and row["measured"]
    score = (
        Fraction(200 * row["hits"], targets + row["reported"]) if good else Fraction()
    )
    return {
        "quality": score,
        "exact": int(score == 100),
        "complete": int(good),
        "used": int(row["used"]),
        "errors": row["errors"],
        "calls": row["calls"],
        "new_tokens": row["input"] - row["cached"] + row["output"],
        "wall_ms": row["wall_ms"],
    }


def sign_tail(wins: int, losses: int):
    """Exact one-sided paired sign test on independent units. Omit ties."""
    n = wins + losses
    return Fraction(sum(math.comb(n, k) for k in range(wins, n + 1)), 1 << n)


def evaluate(plan, rows, frozen, root=ROOT):
    validate_plan(plan, root)
    digest(frozen)
    require(
        isinstance(rows, list)
        and len(rows) == 2 * len(plan["cases"]) * plan["replicates"],
        "incomplete trial set",
    )
    results = {}
    seen = set()
    for row in rows:
        idx = check_row(row, plan, frozen)
        require(idx not in results, "duplicate run")
        receipt = digest(row["receipt"])
        require(receipt not in seen, "reused receipt")
        seen.add(receipt)
        case = plan["cases"][idx[0]]
        if plan["version"] == 2:
            from decision_bench import decision_result

            results[idx] = decision_result(case, row)
        else:
            results[idx] = project(row, case["targets"])

    if plan["version"] == 2:
        from decision_bench import compare

        return compare(plan, results)

    primary = plan["primary"]
    by_unit = defaultdict(list)
    losses = []
    no_measurement = []
    credited = set()
    for key, case in plan["cases"].items():
        for rep in range(plan["replicates"]):
            a, b = (results[key, rep, arm] for arm in ARMS)
            by_unit[case["unit"]].append((a, b))
            if (
                a["exact"] > b["exact"]
                or a["complete"] > b["complete"]
                or (primary != "quality" and b["quality"] < a["quality"])
            ):
                losses.append([key, rep])
            if not b["complete"]:
                no_measurement.append([key, rep])
            improvement = (
                b[primary] > a[primary]
                if primary in HIGHER
                else b[primary] < a[primary]
            )
            if improvement and b["used"] and b["complete"] and b["quality"]:
                credited.add(case["unit"])

    def means(pairs, side, name):
        return mean(Fraction(p[side][name]) for p in pairs)

    def delta(pairs, metric):
        a, b = (means(pairs, i, metric) for i in (0, 1))
        if metric in ("new_tokens", "wall_ms"):
            return 100 * (a - b) / a
        return b - a if metric in HIGHER else a - b

    effects = [delta(v, primary) for v in by_unit.values()]
    wins = sum(d > 0 for d in effects)
    defeats = sum(d < 0 for d in effects)
    gain = mean(effects)
    p = sign_tail(wins, defeats)
    reasons = []
    if losses:
        reasons.append("paired answer regression")
    if any(delta(v, "quality") < 0 for v in by_unit.values()):
        reasons.append("quality fell within a recording")
    if any(delta(v, "errors") < 0 for v in by_unit.values()):
        reasons.append("more tool errors within a recording")
    if primary not in HIGHER and no_measurement:
        reasons.append("incomplete answers cannot save work")
    if any(delta(v, primary) > 0 and key not in credited for key, v in by_unit.items()):
        reasons.append("gain without evidence of candidate use")
    if gain < Fraction(str(plan["min_gain"])):
        reasons.append("below declared gain")

    if reasons:
        decision = "HOLD"
    elif plan["scope"] == "heldout" and p <= Fraction(1, 20):
        decision = "PASS"
    elif plan["scope"] == "development":
        decision = "LOCAL"
        reasons.append("development evidence only")
    else:
        decision = "HOLD"
        reasons.append("insufficient independent held-out evidence")

    summary = {}
    for arm in ARMS:
        values = [v for (_, _, c), v in results.items() if c == arm]
        summary[arm] = {
            "mean_f1": float(mean(v["quality"] for v in values)),
            "median_ms": median(v["wall_ms"] for v in values),
            **{
                m: sum(v[m] for v in values)
                for m in ("exact", "complete", "used", "errors", "calls", "new_tokens")
            },
        }
    return {
        "decision": decision,
        "reasons": reasons,
        "scope": plan["scope"],
        "primary": primary,
        "pairs": len(rows) // 2,
        "units": len(effects),
        "mean_gain": float(gain),
        "unit_wins": wins,
        "unit_losses": defeats,
        "unit_ties": len(effects) - wins - defeats,
        "p_one_sided": float(p) if plan["scope"] == "heldout" else None,
        "regressions": losses,
        "incomplete": no_measurement,
        "summary": summary,
    }


def run(directory: Path, expected: str, results_sha: str, root=ROOT):
    raw = (directory / "plan.json").read_bytes()
    require(sha(raw) == digest(expected), "plan changed since freeze")
    plan = json.loads(raw, object_pairs_hook=unique)
    scores = (directory / "results.json").read_bytes()
    require(sha(scores) == digest(results_sha), "results changed after scoring")
    rows = json.loads(scores, object_pairs_hook=unique)
    return evaluate(plan, rows, expected, root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--promote", action="store_true", help="Require a new held-out study"
    )
    args = parser.parse_args()
    try:
        folder = os.environ.get("EVIDENCE")
        require(folder, "set EVIDENCE, PLAN_SHA256 and RESULTS_SHA256")
        result = run(
            Path(folder or ""),
            os.environ.get("PLAN_SHA256", ""),
            os.environ.get("RESULTS_SHA256", ""),
        )
    except (
        ValueError,
        KeyError,
        OverflowError,
        TypeError,
        OSError,
        RecursionError,
    ) as err:
        reason = (
            str(err) if type(err) is ValueError else "unreadable or invalid evidence"
        )
        print(json.dumps({"decision": "BLOCK", "reason": reason}))
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    return int(
        result["decision"] != "PASS" and (args.promote or result["decision"] != "LOCAL")
    )


if __name__ == "__main__":
    raise SystemExit(main())
