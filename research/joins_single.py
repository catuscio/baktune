"""One-sided rescue of severe decay flags. Local research only, see joins_single.md."""

import argparse
import json
import os
from collections import Counter
from itertools import islice
from pathlib import Path
from unittest.mock import patch

import joins_mics as audit
import numpy as np

import adaptive_joins as k
import performance_quality as quality


def inspect(x, plan, rate, hits, roles):
    trace = []
    summarize = quality.summarize_tails

    def capture(tails):
        rows = list(tails)
        for _, group in rows:
            if group is None:
                raise ValueError("incomplete tail")
            trace.extend(None if v is None else v["change_db"] for v in group)
        return summarize(rows)

    y = k.render_performance(x, plan)
    intent = {"source": rate // 2, "destination": rate // 2 + plan[0][1]}
    with patch.object(quality, "summarize_tails", capture):
        q = k.check_joins(x, y, plan, rate, 240, hits, roles, "drums", intent=intent)
    return y, q, trace


def protects(hits, x, y, rate, delay):
    width = round(rate * 0.012)
    for hit in hits:
        d = delay if abs(hit - rate // 2) <= 0.010 * rate else 0
        if not np.array_equal(x[hit : hit + width], y[hit + d : hit + d + width]):
            return False
    return True


def rescue(x, hits, roles, rate, edits, plan, base):
    # Only revisit the seam with the most severe measured tail loss.
    if (
        x.shape[1] < 2
        or plan != edits
        or base["phase"]["status"] != "PASS"
        or base["decay"]["status"] != "REVIEW"
    ):
        return None
    worst = base["decay"]["worst"]
    if worst["change_db"] > -6:
        return None
    side = [p[0] for p in plan].index(worst["frame"])
    _, checked, trace = inspect(x, plan, rate, hits, roles)
    assert checked == base
    old = plan[0][1] if side else 0
    # Anchor the outer edge. Halve the overlap without exposing a
    # repeated or skipped dry span, keeping the same guard or more.
    start, delay, width, _ = plan[side]
    size = max(round(width / 2), abs(old - delay))
    if size >= width:
        return None
    if side:
        start += width - size
    seam = [start, delay, size, "power"]
    # Keep the half-width of the widest tail window clear on both arms.
    if any(
        np.any(
            (hits >= start - d - 0.030 * rate)
            & (hits <= start - d + size + 0.030 * rate)
        )
        for d in (old, delay)
    ):
        return None
    proposal = plan.copy()
    proposal[side] = seam
    y, q, after = inspect(x, proposal, rate, hits, roles)
    if (
        not k._prefer(q, base)
        or q["phase"]["status"] != "PASS"
        or q["phase"]["measured"] < base["phase"]["measured"]
        or q["decay"]["flags"] >= base["decay"]["flags"]
        or set(q["warnings"]) - set(base["warnings"])
        or not protects(hits, x, y, rate, edits[0][1])
    ):
        return None
    if any(
        (a is not None and b is None)
        or (b is not None and b <= -3 and (a is None or b < a))
        for a, b in zip(trace, after, strict=True)
    ):
        return None
    assert q["integrity"] == "PASS" and [p[1] for p in plan] == [p[1] for p in proposal]
    return proposal, y, q


def run(args):
    schedules = audit.art.schedules

    def subset(path, split):
        return islice(schedules(path, split), args.offset, args.offset + args.limit)

    rows = {"K": [], "single": []}
    counts = Counter()
    with (
        patch.object(audit.art, "schedules", subset),
        patch.object(os, "cpu_count", lambda: 1),
    ):
        for key, x, hits, roles, rate, edits in audit.cases(args):
            plan, y, q = k.refine(
                x,
                edits,
                rate,
                hits,
                "drums",
                rate // 2,
                groups=roles,
                tempo=240,
                with_audio=True,
            )
            counts["K_" + q["status"]] += 1
            trial = rescue(x, hits, roles, rate, edits, plan, q)
            renders = {"K": (plan, y)}
            if trial:
                renders["single"] = trial[:2]
            check = trial[2] if trial else q
            counts["single_" + check["status"]] += 1
            scores = dict(audit.metrics(x, renders, rate))
            a = scores["K"]
            b = scores.get("single", a)
            rows["K"].append((key, a))
            rows["single"].append((key, b))
            if trial:
                print(
                    json.dumps(
                        [
                            key,
                            q["status"],
                            check["status"],
                            q["decay"]["flags"],
                            check["decay"]["flags"],
                            a,
                            b,
                            trial[0],
                        ]
                    ),
                    flush=True,
                )
    print(
        json.dumps([counts, {name: audit.summary(data) for name, data in rows.items()}])
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("drs", "cro", "midi"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=24, choices=range(1, 25))
    run(parser.parse_args())
