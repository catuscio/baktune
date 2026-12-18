"""Constrained timing proposals for a single linked performance, never approvals."""

import csv
import math
from bisect import bisect_left, bisect_right
from itertools import pairwise

import numpy as np

from core.alignment import align
from core.groove import pockets


def optimize(samples, options, rate):
    """Least-cost ordered path. Each option maps a signed sample delay to cost."""
    if len(samples) != len(options) or any(a >= b for a, b in pairwise(samples)):
        raise ValueError("Group simultaneous observations before planning")
    if not samples:
        return []
    links = []
    costs = {0: 0.0}
    for i, choices in enumerate(options):
        if not math.isfinite(choices[0]):
            raise ValueError("A dry path is required")
        layer = {}
        for d, cost in choices.items():
            if not math.isfinite(cost):
                continue
            transitions = [
                (v + cost + 0.035 * ((d - prev) * 1000 / rate) ** 2, prev)
                for prev, v in costs.items()
                if not i or samples[i] + d > samples[i - 1] + prev
            ]
            if transitions:
                layer[d] = min(transitions)
        links.append(layer)
        costs = {d: v for d, (v, _) in layer.items()}
    d = min(costs, key=costs.__getitem__)
    path = []
    for layer in reversed(links):
        path.append(d)
        d = layer[d][1]
    return path[::-1]


def _unambiguous(t, ref, anchors, references, margin):
    """A globally valid alignment can still pair a stroke with the wrong beat.

    Each partner must be the other's nearest by more than the timing margin.
    Both inputs are sorted and deduplicated. Each range includes the match.
    """
    if ref is None:
        return False
    distance = abs(t - ref) + margin
    for point, pool in ((t, references), (ref, anchors)):
        if (
            bisect_right(pool, point + distance) - bisect_left(pool, point - distance)
            > 1
        ):
            return False
    return True


def plan(rows, refs, rate, frames, protected=(), *, start=0, require_match=False):
    from adaptive_joins import join_risk

    samples = [int(r["sample"]) for r in rows]
    times = sorted(set(samples))
    hits = np.array(sorted(set(times).union(protected)), dtype=np.int64) - start

    # Only one primary per action can consume a reference. Other close mics
    # may report the same hit, but a distinct retained stroke vetoes the move.
    def eligible(r):
        return str(r.get("editable")) == "1" and r["flags"] in ("", "listen")

    clean = [eligible(r) for r in rows]
    anchors = sorted({t for t, ok in zip(samples, clean, strict=True) if ok})
    references = sorted(set(refs))
    matches = align(anchors, references, round(0.085 * rate))
    mapping = dict.fromkeys(times)
    margin = round(0.003 * rate)
    for t, ref in zip(anchors, matches, strict=True):
        if _unambiguous(t, ref, anchors, references, margin):
            mapping[t] = ref
    visible = np.array(times, dtype=np.int64) - start
    keys = [(r["source"], r["sub"]) for r in rows]
    grid = [float(r["vs_grid_ms"]) for r in rows]
    relative = [
        (t - match) * 1000 / rate if (match := mapping[t]) is not None else None
        for t in samples
    ]

    def baseline(values):
        return pockets(keys, [v if clean[i] else None for i, v in enumerate(values)])

    grid_bias, ref_bias = baseline(grid), baseline(relative)
    choices = {}
    for i, t in enumerate(samples):
        pos = t - start
        # Hidden bleed within the correlation radius is already represented
        # by the primary. Retained neighbours, including weak rolls, stay dry.
        j = visible.searchsorted(pos)
        radius = round(0.008 * rate)
        left = hits.searchsorted(pos - radius)
        right = hits.searchsorted(pos + radius, side="right")
        close = (
            (j > 0 and pos - visible[j - 1] < 0.055 * rate)
            or (j + 1 < len(visible) and visible[j + 1] - pos < 0.055 * rate)
            or (left > 0 and pos - hits[left - 1] < 0.055 * rate)
            or (right < len(hits) and hits[right] - pos < 0.055 * rate)
        )
        if (
            not clean[i]
            or close
            or t in choices
            or ((require_match or len(refs)) and relative[i] is None)
        ):
            choices[t] = {0: 0.0}
            continue
        g = grid[i] - grid_bias[i]
        ref = relative[i]
        off = g if ref is None else ref - ref_bias[i]
        target = np.clip(-(0.2 * g + 0.8 * off), -35, 35)
        moves = {0: 0.0}
        # A learned pocket must not pull a stroke away from a raw unison.
        raw = grid[i] if ref is None else ref
        if abs(off) > 7 and abs(raw) > 7:
            for fraction in (0.35, 0.6, 0.85, 1.0):
                delay = round(float(target) * fraction * rate / 1000)
                risk = join_risk(pos, delay, hits, rate, frames - start)
                if math.isfinite(risk):
                    d = delay * 1000 / rate
                    # Grid cost cannot buy a worse fit to the chosen
                    # reference after accounting for the player's pocket.
                    if ref is not None and abs(off + d) >= abs(off):
                        continue
                    moves[delay] = (
                        0.2 * (g + d) ** 2
                        + 0.8 * (off + d) ** 2
                        + 0.35 * d * d
                        + 180 * risk
                    )
        moves[0] = 0.2 * g * g + 0.8 * off * off
        choices[t] = moves
    delays = optimize(times, [choices[t] for t in times], rate)
    shifts = dict(zip(times, delays, strict=True))
    return [
        (
            mapping[t],
            round(ref_bias[i] if relative[i] is not None else grid_bias[i], 2),
            shifts[t],
        )
        for i, t in enumerate(samples)
    ]


