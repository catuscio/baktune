"""Bounded placement of complementary fades around a single timing move."""

import numpy as np
from scipy.signal import butter, sosfiltfilt

from delivery import render_performance
from performance_quality import check_joins
from phase_windows import STRING_BANDS


def _choose(x, rate, bounds, edit, old, instrument):
    """Score the same blend across all channels, in two bands and in mono."""
    frame, delay, width, _ = edit
    lo, hi = bounds
    minimum = min(hi - lo, round(rate * 0.005))
    if minimum < round(rate * 0.003):
        return edit
    # Keep original (undelayed) handles, even for large displacements. The
    # search never uses unrelated audio between two distant source positions.
    context = round(rate * 0.020)
    low, high = STRING_BANDS.get(instrument, (45, 180))
    sos = butter(2, (low, high), fs=rate, btype="bandpass", output="sos")
    pad = round(rate * 0.08)

    def arm(offset):
        start, end = lo - offset, hi - offset
        a, b = max(0, start - pad), min(len(x), end + pad)
        raw = x[a:b]
        focused = sosfiltfilt(sos, raw, axis=0)
        bank = np.column_stack((raw, focused))
        if x.shape[1] > 1:
            bank = np.column_stack((bank, raw.mean(axis=1), focused.mean(axis=1)))
        index = np.arange(start - a - context, end - a + context)
        return bank.take(index, axis=0, mode="clip")

    u, v = arm(old), arm(delay)
    if not np.any(u) and not np.any(v) and lo <= frame <= hi - width:
        return edit
    # Avoid repeating or skipping a dry span when there is room for both
    # arms. Short blends are preferable to cutting a neighbouring attack.
    available = hi - lo
    overlap = min(available, abs(delay - old))
    lengths = {min(available, round(rate * ms / 1000)) for ms in (5, 8, 13, 19, 25)}
    if minimum < overlap <= round(rate * 0.05):
        lengths.add(overlap)
        lengths.add(min(available, overlap + minimum))
    if 0 < delay - old <= min(available, width):
        # If the original map has no repeated dry span, do not introduce one
        # to reduce cancellation. Recompute the constrained blend instead.
        lengths = {n for n in lengths if n >= delay - old}
    best = (float("inf"), frame, width)
    for size in sorted(lengths):
        starts = np.unique(np.linspace(0, available - size, 19, dtype=int))
        # Estimate cancellation in short and long windows including the
        # adjacent dry samples. Only ranking uses a subsample of the signal.
        depth = np.zeros(len(starts))
        total = np.zeros(len(starts))
        for seconds in (0.010, 0.026):
            n = round(rate * seconds)
            points = np.linspace(0, n - 1, min(n, 241), dtype=int) + (size - n) // 2
            f = np.clip(points / (size - 1), 0, 1)
            weight = (0.5 - 0.5 * np.cos(np.pi * f))[None, :, None]
            indices = starts[:, None] + points + context
            a, b = u[indices], v[indices]
            loss = (weight * (1 - weight) * (a - b) ** 2).mean(axis=1)
            power = ((1 - weight) * a**2 + weight * b**2).mean(axis=1)
            cancellation = loss / (power + 10**-6.5)
            depth = np.maximum(depth, np.max(cancellation, axis=1))
            total += cancellation.mean(axis=1) + 2 * np.sqrt(loss.mean(axis=1))
        time = np.abs((starts + lo + size / 2) - (frame + width / 2)) / rate
        scores = depth + 0.1 * total + 0.2 * time + 0.015 * minimum / size
        if size < overlap and abs(delay - old) <= min(available, round(rate * 0.05)):
            # An increase exposes a duplicate dry span. Prefer covering it in
            # the blend unless that would cause substantial cancellation.
            scores += 0.55 if delay > old else 0.08
        index = int(np.argmin(scores))
        best = min(best, (float(scores[index]), int(starts[index] + lo), size))
    _, position, length = best
    return [position, delay, length, "linear_sum"]


