"""Bounded placement of correlation-aware fades around a single timing move."""

from functools import lru_cache

import numpy as np
from scipy.signal import butter, sosfiltfilt

from core.audio import envelope
from delivery import render_performance
from performance_quality import check_joins
from phase_windows import STRING_BANDS


def join_risk(target, delay, hits, rate, frames):
    """Cheap geometry cost for the planner. Positive delay moves a hit later.

    All positions are local samples. Include the target in sorted hits. Within
    8 ms, microphones can describe the same action. Reserve the same handles as
    group_edits and require room for both fade arms and the attack guards.
    A finite score is only a prior, never a substitute for render checks.
    """
    if not delay:
        return 0.0
    margin = round(rate * 0.065) + round(rate * 0.025) + abs(delay)
    if target - margin < max(0, delay) or target + margin > frames + min(0, delay):
        return float("inf")
    hits = np.asarray(hits)
    radius = round(rate * 0.008)
    i = hits.searchsorted(target - radius)
    j = hits.searchsorted(target + radius, side="right")
    first = min(target, hits[i]) if i < j else target
    last = max(target, hits[j - 1]) if i < j else target
    gap = margin
    if i:
        gap = min(gap, first - hits[i - 1])
    if j < len(hits):
        gap = min(gap, hits[j] - last)
    available = gap - abs(delay) - round(rate * 0.026)
    if available < max(round(rate * 0.005), abs(delay)):
        return float("inf")
    return float(min(1, max(0, 1 - available / (rate * 0.050))))


@lru_cache(maxsize=12)
def _bands(rate, instrument):
    # Limit the upper cymbal band on lower sample rates.
    bands = [(45, 180), (250, 2500), (5000, 15000)]
    if instrument in STRING_BANDS:
        bands.append(STRING_BANDS[instrument])
    return [
        butter(2, (lo, min(hi, rate * 0.47)), fs=rate, btype="bandpass", output="sos")
        for lo, hi in bands
        if lo < rate * 0.47
    ]


def _candidates(x, rate, bounds, edit, old, instrument):
    """Shortlist placements shared across all bands, channels and the mono sum."""
    frame, delay, width, _ = edit
    lo, hi = bounds
    minimum = min(hi - lo, round(rate * 0.005))
    if minimum < round(rate * 0.003):
        return [(0.0, edit)]
    # Keep original (undelayed) handles, even for large displacements. The
    # search never uses unrelated audio between two distant source positions.
    context = round(rate * 0.020)
    filters = _bands(rate, instrument)
    pad = round(rate * 0.08)

    def bank_for(start, end):
        a, b = max(0, start - pad), min(len(x), end + pad)
        raw = x[a:b]
        if x.shape[1] > 1:
            raw = np.column_stack((raw, raw.mean(axis=1)))
        bank = np.column_stack(
            [raw, *(sosfiltfilt(sos, raw, axis=0) for sos in filters)]
        )
        index = np.arange(start - a - context, end - a + context)
        return bank.take(index, axis=0, mode="clip")

    if abs(delay - old) <= pad:
        # The two arms overlap. Filter once so both receive identical
        # samples at overlapping source positions, including filter tails.
        offset = max(delay, old)
        bank = bank_for(lo - offset, hi - min(delay, old))
        size = hi - lo + 2 * context
        u = bank[offset - old : offset - old + size]
        v = bank[offset - delay : offset - delay + size]
    else:
        u, v = bank_for(lo - old, hi - old), bank_for(lo - delay, hi - delay)
    if not np.any(u) and not np.any(v) and lo <= frame <= hi - width:
        return [(0.0, edit)]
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
    options = []
    curves = ("linear_sum", "half", "power")
    for size in sorted(lengths):
        starts = np.unique(np.linspace(0, available - size, 19, dtype=int))
        # Estimate cancellation in short and long windows including the
        # adjacent dry samples. Only ranking uses a subsample of the signal.
        depth = np.zeros((len(curves), len(starts)))
        total = np.zeros((len(curves), len(starts)))
        for seconds in (0.010, 0.026):
            n = round(rate * seconds)
            points = np.linspace(0, n - 1, min(n, 241), dtype=int) + (size - n) // 2
            f = np.clip(points / (size - 1), 0, 1)
            weight = (0.5 - 0.5 * np.cos(np.pi * f))[None, :, None]
            indices = starts[:, None] + points + context
            a, b = u[indices], v[indices]
            # Squared blend contains 2 f (1-f) a b, the local cross-
            # correlation term. Compare against interpolated dry power.
            # Coherent arms favour unity sum; independent arms equal power.
            # Penalize both boosts and nulls, even on a single microphone.
            blend = ((1 - weight) * a + weight * b) ** 2
            power = (
                np.einsum("j,ijk,ijk->ik", 1 - weight.ravel(), a, a)
                + np.einsum("j,ijk,ijk->ik", weight.ravel(), b, b)
            ) / len(f)
            norm2 = (1 - f) ** 2 + f**2
            gains = np.stack((np.ones_like(f), 1 / np.sqrt(norm2), 1 / norm2))
            measured = (gains @ blend).transpose(1, 0, 2) / len(f)
            error = np.abs(measured - power) / (power + 10**-6.5)
            depth = np.maximum(depth, error.max(axis=2))
            total += error.mean(axis=2)
        time = np.abs((starts + lo + size / 2) - (frame + width / 2)) / rate
        scores = depth + 0.1 * total + 0.2 * time + 0.015 * minimum / size
        if size < overlap and abs(delay - old) <= min(available, round(rate * 0.05)):
            # An increase exposes a duplicate dry span. Prefer covering it in
            # the blend unless that would cause substantial cancellation.
            scores += 0.55 if delay > old else 0.08
        for curve, row in zip(curves, scores, strict=True):
            index = int(np.argmin(row))
            pos = int(starts[index] + lo)
            if curve != "linear_sum":
                # Ranking is subsampled. Check every sample before allowing
                # an amplified curve, including peaks between ranking points.
                a, b = envelope(size, curve)
                y = (
                    a * x[pos - old : pos - old + size]
                    + b * x[pos - delay : pos - delay + size]
                ).astype(x.dtype)
                if y.min() < -1 or y.max() >= 1:
                    continue
            options.append((float(row[index]), [pos, delay, size, curve]))
    return options


def _joint(left, right, rate):
    """Avoid a short dry island between two individually plausible blends."""

    def cost(pair):
        (a, enter), (b, leave) = pair
        dry = leave[0] - enter[0] - enter[2]
        # Preserve early sustain. In dense passages, two long fades can
        # otherwise cover nearly the entire note between protected attacks.
        short = max(0, 1 - dry / (0.060 * rate))
        return a + b + 0.25 * short**2

    (_, enter), (_, leave) = min(((a, b) for a in left for b in right), key=cost)
    return [enter, leave]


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
    return _joint(
        _candidates(x, rate, (before, end), left, 0, instrument),
        _candidates(x, rate, (begin, after), right, delay, instrument),
        rate,
    )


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
