"""Robust local timing tendencies and an experimental perceptual landmark."""

from bisect import bisect_right
from collections import Counter, defaultdict
from statistics import median

import numpy as np


def _groups(keys, offsets):
    """Only admissible observations can vote for another attack."""
    groups = defaultdict(list)
    for i, key in enumerate(keys):
        if offsets[i] is not None:
            groups[key].append(i)
    return groups.values()


def _local(groups, offsets):
    for ids in groups:
        if len(ids) < 4:
            continue
        for j, i in enumerate(ids):
            peers = [offsets[k] for k in ids[max(0, j - 8) : j + 9] if k != i]
            center = median(peers)
            mad = median(abs(p - center) for p in peers)
            yield i, max(-40, min(40, center)), mad, peers


def pockets(keys, offsets):
    """Single-level estimator retained for research comparisons."""
    result = [0.0] * len(keys)
    for i, center, mad, _peers in _local(_groups(keys, offsets), offsets):
        if mad <= 12:
            result[i] = center
    return result


def groupings(rows, grid=None):
    """Work from broad to specific. Never pool different meters."""
    broad, beats, sections = [], [], []
    for row in rows:
        segment = meter = None
        if grid is not None:
            segment = grid.bars[bisect_right(grid.bars, int(row["bar"])) - 1]
            _, top, bottom, _ = grid.points[segment]
            meter = top, bottom
        key = row["source"], meter, row["sub"]
        beat = key, row.get("beat")
        broad.append(key)
        beats.append(beat)
        sections.append((key, row.get("beat"), segment, row.get("section")))
    levels = [broad]
    if not any(r.get("beat") is not None for r in rows):
        return levels
    levels.append(beats)
    if (grid is not None and len(grid.bars) > 1) or any("section" in r for r in rows):
        levels.append(sections)
    return levels


def _near_mode(center, mad, peers, value):
    """Do not average away a second common timing or natural jitter."""
    gap = abs(value - center)
    if gap <= 7:
        # The planner already protects these. A zero center is meaningful.
        return False
    if gap <= max(7 + min(4, mad), 3 * mad):
        return True
    near = sum(abs(value - p) <= 7 for p in peers)
    if near * 3 >= len(peers):
        return True
    # Short alternating grooves can have only one other occurrence of
    # the minority timing. Veto only when there are two clear clusters.
    return (
        near > 0
        and 3 * (near + 1) >= len(peers) + 1
        and gap > 14
        and all(min(abs(p - value), abs(p - center)) <= 3 for p in peers)
    )


def _short_repeats(groups, keys, offsets, bars, extended):
    """Locate short recurring rhythms, including two backbeats per bar."""

    def context(ids):
        key = keys[ids[0]]
        return key[0], key[2:]

    def signature(ids):
        return context(ids), tuple(bars[i] for i in ids)

    counts = Counter(context(ids) for ids in groups if len(ids) >= 2)
    repeats = Counter(signature(ids) for ids in groups if 2 <= len(ids) <= 3)
    for ids in groups:
        if 2 <= len(ids) <= 3 and (
            extended[ids[0]]
            or counts[context(ids)] >= 3
            or (bars[ids[0]] is not None and repeats[signature(ids)] >= 2)
        ):
            for i in ids:
                yield i, [offsets[k] for k in ids if k != i]


def _grid_guard(levels, offsets, bars, bias, uncertain):
    """A bare grid supplies no evidence that normal local drift is a slip."""
    if len(levels) == 1:
        return
    repeats = Counter(
        k for k, v in zip(levels[1], offsets, strict=True) if v is not None
    )
    counts = [repeats[key] for key in levels[1]]
    for ids in _groups(levels[0], offsets):
        if len(ids) < 4 or all(counts[i] == 1 for i in ids):
            for i in ids:
                if counts[i] == 1:
                    uncertain[i] = True
    # A two-bar fill can drift as a whole. Without a guide only compare its
    # two occurrences if at least two beat positions reproduce the phrase.
    segments = [(k[0], k[2:]) for k in levels[-1]]
    for ids in _groups(segments, offsets):
        seen = {bars[i] for i in ids}
        if None in seen or len(seen) >= 3:
            continue
        positions = defaultdict(list)
        for i in ids:
            positions[levels[-1][i]].append(i)
        repeated = [
            group
            for group in positions.values()
            if len(group) == 2 and bars[group[0]] != bars[group[1]]
        ]
        consistent = sum(abs(offsets[a] - offsets[b]) <= 9 for a, b in repeated)
        supported = {i for pair in repeated for i in pair} if consistent >= 2 else set()
        for i in ids:
            if i not in supported:
                uncertain[i] = True
    # Require an outlier both in the immediate musical context and among
    # nearby strikes on the same source. A second voice can only veto a
    # correction, never supply another voice's offset or open a blocked move.
    sections = [k[2:] for k in levels[2]] if len(levels) > 2 else [None] * len(offsets)
    sources = [
        (section, key[0]) for section, key in zip(sections, levels[0], strict=True)
    ]
    errors = [
        abs(v - b) if v is not None else None
        for v, b in zip(offsets, bias, strict=True)
    ]
    # Compare against other occurrences within this exact section and beat.
    same = {}
    for ids in _groups(levels[-1], offsets):
        if len({bars[i] for i in ids}) >= 5:
            for j, i in enumerate(ids):
                same[i] = ids, j
    # The source must pass the same short-window veto in isolation.
    # A second voice can otherwise dilute the four-neighbour jitter.
    windows = [(sources, 4), (sources, 8)]
    if len(set(sources)) > 1:
        windows.append((sections, 4))
    for keys, radius in windows:
        for ids in _groups(keys, errors):
            if len({bars[i] for i in ids}) < 4:
                continue
            for j, i in enumerate(ids):
                if uncertain[i] or errors[i] <= 7:
                    continue
                near = ids[max(0, j - radius) : j + radius + 1]
                jitter = median(errors[k] for k in near if k != i)
                # A slip should stand apart from its neighbours. If the
                # phrase bends the same way it may be intentional drift.
                direction = 1 if offsets[i] > bias[i] else -1
                adjacent = ids[max(0, j - 1) : j] + ids[j + 1 : j + 2]
                contrast = errors[i] - max(
                    direction * (offsets[k] - bias[k]) for k in adjacent
                )
                if jitter >= 4 and (contrast <= 10 or errors[i] <= 21):
                    uncertain[i] = True
                    continue
                if errors[i] > 3 * jitter and (counts[i] >= 4 or jitter <= 7):
                    continue
                uncertain[i] = True
                # A record excursion with two corroborating neighbours can
                # clear a lower jitter threshold. Require agreement both
                # before and after subtracting the learned pocket.
                if (
                    i not in same
                    or len(adjacent) < 2
                    or contrast <= 21
                    or errors[i] <= max(21, 2 * jitter)
                ):
                    continue
                value = offsets[i] * direction
                if (
                    value <= 14
                    or value - max(offsets[k] * direction for k in adjacent) <= 7
                ):
                    continue
                sequence, pos = same[i]
                peers = sequence[max(0, pos - 8) : pos] + sequence[pos + 1 : pos + 9]
                # The local vote needs four distinct other bars. Duplicate
                # placements or unnumbered bars cannot prove recurrence.
                seen = {bars[i], *(bars[k] for k in peers)}
                if None in seen or len(seen) < 5 or len(seen) != len(peers) + 1:
                    continue
                if value - max(offsets[k] * direction for k in peers) > 7:
                    uncertain[i] = False


