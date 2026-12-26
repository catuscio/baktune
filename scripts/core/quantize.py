"""Constrained timing proposals for a single linked performance, never approvals."""

import csv
import math
from bisect import bisect_left, bisect_right
from collections import defaultdict
from itertools import pairwise

import numpy as np

from core.alignment import align
from core.groove import groupings, tendencies


def optimize(samples, options, rate):
    """Least-cost ordered path. Each option maps a signed sample delay to cost."""
    if len(samples) != len(options) or any(a >= b for a, b in pairwise(samples)):
        raise ValueError("Group simultaneous observations before planning")
    if not samples:
        return []
    if any(not math.isfinite(choices[0]) for choices in options):
        raise ValueError("A dry path is required")
    if all(len(choices) == 1 for choices in options):
        return [0] * len(samples)
    return _path(samples, options, rate)


def _path(samples, options, rate):
    """Each layer must contain a known feasible transition."""
    links = []
    costs = {0: 0.0}
    for i, choices in enumerate(options):
        # A forced predecessor needs no table. Keep only predecessor
        # choices for traceback, never the accumulated costs of old rows.
        prior = next(iter(costs)) if len(costs) == 1 else None
        if prior is not None and len(choices) == 1:
            d, cost = next(iter(choices.items()))
            if math.isfinite(cost) and (
                not i or samples[i] + d > samples[i - 1] + prior
            ):
                links.append(prior)
                costs = {
                    d: costs[prior] + cost + 0.035 * ((d - prior) * 1000 / rate) ** 2
                }
                continue
        layer = {}
        parents = {}
        for d, cost in choices.items():
            if not math.isfinite(cost):
                continue
            best = None
            for prev, value in costs.items():
                if i and samples[i] + d <= samples[i - 1] + prev:
                    continue
                trial = value + cost + 0.035 * ((d - prev) * 1000 / rate) ** 2, prev
                if best is None or trial < best:
                    best = trial
            if best is not None:
                layer[d], parents[d] = best
        links.append(prior if prior is not None else parents)
        costs = layer
    d = min(costs, key=costs.__getitem__)
    path = [0] * len(links)
    for i in reversed(range(len(links))):
        path[i] = d
        link = links[i]
        d = link[d] if isinstance(link, dict) else link
    return path


def _supported(rows, keys, relative, bias, clean, uncertain):
    """Other bars must independently reproduce the same guide offset."""
    groups = defaultdict(list)
    for i, value in enumerate(relative):
        if (
            value is not None
            and clean[i]
            and not uncertain[i]
            and rows[i].get("bar") is not None
            and rows[i].get("beat") is not None
        ):
            groups[keys[i]].append(i)
    for ids in groups.values():
        if len(ids) < 4:
            continue
        for j, i in enumerate(ids):
            peers = ids[max(0, j - 8) : j] + ids[j + 1 : j + 9]
            good = {
                rows[k]["bar"]
                for k in peers
                if abs(relative[k] - bias[i]) <= 7 and rows[k]["bar"] != rows[i]["bar"]
            }
            if len(good) >= 3 and 3 * len(good) >= 2 * len(peers):
                yield i


def _unambiguous(t, ref, anchors, references, margin, shift=0):
    """A globally valid alignment can still pair a stroke with the wrong beat.

    Each partner must be the other's nearest by more than the timing margin.
    Check a proposed shift against the dry neighbors too. When the stroke
    moves closer, its own dry position may lie outside the new search range.
    """
    if ref is None:
        return False
    distance = abs(t + shift - ref) + margin
    for point, pool, own in (
        (t + shift, references, 1),
        (ref, anchors, int(abs(t - ref) <= distance)),
    ):
        if (
            bisect_right(pool, point + distance) - bisect_left(pool, point - distance)
            > own
        ):
            return False
    return True


def _check_path(shifts, anchors, mapping, clocks, margin):
    # Two independently safe moves can compete when played together.
    # Retest the selected path on both clocks.
    # The individual checks above keep surviving moves safe if a neighbor
    # is withheld here or later by the playable-window check.
    for _, beats, src, guide in clocks:
        moved = sorted(src.get(t, t) + shifts[t] for t in anchors)
        for t in anchors:
            match = mapping[t]
            if not shifts[t] or match is None:
                continue
            p, r = src.get(t, t), guide.get(match, match)
            if not _unambiguous(p + shifts[t], r, moved, beats, margin):
                shifts[t] = 0


