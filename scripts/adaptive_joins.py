"""Bounded placement of correlation-aware fades around a single timing move."""

from functools import lru_cache

import numpy as np
from scipy.ndimage import uniform_filter1d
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


def _fade_power(f):
    """Raised-cosine mix and squared normalization for all three render curves."""
    weight = 0.5 - 0.5 * np.cos(np.pi * f)
    norm2 = (1 - weight) ** 2 + weight**2
    return weight, np.stack((np.ones_like(f), 1 / np.sqrt(norm2), 1 / norm2))


@lru_cache(maxsize=12)
def _low_kernel(rate):
    """Rows of zero-phase bass and midrange filters over a 12 ms window.

    A time-varying crossfade can move energy across the low band edge.
    Filtering the dry arms alone misses that modulation. Apply the filter
    *after* mixing, on a reduced grid, to score all placements together.
    Only this ranking step uses reduced-rate samples.
    """
    step = max(1, round(rate / 3600))
    length = round(0.030 * rate / step)
    subrate = rate / step
    low = butter(3, (40, 205), fs=subrate, btype="bandpass", output="sos")
    mid = butter(3, (265, 1150), fs=subrate, btype="bandpass", output="sos")
    unit = np.zeros(4 * length + 1)
    unit[2 * length] = 1
    impulse = np.stack([sosfiltfilt(low, unit), sosfiltfilt(mid, unit)])
    offsets = np.arange(-length, length + 1)
    # Keep the full reduced grid so midrange cycles cannot alias to DC.
    samples = np.arange(-round(0.006 * subrate), round(0.006 * subrate) + 1)
    kernel = (
        impulse[:, 2 * length + samples[:, None] - offsets[None, :]]
        .reshape(2 * len(samples), -1)
        .copy()
    )
    return step, kernel, offsets * step, samples * step


def _deviation(measured, expected):
    # Compare ratios in log power, with a -80 dB floor. Favour a shallow
    # dip over a comparable boost, especially on a single microphone.
    delta = np.log((measured + 1e-8) / (expected + 1e-8))
    return np.maximum(-delta, 1.75 * delta)


