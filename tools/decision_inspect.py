"""Developer experiment. Replay observations without exposing a key or a file API."""

import json
from itertools import pairwise

from agent_gate import count, digest, fields, identifier, require, unique

PAGE = 48
MAX_CALLS = 6
TOOLS = ("measure", "phrase", "try_move")


def validate_sheet(task):
    """An observation has exactly one lane. Multiple lanes may share a grid mark."""
    from decision_score import frame

    sheet = task["inspect"]
    fields(sheet, ("lanes", "tails", "start", "frames"))
    start = count(sheet["start"])
    stop = start + count(sheet["frames"], 1)
    require(isinstance(sheet["lanes"], dict) and sheet["lanes"], "missing lanes")
    data = task["readings"]
    hits, levels, grid = set(), set(), set()
    for lane, rows in sheet["lanes"].items():
        require(identifier(lane) != "tails" and isinstance(rows, list), "bad lane")
        last = -1
        for name, strength, tick in rows:
            require(name in data and name not in hits and tick in data, "bad reading")
            require(
                type(strength) in (int, float) and 0 <= strength <= 100, "bad strength"
            )
            at = frame(data[name], task["rate"])
            require(start <= at < stop and at > last, "bad observation time")
            last = at
            hits.add(name)
            grid.add(tick)
    for pos, short, long in sheet["tails"]:
        require(start <= count(pos) < stop, "bad seam")
        require(
            short != long and not levels.intersection((short, long)), "duplicate level"
        )
        levels.update((short, long))
    require(set(task["events"]) <= hits and hits.isdisjoint(grid | levels), "bad event")
    require(levels == set(task["pairs"]["db"]) and not levels & grid, "bad levels")
    require(hits | grid | levels == set(data), "unreachable readings")


def _read(sheet, data, rate, args, extra):
    fields(args, ("lanes", "from_ms", "to_ms", "offset"))
    names = args["lanes"]
    lo, hi = args["from_ms"], args["to_ms"]
    offset = count(args["offset"])
    require(isinstance(names, list) and 0 < len(names) <= 12, "select lanes")
    require(
        len(names) == len(set(names))
        and all(
            name in sheet["lanes"] or (name == "tails" and sheet["tails"])
            for name in names
        ),
        "unknown lane",
    )
    require(
        type(lo) in (float, int) and type(hi) in (float, int) and 0 <= lo < hi <= 1e10,
        "use absolute song ms",
    )
    rows = []
    for name in names:
        if name == "tails":
            for pos, short, long in sheet["tails"]:
                time = round(pos * 1000 / rate, 3)
                if lo <= time < hi:
                    row = [time, short, data[short], long, data[long]]
                    if extra:
                        row.append(round(data[short] - data[long], 3))
                    rows.append((time, name, row, {short, long}))
            continue
        lane = sheet["lanes"][name]
        for key, weight, tick in lane:
            t = data[key]
            if lo <= t < hi:
                row = [key, t, weight, tick, data[tick]]
                if extra:
                    row.extend([round(t - data[tick], 3), None, None])
                rows.append((t, name, row, {key, tick}))
    rows.sort(key=lambda r: (r[0], r[1]))
    page = rows[offset : offset + PAGE]
    require(page, "empty window")
    visible = set()
    by_lane = {}
    near = []
    for i, (t, name, row, ids) in enumerate(page):
        visible.update(ids)
        by_lane.setdefault(name, []).append(row)
        if extra and name != "tails":
            if len(by_lane[name]) > 1:
                previous = by_lane[name][-2]
                previous[-1] = row[-2] = round(t - previous[1], 3)
            for u, other, peer, _ in page[:i]:
                if name != other and other != "tails" and t - u <= 35:
                    near.append([row[0], peer[0], round(t - u, 3)])
    result = {
        "lanes": by_lane,
        "next": offset + len(page) if offset + len(page) < len(rows) else None,
    }
    if extra:
        result.update(near=near[:PAGE], more_near=len(near) > PAGE)
    return result, visible


def moves(items, visible):
    from decision_score import number

    require(isinstance(items, list) and len(items) <= 32, "bad move list")
    result = {}
    for row in items:
        fields(row, ("id", "ms"))
        event = identifier(row["id"])
        require(
            event in visible and event not in result, "unobserved or duplicate move"
        )
        require(number(row["ms"]) != 0, "omit stationary hits")
        result[event] = row["ms"]
    return result