def _deadband(row):
    """Widen the 7 ms floor only when the attack is less precisely located."""
    value = row.get("uncertainty_ms")
    if value is None or value == "":
        return 7.0  # Legacy analyses have no localization estimate.
    try:
        width = float(value)
    except (TypeError, ValueError, OverflowError):
        return math.inf
    if not math.isfinite(width) or width < 0:
        return math.inf
    # Decimal pocket subtraction can round an exact tie upward by a few ulps.
    return width + 1e-9 if width > 7 else 7.0


def plan(
    rows,
    refs,
    rate,
    frames,
    protected=(),
    *,
    start=0,
    require_match=False,
    grid=None,
    origins=None,
    ref_origins=None,
    timing_basis=None,
):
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
    mapping = dict.fromkeys(times)
    margin = round(0.003 * rate)
    if references:
        matches = align(anchors, references, round(0.085 * rate))
        for t, ref in zip(anchors, matches, strict=True):
            if _unambiguous(t, ref, anchors, references, margin):
                mapping[t] = ref
    visible = np.array(times, dtype=np.int64) - start
    levels = groupings(rows, grid)
    offsets = [float(r["vs_grid_ms"]) for r in rows]
    relative = [
        (t - match) * 1000 / rate if (match := mapping[t]) is not None else None
        for t in samples
    ]

    bars = [r.get("bar") for r in rows]

    def baseline(values, *, grid_only=False):
        return tendencies(
            levels,
            [v if clean[i] else None for i, v in enumerate(values)],
            bars=bars,
            grid_only=grid_only,
        )

    grid_bias, grid_uncertain = baseline(offsets, grid_only=not references)
    ref_bias, ref_uncertain = baseline(relative) if references else ([], [])
    if timing_basis is not None:
        # Use the same clock, section and pocket as the plan, before pagination
        # or display filtering. No move alone is not proof of a pattern.
        values, bias, uncertain = (
            (relative, ref_bias, ref_uncertain)
            if references
            else (offsets, grid_bias, grid_uncertain)
        )
        supported = set(_supported(rows, levels[-1], values, bias, clean, uncertain))
        for i, row in enumerate(rows):
            status = "unresolved"
            if not clean[i]:
                status = "protected"
            elif i in supported and (references or not require_match):
                distance = abs(values[i] - bias[i])
                if distance <= 7:
                    status = "within_pattern"
                elif distance > _deadband(row):
                    status = "deviation"
            timing_basis.append(status)
    origins = origins or {}
    ref_origins = ref_origins or {}
    # Keep duplicate original positions. A tie on either clock is ambiguous.
    clocks = [(anchors, references, {}, {})]
    original = None
    if references and (origins or ref_origins):
        original = (
            sorted(origins.get(t, t) for t in anchors),
            sorted(ref_origins.get(r, r) for r in references),
        )
        clocks.append((*original, origins, ref_origins))
    choices = {}
    for i, t in enumerate(samples):
        if (
            not clean[i]
            or (grid_uncertain[i] if relative[i] is None else ref_uncertain[i])
            or t in choices
            or ((require_match or len(refs)) and relative[i] is None)
        ):
            choices[t] = {0: 0.0}
            continue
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
        if close:
            choices[t] = {0: 0.0}
            continue
        g = offsets[i] - grid_bias[i]
        ref = relative[i]
        off = g if ref is None else ref - ref_bias[i]
        target = np.clip(-(0.2 * g + 0.8 * off), -35, 35)
        moves = {0: 0.0}
        # A learned pocket must not pull a stroke away from a raw unison.
        raw = offsets[i] if ref is None else ref
        # A refined string contact and its spectral onset may straddle a
        # unison. Both clocks must justify the move before it enters the DP.
        # Maps use absolute source samples, including for a selected passage.
        old = None
        match = mapping[t]
        if t in origins or (match is not None and match in ref_origins):
            previous = origins.get(t, t)
            if match is None:
                old = round(raw + (previous - t) * 1000 / rate, 1)
            else:
                old = (previous - ref_origins.get(match, match)) * 1000 / rate
        # Compare deviations before shrinking the move for splice safety.
        floor = _deadband(rows[i])
        if abs(off) > floor and abs(raw) > floor and (old is None or abs(old) > floor):
            if (
                match is not None
                and original is not None
                and not _unambiguous(
                    origins.get(t, t), ref_origins.get(match, match), *original, margin
                )
            ):
                choices[t] = moves
                continue
            for fraction in (0.35, 0.6, 0.85, 1.0):
                delay = round(float(target) * fraction * rate / 1000)
                risk = join_risk(pos, delay, hits, rate, frames - start)
                if math.isfinite(risk):
                    d = delay * 1000 / rate
                    if old is not None and (
                        abs(old + d) >= abs(old) or abs(raw + d) >= abs(raw)
                    ):
                        continue
                    # Grid cost cannot buy a worse fit to the chosen
                    # reference after accounting for the player's pocket.
                    if ref is not None and abs(off + d) >= abs(off):
                        continue
                    if match is not None and any(
                        not _unambiguous(
                            src.get(t, t),
                            guide.get(match, match),
                            points,
                            beats,
                            margin,
                            delay,
                        )
                        for points, beats, src, guide in clocks
                    ):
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
    if references and any(delays):
        _check_path(shifts, anchors, mapping, clocks, margin)
        # On a stable, repeated guide, the first pass can under-correct a
        # clear slip. Halve the displacement penalty only on existing moves.
        # The original path remains feasible. Neither new edits nor higher
        # splice risk are candidates in this pass.
        alternatives = {}
        if len(levels) > 1:
            for i in _supported(
                rows, levels[-1], relative, ref_bias, clean, ref_uncertain
            ):
                t = samples[i]
                prior = shifts[t]
                if not prior or t in origins or mapping[t] in ref_origins:
                    continue
                ceiling = join_risk(t - start, prior, hits, rate, frames - start)
                raw = relative[i]
                adjusted = raw - ref_bias[i]
                current = prior * 1000 / rate
                costs = {}
                for move, cost in choices[t].items():
                    delta = move * 1000 / rate
                    if move != prior and (
                        move * prior <= 0
                        or abs(adjusted + delta) >= abs(adjusted + current)
                        or abs(raw + delta) > abs(raw + current)
                        or join_risk(t - start, move, hits, rate, frames - start)
                        > ceiling
                    ):
                        continue
                    costs[move] = cost - 0.175 * delta**2
                if len(costs) > 1:
                    alternatives[t] = costs
        if alternatives:
            layers = [
                alternatives.get(t, {d: choices[t][d]}) for t, d in shifts.items()
            ]
            shifts = dict(zip(times, _path(times, layers, rate), strict=True))
            _check_path(shifts, anchors, mapping, clocks, margin)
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
    origins=None,
    ref_origins=None,
    hidden=(),
):
    """Plan with the complete neighborhood, then filter the displayed rows."""
    timing = []
    proposals = plan(
        rows,
        refs,
        rate,
        frames,
        protected,
        start=start,
        require_match=require_match,
        grid=grid,
        origins=origins,
        ref_origins=ref_origins,
        timing_basis=timing,
    )
    writer.writerow(
        [*fields, "matched_sample", "groove_ms", "suggested_samples", *BASIS_FIELDS]
    )
    for row, (match, bias, shift), pattern in zip(rows, proposals, timing, strict=True):
        if hidden and (row["source"], row["sample"]) in hidden:
            continue
        blocked = (
            shift
            and bpm is not None
            and not _playable(row, shift, rate, frames, bpm, grid)
        )
        proposed = 0 if blocked else shift
        detection = "marker" if row.get("evidence") else "unknown"
        if row.get("articulation") in ("bleed", "tail"):
            detection = "secondary"
        located = row.get("uncertainty_ms") not in (None, "") and math.isfinite(
            _deadband(row)
        )
        writer.writerow(
            [
                *row.values(),
                match,
                bias,
                proposed,
                detection,
                "estimated" if located else "unknown",
                pattern,
                "preview_needed" if proposed else "held",
            ]
        )


BASIS_FIELDS = ("detection_basis", "location_basis", "timing_basis", "edit_basis")


PROPOSAL_FIELDS = {
    "confidence": float,
    "uncertainty_ms": float,
    "articulation": str,
    "editable": int,
    "evidence": str,
    "matched_sample": int,
    "groove_ms": float,
    "suggested_samples": int,
    **dict.fromkeys(BASIS_FIELDS, str),
}


def proposal(row):
    return {
        name: convert(row[name]) if row.get(name) else None
        for name, convert in PROPOSAL_FIELDS.items()
    }