# Both arms commonly use the same lengths. Cache only the bounded scoring
# grids, never the full-rate handles, rendered audio or source-dependent scores.
@lru_cache(maxsize=12)
def _low_fade(rate, size):
    _, _, offsets, samples = _low_kernel(rate)
    points = size // 2 + offsets
    weight, gains = _fade_power(np.clip(points / (size - 1), 0, 1))
    output, _ = _fade_power(np.clip((size // 2 + samples) / (size - 1), 0, 1))
    return points, weight, np.sqrt(gains), output


def _low_changes(rate, starts, context, size, u, v):
    _, kernel, _, samples = _low_kernel(rate)
    points, weight, gains, output = _low_fade(rate, size)
    idx = starts[:, None] + context + points
    a, b = u[idx], v[idx]
    wave = (1 - weight[None, :, None]) * a + weight[None, :, None] * b

    def filtered(y):
        # Use one matrix product for all placements and curves. Each column
        # is still one complete channel, with the same temporal dot product.
        # Keep mono on its vector path and cap temporary packing for large kits.
        if 1 < y.shape[-1] <= 16:
            packed = np.moveaxis(y, -2, 0).reshape(y.shape[-2], -1)
            rows = (kernel @ packed).reshape(len(kernel), *y.shape[:-2], y.shape[-1])
            rows = np.moveaxis(rows, 0, -2)
        else:
            rows = kernel @ y
        np.square(rows, out=rows)
        return rows.reshape(*y.shape[:-2], 2, len(samples), y.shape[-1])

    weight = output[None, None, :, None]
    expected = ((1 - weight) * filtered(a) + weight * filtered(b)).mean(axis=2)
    real = filtered(wave[None, :, :, :] * gains[:, None, :, None]).mean(axis=3)
    band_cost = _deviation(real, expected).max(axis=3)
    # The narrower midrange check supplements the full-rate mid band.
    # Allow the equivalent of 1 dB of disagreement at its edges.
    return np.maximum(band_cost[:, :, 0], band_cost[:, :, 1] - np.log(10) / 10)


@lru_cache(maxsize=24)
def _rank_fade(n, size):
    points = np.linspace(0, n - 1, min(n, 241), dtype=int) + (size - n) // 2
    ramp, gains = _fade_power(np.clip(points / (size - 1), 0, 1))
    return points, ramp[None, :, None], gains


def _candidates(x, rate, bounds, edit, old, instrument):
    """Shortlist placements shared across all bands, channels and the mono sum."""
    frame, delay, width, _ = edit
    lo, hi = bounds
    minimum = min(hi - lo, round(rate * 0.005))
    if minimum < round(rate * 0.003):
        return [(0.0, edit)]
    # Keep original (undelayed) handles, even for large displacements. The
    # search never uses unrelated audio between two distant source positions.
    context = round(rate * 0.035)
    channels = x.shape[1] + int(x.shape[1] > 1)
    filters = _bands(rate, instrument)
    pad = round(rate * 0.08)

    def bank_for(start, end):
        a, b = max(0, start - pad), min(len(x), end + pad)
        raw = x[a:b]
        if x.shape[1] > 1:
            raw = np.column_stack((raw, raw.mean(axis=1)))
        # Keep each filter's original padding and operation order. Copy
        # only the requested span into the bank before filtering the next
        # band, so padded outputs do not accumulate with the filter count.
        first = start - a - context
        stop = end - a + context
        bank = np.empty(
            (stop - first, channels * (2 + len(filters))),
            dtype=np.result_type(raw, np.float64),
        )
        clipped = first < 0 or stop > len(raw)
        index = np.arange(first, stop) if clipped else None

        def keep(block, data):
            dest = bank[:, block * channels : (block + 1) * channels]
            if index is None:
                dest[:] = data[first:stop]
            else:
                dest[:] = data.take(index, axis=0, mode="clip")

        keep(0, raw)
        for i, sos in enumerate(filters, 1):
            keep(i, sosfiltfilt(sos, raw, axis=0))
        # Two boxes make a triangular anti-alias filter. Keep it centred
        # for even widths so the dry and rendered clocks still agree.
        hop, *_ = _low_kernel(rate)
        smooth = uniform_filter1d(
            uniform_filter1d(raw, size=hop, axis=0),
            size=hop,
            axis=0,
            origin=-1 if hop % 2 == 0 else 0,
        )
        keep(1 + len(filters), smooth)
        return bank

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
    low_u, low_v = u[:, -channels:], v[:, -channels:]
    u, v = u[:, :-channels], v[:, :-channels]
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
            points, weight, gains = _rank_fade(n, size)
            indices = starts[:, None] + points + context
            a, b = u[indices], v[indices]
            # Squared blend contains 2 f (1-f) a b, the local cross-
            # correlation term. Compare against interpolated dry power.
            # Coherent arms favour unity sum; independent arms equal power.
            # Penalize both boosts and nulls, even on a single microphone.
            power = (
                np.einsum("j,ijk,ijk->ik", 1 - weight.ravel(), a, a)
                + np.einsum("j,ijk,ijk->ik", weight.ravel(), b, b)
            ) / len(points)
            # Advanced indexing made private copies of both arms. Reuse
            # them once dry power has been measured, without touching x.
            a *= 1 - weight
            b *= weight
            a += b
            np.square(a, out=a)
            measured = (gains @ a).transpose(1, 0, 2) / len(points)
            del a, b
            error = _deviation(measured, power)
            depth = np.maximum(depth, error.max(axis=2))
            total += error.mean(axis=2)
        low_error = _low_changes(rate, starts, context, size, low_u, low_v)
        depth = np.maximum(depth, low_error)
        total += low_error
        time = np.abs((starts + lo + size / 2) - (frame + width / 2)) / rate
        scores = depth + 0.1 * total + 0.2 * time + 0.015 * minimum / size
        if size < overlap and abs(delay - old) <= min(available, round(rate * 0.05)):
            # An increase exposes a duplicate dry span. Prefer covering it in
            # the blend unless that would cause substantial cancellation.
            scores += 0.55 if delay > old else 0.08
        for curve, row in zip(curves, scores, strict=True):
            # Check the shortlisted positions for a centre null and
            # for full-scale peaks missed by the subsampled ranking.
            fade_left, fade_right = envelope(size, curve)
            mid = slice(size // 4, size - size // 4)
            accepted = None
            for index in np.argsort(row, kind="stable")[:4]:
                pos = int(starts[index] + lo)
                left = x[pos - old : pos - old + size]
                right = x[pos - delay : pos - delay + size]
                y = (fade_left * left + fade_right * right).astype(x.dtype)
                if y.min() < -1 or y.max() >= 1:
                    continue
                dry = np.minimum(
                    np.mean(left[mid] ** 2, axis=0), np.mean(right[mid] ** 2, axis=0)
                )
                null = np.any(
                    (dry > 1e-7) & (np.mean(y[mid] ** 2, axis=0) < 0.25 * dry)
                )
                option = (
                    float(row[index]) + 1.5 * int(null),
                    [pos, delay, size, curve],
                )
                if accepted is None or accepted[0] > option[0]:
                    accepted = option
                if not null:
                    break
            if accepted is not None:
                options.append(accepted)
    return options or [(0.0, edit)]


def _joint(left, right, rate, backups=None):
    """Avoid a short dry island between two individually plausible blends."""

    def cost(pair):
        (a, enter), (b, leave) = pair
        dry = leave[0] - enter[0] - enter[2]
        # Preserve early sustain. In dense passages, two long fades can
        # otherwise cover nearly the entire note between protected attacks.
        short = max(0, 1 - dry / (0.060 * rate))
        return a + b + 0.25 * short**2

    pairs = [(a, b) for a in left for b in right]
    best = min(pairs, key=cost)
    (_, enter), (_, leave) = best
    if backups is not None:
        # Keep at most one near-tie for changing the entry, the exit or
        # both. Change the centre by half the local measurement window
        # so a new option explores genuinely different material.
        def separate(a, b):
            return a == b or abs((a[0] + a[2] / 2) - (b[0] + b[2] / 2)) >= round(
                0.006 * rate
            )

        closest = {}
        limit = cost(best) + 0.30
        for pair in pairs:
            (_, first), (_, last) = pair
            changed = first != enter, last != leave
            penalty = cost(pair)
            if not separate(first, enter) or not separate(last, leave):
                continue
            if not any(changed) or penalty > limit:
                continue
            if changed not in closest or penalty < closest[changed][0]:
                closest[changed] = penalty, [first, last]
        backups.extend(option for _, option in sorted(closest.values()))
    return [enter, leave]


def _placement(x, edits, rate, hits, instrument, target, backups=None):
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
        backups,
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
    """Compare bounded placements. Keep the shift and both ownership limits.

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
        # A plan-only request needs the full verification, but the checked
        # render can be released before scoring another placement.
        return (rendered if with_audio else None), report

    audio, evidence = inspect(edits)
    backups = []
    alternative = (
        _placement(x, edits, rate, events, instrument, target, backups)
        if len(events)
        else edits
    )
    selected = edits
    unmeasured = False
    if alternative != edits:
        candidate, review = inspect(alternative)
        # The original can pass while the best-scoring placement has
        # insufficient energy. Check the existing near-ties in that case too.
        unmeasured = review["status"] == "UNKNOWN"
        if _prefer(review, evidence):
            selected, audio, evidence = alternative, candidate, review
        del candidate
    if (
        unmeasured
        or evidence["status"] == "UNKNOWN"
        or set(evidence["warnings"])
        & {
            "tail",
            "phase",
            "decay",
            "attack",
            "peak",
        }
    ):
        # A quiet fade can have too little support to evaluate its decay.
        # A nearby placement must pass the complete independent check.
        for option in backups:
            if option == edits:
                continue
            candidate, review = inspect(option)
            if review["status"] == "PASS" and _prefer(review, evidence):
                selected, audio, evidence = option, candidate, review
                break
            del candidate
    # A simultaneous change can leave one seam too quiet to measure.
    # Repair the verified null alone, retaining the original gain law
    # and opposite seam. Keep every risk gate and all weak-tail evidence.
    if (
        unmeasured
        and selected == edits
        and instrument == "drums"
        and x.shape[1] > 1
        and evidence["status"] == "REVIEW"
        and set(evidence["warnings"]) == {"tail", "decay"}
        and evidence["decay"]["flags"]
        and evidence["decay"]["worst"]["change_db"] < -6
    ):
        seam = evidence["decay"]["worst"]["frame"]
        side = 0 if seam == edits[0][0] else 1
        seen = {tuple(edits[side][:3])}
        for pair in [alternative, *backups]:
            position = tuple(pair[side][:3])
            if position in seen:
                continue
            seen.add(position)
            option = list(edits)
            option[side] = [*position, edits[side][3]]
            candidate, review = inspect(option)
            if (
                _prefer(review, evidence)
                and "tail" not in review["warnings"]
                and review["decay"]["flags"] < evidence["decay"]["flags"]
                and review["decay"]["weak"] <= evidence["decay"]["weak"]
                and review["decay"]["incomplete"] <= evidence["decay"]["incomplete"]
            ):
                selected, audio, evidence = option, candidate, review
                break
            del candidate
    if with_audio:
        return selected, audio, evidence
    return selected
