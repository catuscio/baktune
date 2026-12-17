"""Paired fixed-observation trials. Derive scores from the raw answers offline."""

from collections import Counter, defaultdict
from fractions import Fraction
from statistics import mean, median

from agent_gate import ARMS, count, digest, fields, require, sign_tail
from decision_score import AXES, fingerprint, score

OUTCOMES = ("valid", *AXES, "joint")
COSTS = ("input", "cached", "output", "calls", "errors", "wall_ms")


def audio_binding(case, raw, shifts):
    return fingerprint([case["input"], case["audio"], raw, shifts])


def check_audit(case, row, result):
    """Only test feasible, requested moves in a temporary, owner-run renderer."""
    audit = row["audit"]
    if result.get("action") != "move" or not (result["design"] and result["musical"]):
        require(audit is None, "unexpected render")
        return "none"
    if case["audio"] is None:
        require(audit is None, "missing source binding")
        return "untested"
    fields(audit, ("binding", "report", "status", "warnings"))
    require(
        audit["binding"] == audio_binding(case, row["answer"], result["shifts"]),
        "unrelated audio check",
    )
    digest(audit["report"])
    status = audit["status"]
    require(status in ("pass", "review", "refused"), "audio integrity failure")
    require(
        (count(audit["warnings"]) > 0) == (status == "review"), "inconsistent review"
    )
    return status


def decision_result(case, row):
    if "inspect" in case["task"]:
        from decision_inspect import replay

        payload, _, errors = replay(case["task"], row["answer"])
        require(
            len(payload["calls"]) == row["calls"] and errors == row["errors"],
            "wrong inspection cost",
        )
    result = score(case, row["answer"])
    result["joint"] = all(result[k] for k in AXES)
    result["audio"] = check_audit(case, row, result)
    result["used"] = row["used"]
    result["new_tokens"] = row["input"] - row["cached"] + row["output"]
    result.update({k: row[k] for k in COSTS})
    return result


def describe(values):
    """Counts use all attempts. Historical agreement excludes explicit deferrals."""
    history = [v["history"] for v in values if v["history"] is not None]
    matches = {
        name: sum(x[name] for x in history)
        for name in ("moves", "direction", "reversed", "missed", "holds", "false_moves")
    }
    matches["mae_ms"] = (
        sum(x["moved_error_ms"] for x in history) / matches["moves"]
        if matches["moves"]
        else None
    )
    matches["max_ms"] = (
        max((x["max_error_ms"] for x in history), default=None)
        if matches["moves"]
        else None
    )
    return {
        "attempts": len(values),
        **{
            m: sum(v.get(m, 0) for v in values)
            for m in (
                *OUTCOMES,
                "used",
                "overclaim",
                "finding",
                "calibrated",
                "supported",
                "submitted",
                "evidence_errors",
                "test",
                "reference",
            )
        },
        "choices": dict(Counter(v.get("action", "invalid") for v in values)),
        "audio": dict(Counter(v["audio"] for v in values)),
        "history": matches,
        "cost": {
            **{m: sum(v[m] for v in values) for m in (*COSTS, "new_tokens")},
            "median_ms": median(v["wall_ms"] for v in values),
        },
    }


def difference(pairs, metric):
    a, b = (mean(Fraction(p[side][metric]) for p in pairs) for side in (0, 1))
    return 100 * (b - a) if metric in OUTCOMES else 100 * (a - b) / a


def compare(plan, results):
    primary = plan["primary"]
    groups = defaultdict(list)
    strata = defaultdict(list)
    losses = []
    incomplete = []
    reasons = set()
    credited = set()
    for key, case in plan["cases"].items():
        for rep in range(plan["replicates"]):
            a, b = (results[key, rep, side] for side in ARMS)
            groups[case["unit"]].append((a, b))
            strata[case["source"]].append((a, b))
            lost = [axis for axis in OUTCOMES if a[axis] and not b[axis]]
            if b["valid"]:
                if b["overclaim"]:
                    lost.append("overclaim")
                if not (b["protected"] and b["ordered"]):
                    lost.append("unsafe proposal")
            else:
                incomplete.append([key, rep])
            if lost:
                losses.append([key, rep, lost])
            if not b["used"]:
                reasons.add("candidate exposure missing")
            if case["key"]["actions"] == ["move"] and b["audio"] != "pass":
                reasons.add("required edit lacks a clear audio check")
            if b["errors"] > a["errors"]:
                reasons.add("additional tool errors")
            if any(x["audio"] in ("review", "refused", "untested") for x in (a, b)):
                reasons.add("audio review or verification outstanding")
            if difference([(a, b)], primary) > 0 and b["joint"] and b["used"]:
                credited.add(case["unit"])
    effects = {k: difference(pairs, primary) for k, pairs in groups.items()}
    wins = sum(d > 0 for d in effects.values())
    defeats = sum(d < 0 for d in effects.values())
    gain = mean(effects.values())
    p = sign_tail(wins, defeats)
    if incomplete:
        reasons.add("incomplete candidate")
    if losses:
        reasons.add("paired loss or prohibited claim")
    if any(d > 0 and k not in credited for k, d in effects.items()):
        reasons.add("gain without joint success")
    if primary not in AXES and any(
        not b["joint"] for pairs in groups.values() for _, b in pairs
    ):
        reasons.add("unsolved tasks cannot qualify a cost change")
    if gain < Fraction(str(plan["min_gain"])):
        reasons.add("below declared gain")
    scope = plan["scope"]
    if reasons:
        decision = "HOLD"
    elif scope == "heldout" and p <= Fraction(1, 20):
        decision = "PASS"
    elif scope == "development":
        decision = "LOCAL"
        reasons.add("development evidence only")
    else:
        decision = "HOLD"
        reasons.add("insufficient independent held-out evidence")

    return {
        "decision": decision,
        "reasons": sorted(reasons),
        "scope": scope,
        "primary": primary,
        "pairs": len(results) // 2,
        "units": len(effects),
        "mean_gain": float(gain),
        "unit_wins": wins,
        "unit_losses": defeats,
        "unit_ties": len(effects) - wins - defeats,
        "p_one_sided": float(p) if scope == "heldout" else None,
        "regressions": losses,
        "incomplete": incomplete,
        "contrasts": sum(len(c["key"]["contrasts"]) for c in plan["cases"].values())
        * plan["replicates"],
        "landmarks": sum(
            sum(x is not None for x in c["key"]["history_ms"] or [])
            for c in plan["cases"].values()
        )
        * plan["replicates"],
        "summary": {
            arm: describe([x for (_, _, a), x in results.items() if a == arm])
            for arm in ARMS
        },
        "by_source": {
            name: {
                arm: {m: sum(p[i][m] for p in pairs) for m in OUTCOMES}
                for i, arm in enumerate(ARMS)
            }
            for name, pairs in strata.items()
        },
    }