def _try(sheet, data, rate, args, visible):
    """Use only the model's selected positions. No lookup of owner-only guards."""
    from decision_audio import cuts
    from decision_score import frame, labels

    fields(args, ("fixed", "moves"))
    active = {v[0] for rows in sheet["lanes"].values() for v in rows} & visible
    fixed = set(labels(args["fixed"]))
    edits = moves(args["moves"], active)
    require(fixed <= active and not fixed.intersection(edits) and edits, "bad anchors")
    require(2 <= len(fixed) + len(edits) <= 64, "select the neighbors to check")
    events = sorted(fixed | set(edits), key=lambda e: (data[e], e))
    targets = [
        (frame(data[e], rate) - sheet["start"], frame(edits.get(e, 0), rate))
        for e in events
    ]
    gaps = []
    for i, ((a, d), (b, f)) in enumerate(pairwise(targets)):
        require(a < b, "use one observation per simultaneous hit")
        gaps.append(
            [
                events[i],
                events[i + 1],
                round((b - a) * 1000 / rate, 3),
                round((b + f - a - d) * 1000 / rate, 3),
            ]
        )
    planned = cuts(sheet["frames"], rate, targets)
    return {
        "gaps": gaps,
        "shared_cuts": len(planned) if planned is not None else None,
    }, set()


def query(sheet, data, rate, name, args, seen):
    """Return compact numeric results and the IDs actually visible in this call."""
    require(name in TOOLS, "unknown inspection tool")
    if name == "try_move":
        return _try(sheet, data, rate, args, seen)
    return _read(sheet, data, rate, args, name == "phrase")


def respond(sheet, data, rate, name, args, seen):
    try:
        return query(sheet, data, rate, name, args, seen)
    except (OverflowError, ValueError, KeyError, TypeError):
        return {"error": "Check lanes, window, offset or observed hit IDs."}, set()


def replay(task, raw):
    """Evidence and moves must cite facts returned in this specific session."""
    from decision_score import fingerprint

    require(isinstance(raw, str) and len(raw) <= 131072, "bad inspection record")
    record = json.loads(raw, object_pairs_hook=unique)
    fields(record, ("calls", "reply"))
    require(
        isinstance(record["calls"], list) and len(record["calls"]) <= MAX_CALLS,
        "bad trace",
    )
    seen = set()
    errors = 0
    for call in record["calls"]:
        fields(call, ("tool", "args", "result"))
        require(call["tool"] in TOOLS, "unavailable tool")
        out, shown = respond(
            task["inspect"],
            task["readings"],
            task["rate"],
            call["tool"],
            call["args"],
            seen,
        )
        require(digest(call["result"]) == fingerprint(out), "inspection result drift")
        seen.update(shown)
        errors += int("error" in out)
    return record, seen, errors


def validate_routes(task, key):
    """Equivalent evidence must be specified independently of any reply."""
    levels = set(task["pairs"]["db"])
    data = task["readings"]
    checks = key["contrasts"]
    used = {frozenset(frozenset((a, b)) for a, b, _ in checks)}
    require(isinstance(key["routes"], list), "expected proof routes")
    for route in key["routes"]:
        require(
            isinstance(route, list) and len(route) == len(checks), "wrong proof size"
        )
        pairs = frozenset(frozenset(pair) for pair in route)
        require(pairs not in used and len(pairs) == len(route), "duplicate proof")
        for a, b in route:
            require(
                a != b and a in data and b in data and (a in levels) == (b in levels),
                "bad alternative",
            )
        used.add(pairs)
    sources = {
        v[0]: lane for lane, rows in task["inspect"]["lanes"].items() for v in rows
    }
    require(isinstance(key["aliases"], dict), "missing alias map")
    for a, b in key["aliases"].items():
        require(
            a in sources
            and a not in task["events"]
            and b in task["events"]
            and sources[a] != sources[b],
            "bad alias",
        )
        require(abs(data[a] - data[b]) <= 35, "anchor too far apart")


def expand(task, key, record, seen):
    from decision_score import ANSWER

    require(seen and isinstance(record["reply"], str), "missing observations or answer")
    result = json.loads(record["reply"], object_pairs_hook=unique)
    # Preserve the explanation in the original record for separate review.
    # No prose can replace a numeric observation or qualify a wrong action.
    if isinstance(result, dict) and "note" in result:
        note = result.pop("note")
        require(
            isinstance(note, str) and note.strip() and len(note) <= 1200, "bad note"
        )
    fields(result, (*ANSWER[:-1], "moves"))
    for item in result["evidence"]:
        fields(item, ("left", "right", "delta"))
        require({item["left"], item["right"]} <= seen, "unseen evidence")
    requested = moves(result.pop("moves"), seen)
    require(bool(requested) == (result["action"] == "move"), "inconsistent moves")
    shifts = {key["aliases"].get(e, e): ms for e, ms in requested.items()}
    off_target = len(shifts) != len(requested) or not shifts.keys() <= set(
        task["events"]
    )
    result["moves_ms"] = (
        [shifts.get(e, 0) for e in task["events"]] if shifts and not off_target else []
    )
    return json.dumps(result, allow_nan=False), off_target
