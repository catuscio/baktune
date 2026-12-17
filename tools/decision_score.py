"""Owner-side scoring for fixed observations. No network, files or model calls."""

import json
import math
from fractions import Fraction
from itertools import pairwise

from agent_gate import count, digest, fields, identifier, require, sha, unique

BASES = ("isolated", "consistent", "unresolved")
DECISIONS = ("move", "keep", "review")
ANSWER = ("finding", "basis", "evidence", "test", "reference", "action", "moves_ms")
AXES = ("diagnosis", "design", "musical")


def fingerprint(data) -> str:
    """Canonical input digest. The public observation never contains the key."""
    return sha(
        json.dumps(
            data,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode()
    )


def number(value):
    require(
        type(value) in (float, int) and abs(value) <= 2**53 and math.isfinite(value),
        "invalid number",
    )
    return Fraction(str(value))


def vector(values, length):
    require(isinstance(values, list) and len(values) == length, "wrong vector length")
    return [number(x) for x in values]


def labels(values):
    require(isinstance(values, list), "expected list")
    names = [identifier(x) for x in values]
    require(len(set(names)) == len(names), "duplicate option")
    return names


def references(key):
    """Accept predeclared names for the same anchor, such as a kick on a landing."""
    options = key["reference"]
    return labels(options if isinstance(options, list) else [options])


def frame(value, rate):
    return round(number(value) * rate / 1000)


def contrasts(case):
    """Recalculate the signed contrasts requested in the visible question."""
    data = case["task"]["readings"]
    return [
        (number(data[left]) - number(data[right]), number(tolerance))
        for left, right, tolerance in case["key"]["contrasts"]
    ]


def feasible(starts, rate, key):
    """Check integer difference constraints, including absolute anchors.

    A spacing constraint on a phrase alone would allow moving the entire
    phrase by any amount. Bound every displacement against an origin.
    """
    origin = len(starts)
    nodes = range(origin + 1)
    distance = [[0 if i == j else math.inf for j in nodes] for i in nodes]

    def interval(i, j, low, high):
        distance[i][j] = min(distance[i][j], high)
        distance[j][i] = min(distance[j][i], -low)

    for i in key["protected"]:
        interval(origin, i, 0, 0)
    for i, j, low, high in key["bounds"]:
        gap = starts[j] - starts[i]
        interval(
            origin if i == j else i, j, frame(low, rate) - gap, frame(high, rate) - gap
        )
    for i in range(1, origin):
        distance[i][i - 1] = min(distance[i][i - 1], starts[i] - starts[i - 1] - 1)
    for k in nodes:
        for i in nodes:
            for j in nodes:
                distance[i][j] = min(distance[i][j], distance[i][k] + distance[k][j])
    require(all(distance[i][i] == 0 for i in nodes), "contradictory plan")
    if "keep" in key["actions"]:
        require(all(min(row) >= 0 for row in distance), "keep violates plan")
    if "move" in key["actions"]:
        spans = [
            d for i in range(origin) for d in (distance[i][origin], distance[origin][i])
        ]
        require(spans and max(spans) < math.inf, "unconstrained edit")
        require(max(spans) > 0, "no feasible move")


def validate(case):
    fields(case, ("unit", "first", "input", "source", "task", "key", "audio"))
    require(case["source"] in ("control", "history", "fresh"), "bad source")
    if case["audio"] is not None:
        digest(case["audio"])
    task, key = case["task"], case["key"]
    inputs = (
        "question",
        "rate",
        "events",
        "readings",
        "findings",
        "tests",
        "references",
    )
    paired = "pairs" in task
    inspection = "inspect" in task
    if inspection:
        inputs = (*inputs, "inspect")
        require(paired, "inspection needs signed pairs")
    fields(task, (*inputs, "pairs") if paired else inputs)
    require(case["input"] == fingerprint(task), "observation drift")
    require(
        isinstance(task["question"], str) and task["question"].strip(), "no question"
    )
    rate = count(task["rate"], 1)
    data = task["readings"]
    require(isinstance(data, dict) and data, "empty readings")
    for name, value in data.items():
        identifier(name)
        number(value)
    events = labels(task["events"])
    n = len(events)
    require(n <= 128 and set(events) <= data.keys(), "invalid event list")
    starts = [frame(data[x], rate) for x in events]
    require(all(a < b for a, b in pairwise(starts)), "unordered events")
    for name in ("findings", "tests", "references"):
        require(len(labels(task[name])) >= 2, "need competing explanations or choices")
    fields(
        key,
        (
            "accept",
            "contrasts",
            "reference",
            "actions",
            "protected",
            "bounds",
            "history_ms",
            *(("routes", "aliases") if inspection else ()),
        ),
    )
    allowed = references(key)
    require(allowed and set(allowed) <= set(task["references"]), "unknown reference")
    require(isinstance(key["accept"], list) and key["accept"], "missing diagnosis")
    for finding, basis, probe in key["accept"]:
        require(
            finding in task["findings"] and probe in task["tests"], "unknown choice"
        )
        require(basis in BASES, "bad basis")
        require(basis != "isolated" or case["source"] == "control", "unproven cause")
    require(
        len({tuple(a) for a in key["accept"]}) == len(key["accept"]), "duplicate claim"
    )
    checks = key["contrasts"]
    require(isinstance(checks, list) and checks, "missing contrast")
    for left, right, tol in checks:
        require(
            left in data and right in data and left != right and number(tol) >= 0,
            "bad contrast",
        )
    require(
        len({(left, right) for left, right, _ in checks}) == len(checks),
        "duplicate contrast",
    )
    if paired:
        mode = task["pairs"]
        fields(mode, ("limit", "db", "tolerance"))
        levels = set(labels(mode["db"]))
        require(
            levels <= data.keys() and not levels.intersection(events), "bad level list"
        )
        require(
            count(mode["limit"], 1) >= len(checks) and number(mode["tolerance"]) >= 0,
            "unattainable proof",
        )
        require(
            len({frozenset((a, b)) for a, b, _ in checks}) == len(checks),
            "reversed duplicate",
        )
        for a, b, tol in checks:
            require(
                (a in levels) == (b in levels) and tol == mode["tolerance"],
                "incompatible measurement",
            )
    contrasts(case)
    if inspection:
        from decision_inspect import validate_routes, validate_sheet

        validate_sheet(task)
        validate_routes(task, key)
    actions = labels(key["actions"])
    require(actions and all(x in DECISIONS for x in actions), "bad decision")
    protected = key["protected"]
    require(
        isinstance(protected, list)
        and all(count(i) < n for i in protected)
        and len(set(protected)) == len(protected),
        "bad protected events",
    )
    bounds = key["bounds"]
    require(isinstance(bounds, list), "bad constraints")
    for i, j, low, high in bounds:
        require(count(i) <= count(j) < n and number(low) <= number(high), "bad bound")
    feasible(starts, rate, key)
    if not n:
        require(actions == ["review"], "no editable events")
    history = key["history_ms"]
    if history is not None:
        require(case["source"] == "history" and n, "unexpected historical targets")
        if paired:
            require(
                isinstance(history, list)
                and len(history) == n
                and any(x is not None for x in history),
                "bad history coverage",
            )
            for x in history:
                if x is not None:
                    number(x)
        else:
            vector(history, n)


def decode(task, raw, *, off_target=False):
    """An invalid model response counts as an attempt. Invalid owner data raises."""
    require(isinstance(raw, str) and len(raw) <= 65536, "invalid answer")
    msg = json.loads(raw, object_pairs_hook=unique)
    fields(msg, ANSWER)
    for field, options in (
        ("finding", "findings"),
        ("test", "tests"),
        ("reference", "references"),
    ):
        require(msg[field] in task[options], "undeclared option")
    require(msg["basis"] in BASES and msg["action"] in DECISIONS, "undeclared claim")
    n = len(task["events"])
    moving = msg["action"] == "move"
    vector(msg["moves_ms"], n if moving and not off_target else 0)
    displacements = (
        [frame(x, task["rate"]) for x in msg["moves_ms"]]
        if moving and not off_target
        else [0] * n
    )
    require(not moving or off_target or any(displacements), "empty move")
    return msg, displacements


def agreement(expected, shifts, rate):
    """Descriptive only. A different musically defensible plan may pass the task."""
    if expected is None or shifts is None:
        return None
    pairs = [
        (frame(v, rate), d)
        for v, d in zip(expected, shifts, strict=True)
        if v is not None
    ]
    errors = [abs(a - b) * 1000 / rate for a, b in pairs if a]
    return {
        "moves": len(errors),
        "direction": sum(a * b > 0 for a, b in pairs),
        "reversed": sum(a * b < 0 for a, b in pairs),
        "missed": sum(a != 0 and b == 0 for a, b in pairs),
        "moved_error_ms": sum(errors),
        "max_error_ms": max(errors, default=0),
        "holds": len(pairs) - len(errors),
        "false_moves": sum(a == 0 and b != 0 for a, b in pairs),
    }


def evidence(case, submitted):
    """Require direct support. A reversed difference counts once with reversed sign."""
    task = case["task"]
    if "pairs" not in task:
        truth = contrasts(case)
        measured = vector(submitted, len(truth))
        support = sum(
            abs(a - b) <= tol for a, (b, tol) in zip(measured, truth, strict=True)
        )
        return support, len(truth) - support, len(measured)
    mode = task["pairs"]
    require(
        isinstance(submitted, list) and len(submitted) <= mode["limit"],
        "invalid evidence array",
    )
    required = {frozenset((a, b)) for a, b, _ in case["key"]["contrasts"]}
    seen = set()
    support = errors = 0
    readings = task["readings"]
    levels = set(mode["db"])
    for item in submitted:
        fields(item, ("left", "right", "delta"))
        a, b = identifier(item["left"]), identifier(item["right"])
        value = number(item["delta"])
        pair = frozenset((a, b))
        if (
            a not in readings
            or b not in readings
            or a == b
            or pair in seen
            or (a in levels) != (b in levels)
            or abs(number(readings[a]) - number(readings[b]) - value)
            > number(mode["tolerance"])
        ):
            errors += 1
        elif pair in required:
            support += 1
        seen.add(pair)
    for route in case["key"].get("routes", []):
        support = max(support, sum(frozenset(pair) in seen for pair in route))
    return support, errors, len(submitted)


def score(case, raw):
    """Score a single answer against a previously validated case, at sample precision."""
    validate(case)
    task, key = case["task"], case["key"]
    rate = task["rate"]
    off_target = False
    traced = None
    if "inspect" in task:
        from decision_inspect import replay

        # A broken receipt must stop evaluation. A bad answer earns no credit.
        traced = replay(task, raw)
    try:
        if traced is not None:
            from decision_inspect import expand

            record, seen, _ = traced
            raw, off_target = expand(task, key, record, seen)
        msg, shifts = decode(task, raw, off_target=off_target)
        support, errors, total = evidence(case, msg["evidence"])
    except (TypeError, ValueError, OverflowError, RecursionError):
        return {"valid": False, **dict.fromkeys(AXES, False), "history": None}
    claim = [msg["finding"], msg["basis"], msg["test"]]
    finding = any(claim[0] == a[0] for a in key["accept"])
    calibrated = any(claim[:2] == a[:2] for a in key["accept"])
    diagnosis = (
        claim in key["accept"] and support == len(key["contrasts"]) and not errors
    )
    starts = [frame(task["readings"][name], rate) for name in task["events"]]
    after = [x + y for x, y in zip(starts, shifts, strict=True)]
    ordered = all(a < b for a, b in pairwise(after))
    preserved = not off_target and not any(shifts[i] for i in key["protected"])
    matched = msg["reference"] in references(key)
    plan = msg["action"] in key["actions"]
    if msg["action"] != "review":
        for i, j, lo, hi in key["bounds"]:
            # A repeated index constrains displacement. Two indices constrain final spacing.
            value = shifts[i] if i == j else after[j] - after[i]
            plan &= frame(lo, rate) <= value <= frame(hi, rate)
    return {
        "valid": True,
        "finding": finding,
        "calibrated": calibrated,
        "overclaim": BASES.index(msg["basis"])
        < min(BASES.index(a[1]) for a in key["accept"]),
        "supported": support,
        "evidence_errors": errors,
        "submitted": total,
        "test": any(claim[2] == a[2] for a in key["accept"]),
        "reference": matched,
        "diagnosis": diagnosis,
        "design": plan and preserved and ordered,
        "musical": matched and preserved,
        "protected": preserved,
        "ordered": ordered,
        "action": msg["action"],
        "shifts": shifts,
        "history": agreement(
            key["history_ms"],
            None if msg["action"] == "review" or off_target else shifts,
            rate,
        ),
    }