def _playable(row, shift, rate, frames, bpm, grid):
    """Check the same bar, pickup padding and fade handles used by preview."""
    from group_edits import sections

    bar = int(row["bar"])
    beat = int(row["beat"]) + ("1", "e", "&", "a").index(row["sub"]) / 4
    # A fast last subdivision may need a complete following bar. Never
    # borrow an incomplete tail or assume audio before bar one is editable.
    for last in (bar, bar + 1):
        if not 1 <= bar <= last <= 10000:
            return False
        item = {
            "first": bar,
            "last": last,
            "bar": bar,
            "beat": beat,
            "sample": int(row["sample"]),
            "variants": [{"ms": shift * 1000 / rate}],
        }
        try:
            sections([item], bpm, rate, frames, "en", grid)
        except ValueError:
            continue
        return True
    return False


def annotate(
    path,
    refs,
    rate,
    frames,
    protected=(),
    *,
    start=0,
    require_match=False,
    bpm=None,
    grid=None,
):
    """Keep original measurements intact. Append independent proposal columns."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = list(reader.fieldnames or [])
        rows = list(reader)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        write_annotated(
            csv.writer(stream),
            fields,
            rows,
            refs,
            rate,
            frames,
            protected,
            start=start,
            require_match=require_match,
            bpm=bpm,
            grid=grid,
        )


def write_annotated(
    writer,
    fields,
    rows,
    refs,
    rate,
    frames,
    protected=(),
    *,
    start=0,
    require_match=False,
    bpm=None,
    grid=None,
):
    """Append proposal columns in one pass to rows ordered by the input fields."""
    proposals = plan(
        rows, refs, rate, frames, protected, start=start, require_match=require_match
    )
    writer.writerow([*fields, "matched_sample", "groove_ms", "suggested_samples"])
    for row, (match, bias, shift) in zip(rows, proposals, strict=True):
        blocked = (
            shift
            and bpm is not None
            and not _playable(row, shift, rate, frames, bpm, grid)
        )
        writer.writerow([*row.values(), match, bias, 0 if blocked else shift])


PROPOSAL_FIELDS = {
    "confidence": float,
    "uncertainty_ms": float,
    "articulation": str,
    "editable": int,
    "evidence": str,
    "matched_sample": int,
    "groove_ms": float,
    "suggested_samples": int,
}


def proposal(row):
    return {
        name: convert(row[name]) if row.get(name) else None
        for name, convert in PROPOSAL_FIELDS.items()
    }