def _placement(x, edits, rate, hits, instrument, target):
    """Keep the delay, zero return, source order and original ownership bounds."""
    if len(edits) != 2 or edits[1][1] != 0 or any(e[3] != "linear_sum" for e in edits):
        return edits
    left, right = edits
    delay = left[1]
    if (
        not delay
        or not left[0] + left[2] <= target + delay < right[0]
        or not left[0] + left[2] <= target < right[0]
        or left[0] - max(0, delay) < 0
        or right[0] + right[2] - min(0, delay) > len(x)
    ):
        return edits
    # An onset seen by several microphones is one physical action. Avoid
    # splitting that cluster, including the first cycles following the attack.
    hits = np.asarray(hits, dtype=np.int64)
    pre = round(rate * 0.004)
    post = round(rate * 0.018)
    cluster = hits[(hits >= target - 2 * pre) & (hits <= target + post)]
    first = int(cluster.min(initial=target))
    last = int(cluster.max(initial=target))
    earlier, later = hits[hits < first], hits[hits > last]
    early, late = min(0, delay), max(0, delay)
    before = max(left[0], int(earlier.max()) + post + late) if len(earlier) else left[0]
    after = right[0] + right[2]
    if len(later):
        after = min(after, int(later.min()) - pre + early)
    # For a dense fill, retain a smaller attack guard before giving up.
    end = first - 2 * pre + early
    begin = last + post + late
    if end - before < 0.005 * rate and len(earlier):
        before = max(left[0], int(earlier.max()) + round(0.012 * rate) + late)
        end = first - round(0.003 * rate) + early
    if after - begin < 0.005 * rate and len(later):
        begin = last + round(0.012 * rate) + late
        after = min(right[0] + right[2], int(later.min()) - round(0.003 * rate) + early)
    return [
        _choose(x, rate, (before, end), left, 0, instrument),
        _choose(x, rate, (begin, after), right, delay, instrument),
    ]


def _prefer(trial, current):
    """Keep the existing placement when a tradeoff needs musical judgment."""
    if trial["status"] == "UNKNOWN":
        return False
    original = set(current["warnings"])
    added = set(trial["warnings"]) - original
    # A requested shift can shorten the distance to the next note. Keeping
    # both attacks is preferable to hiding one under a blend. Still flag it.
    if original & {"attack", "skip", "repeat"}:
        added.discard("spacing")
    if added:
        return False
    for name in ("phase", "decay"):
        after, before = trial[name], current[name]
        if after["status"] == "N/A":
            continue
        if after["status"] == "UNKNOWN" and before["status"] != "UNKNOWN":
            return False
        if after["flags"] > before["flags"]:
            return False
        if (
            after["flags"]
            and after["worst"]["change_db"] < before["worst"]["change_db"]
        ):
            return False
    return trial["newFullScale"] <= current["newFullScale"]


def refine(
    x,
    edits,
    rate,
    hits,
    instrument,
    target,
    *,
    groups=None,
    tempo=120,
    start=0,
    with_audio=False,
):
    """Compare two measured placements. Keep the shift and both ownership limits.

    For the player, return the actual checked samples and their evidence. Avoid
    re-rendering or re-measuring the chosen version for playback.
    """
    if len(edits) != 2 or not edits[0][1] or edits[1][1]:
        raise ValueError("Expected one movement and a return to zero delay")
    intent = {"source": start + target, "destination": start + target + edits[0][1]}
    events = np.asarray(hits, dtype=np.int64)

    def inspect(proposal):
        rendered = render_performance(x, proposal)
        report = check_joins(
            x,
            rendered,
            proposal,
            rate,
            tempo,
            events,
            groups or {},
            instrument,
            start=start,
            intent=intent,
        )
        return rendered, report

    audio, evidence = inspect(edits)
    alternative = (
        _placement(x, edits, rate, events, instrument, target) if len(events) else edits
    )
    selected = edits
    if alternative != edits:
        candidate, review = inspect(alternative)
        if _prefer(review, evidence):
            selected, audio, evidence = alternative, candidate, review
    if with_audio:
        return selected, audio, evidence
    return selected