def tendencies(levels, offsets, *, bars=None, grid_only=False):
    """Estimate the narrowest supported center without the current attack.

    Use broad evidence only when repeated positions agree. Missing evidence
    in a whole performance calls for keeping a rare hit. Short selections
    retain direct guide comparisons when no pattern is established.
    """
    bias = [0.0] * len(offsets)
    uncertain = [False] * len(offsets)
    if bars is None:
        bars = [None] * len(offsets)
    coverage = defaultdict(set)
    placements = defaultdict(set)
    if len(levels) > 1:
        for i, (key, beat) in enumerate(levels[1]):
            if offsets[i] is not None:
                coverage[key[:2]].add(bars[i])
                placements[key].add(beat)
    extended = [len(coverage[key[:2]]) >= 4 for key in levels[0]]
    for level, keys in enumerate(levels):
        groups = _groups(keys, offsets)
        if not level:
            for ids in groups:
                if len(ids) < 4:
                    for i in ids:
                        uncertain[i] = extended[i]
        for i, center, mad, peers in _local(groups, offsets):
            bias[i] = 0.0 if mad > 12 else center
            uncertain[i] = mad > 12
            if level:
                uncertain[i] |= _near_mode(center, mad, peers, offsets[i])
            elif extended[i]:
                # Borrow a subdivision center only across several beats.
                # Require a two-thirds consensus and twice the usual
                # margin both before and after accounting for that center.
                residual = offsets[i] - center
                uncertain[i] |= (
                    len(placements[keys[i]]) < 3
                    or mad > 4
                    or abs(offsets[i]) <= 14
                    or abs(residual) <= 14
                    or residual * offsets[i] <= 0
                    or 3 * sum(abs(v - center) <= 7 for v in peers) < 2 * len(peers)
                )
        if not level:
            continue
        for i, peers in _short_repeats(groups, keys, offsets, bars, extended):
            value = offsets[i]
            if len(peers) == 2 and abs(peers[0] - peers[1]) <= 7:
                bias[i] = max(-40, min(40, sum(peers) / 2))
                uncertain[i] = abs(value - bias[i]) <= 9
            elif min(abs(value - p) for p in peers) <= 7:
                uncertain[i] = True
            elif len(peers) == 1:
                # A pair cannot resolve a tie, or justify pulling an attack
                # away from the guide. Preserve the closer one. Limit the
                # other correction to the nearer of its peer and the guide.
                peer = peers[0]
                if abs(value) <= abs(peer) + 7 or abs(value - peer) <= 14:
                    uncertain[i] = True
                elif not extended[i] or not uncertain[i]:
                    bias[i] = max(-40, min(40, peer)) if peer * value > 0 else 0.0
                    uncertain[i] = False
    if grid_only:
        _grid_guard(levels, offsets, bars, bias, uncertain)
    return bias, uncertain


def p_center(audio, rate, sample):
    """Experimental positive energy-rise centroid, never an edit coordinate."""
    x = np.asarray(audio[sample : sample + round(0.06 * rate)], dtype=float)
    hop = max(1, round(0.002 * rate))
    n = len(x) // hop
    if not n:
        return sample
    energy = np.sqrt(np.mean(x[: n * hop].reshape(n, -1) ** 2, axis=1))
    weights = np.maximum(0, np.diff(energy, prepend=0))
    return (
        sample + round(float(np.average(np.arange(n) * hop, weights=weights)))
        if weights.any()
        else sample
    )
