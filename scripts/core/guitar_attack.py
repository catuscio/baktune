"""Optional guitar-only verification of early noisy threshold crossings."""

import numpy as np


def refine(x, rate, points, style):
    """Require a sustained energy rise before accepting an isolated early spike.

    Apply to detected guitar coordinates before window ownership. Never delete
    a candidate or change slow-technique landmarks. Keep prior timing if
    the previous note is too loud to establish a clear noise floor.
    """
    if style not in {"strum", "picked", "arpeggio"}:
        return list(points)
    step = max(1, round(rate * 0.001))
    result = []
    for i, p in enumerate(points):
        if (
            p < 9 * step
            or p + 17 * step > len(x)
            or (i + 1 < len(points) and points[i + 1] - p <= 20 * step)
        ):
            result.append(p)
            continue
        raw = np.asarray(x[p - 9 * step : p + 17 * step], dtype=np.float64)
        y = raw[:, np.argmax(np.sum(raw * raw, axis=0))]
        power = (y * y).reshape(26, step).mean(axis=1)
        floor = max(float(np.median(power[:8])), 1e-14)
        target = max(power[9:])
        if target < 9 * floor or power[9] > 2.8 * floor:
            result.append(p)
            continue
        # The first noisy sample can cross a peak threshold long before
        # the pick. Seek the first 1ms block supported by the next 3 ms.
        threshold = max(2.8 * floor, 0.025 * target)
        j = next(
            (
                k
                for k in range(9, 22)
                if power[k] > threshold and np.mean(power[k + 1 : k + 4]) > threshold
            ),
            9,
        )
        result.append(p + max(0, j - 9) * step)
    return result


def _anchors(x, rate, interval):
    """Broadband landmarks with local frequency tolerance for bending strings."""
    from scipy.fft import rfft
    from scipy.ndimage import median_filter
    from scipy.signal import find_peaks

    hop = round(rate * 0.002)
    size = 16 * hop
    if len(x) < size + 4 * hop:
        return []
    # Keep each channel contiguous through the overlapping FFTs.
    windows = np.lib.stride_tricks.sliding_window_view(
        np.asfortranarray(x, dtype=np.float32), size, axis=0
    )[::hop]
    taper = np.hanning(size).astype(np.float32)
    chunk = min(256, max(1, 512_000 // (size * x.shape[1])))
    flux = np.empty(len(windows) - 3)
    for start in range(0, len(flux), chunk):
        spec = abs(rfft(windows[start : start + chunk + 3] * taper, axis=-1))
        spec *= 10
        np.log1p(spec, out=spec)
        spec = spec[:, 0] if x.shape[1] == 1 else spec.mean(axis=1)
        # A three-bin maximum needs only two contiguous comparisons.
        raw = spec[:-3]
        previous = raw.copy()
        np.maximum(raw[:, 1:], raw[:, :-1], out=previous[:, 1:])
        np.maximum(previous[:, :-1], raw[:, 1:], out=previous[:, :-1])
        np.subtract(spec[3:], previous, out=previous)
        np.maximum(previous, 0, out=previous)
        flux[start : start + chunk] = previous.sum(axis=1)
        del raw, previous, spec
    local = median_filter(flux, size=101, mode="nearest")
    peaks, _ = find_peaks(
        flux,
        distance=max(1, min(0.09, interval * 0.68) * rate / hop),
        prominence=np.maximum(2 * local, 0.09 * max(flux)),
    )
    # A sharp pick can drive a log-magnitude maximum on the rising edge
    # of the taper. Allow one 6ms analysis lag beyond the window center.
    # Parabolic peak interpolation removes the 2 ms time lattice.
    # A flat triple keeps its center. Local maxima move at most half a hop.
    left, center, right = flux[peaks - 1], flux[peaks], flux[peaks + 1]
    delta = (right - left) / np.maximum(1e-12, 2 * (2 * center - left - right))
    anchors = []
    for p in peaks + delta:
        at = round((p + 6) * hop + size // 2)
        # Hard releases create broadband novelty too. A sound followed by
        # silence across the next 4–12 ms cannot be a new sustained note.
        before = x[at - 6 * hop : at - 2 * hop]
        after = x[at + 2 * hop : at + 6 * hop]
        if len(after) == 4 * hop and np.mean(after**2) < 1e-4 * np.mean(before**2):
            continue
        anchors.append(at)
    return anchors


def hybrid(x, rate, interval, style, points):
    """Use the waveform for clean attacks and log flux for smeared chords."""
    from bisect import bisect_left

    refined = refine(x, rate, points, style)
    if style not in {"strum", "picked"}:
        return refined
    anchors = _anchors(x, rate, interval)
    if not anchors or not refined:
        return refined
    # A sustained chord can create many ripple peaks in the waveform.
    # Favor sparse anchors only if typical waveform novelty is weak.
    if len(anchors) < len(refined) / 3:
        scores = [_spectral_change(x, rate, c)[0] for c in refined]
        if np.median(scores) > 0.3:
            return refined
        # Preserve strong changes that have no corresponding anchor.
        radius = round(rate * min(0.09, interval * 0.68))
        extra = []
        for t, score in zip(refined, scores, strict=True):
            i = bisect_left(anchors, t - radius)
            if score > 0.5 and (i == len(anchors) or anchors[i] > t + radius):
                extra.append(t)
        anchors = sorted(anchors + extra)
    # Hard limiting can erase the waveform rise. Require substantial
    # spectral change before accepting an unusually dense anchor list.
    elif (
        len(anchors) > 1.35 * len(refined)
        and np.median([_spectral_change(x, rate, c)[0] for c in anchors]) < 0.5
    ):
        return refined

    if style == "picked":
        # Strong attacks can be too quick for the chord spacing rule, or
        # have no distinct spectral peak over a noisy tail. Keep a verified
        # onset when the body rises above the previous local background.
        side = round(0.008 * rate)
        margin = round(0.035 * rate)
        extra = []
        for t in refined:
            i = bisect_left(anchors, t - margin)
            if i < len(anchors) and anchors[i] <= t + margin:
                continue
            if t < side or t + side > len(x):
                continue
            before = x[t - side : t]
            after = x[t : t + side]
            if np.mean(after**2) > 10 * np.mean(before**2) + 1e-12:
                extra.append(t)
        anchors = sorted(anchors + extra)
    output = []
    radius = round(rate * 0.003)
    for anchor in anchors:
        a = anchor
        i = bisect_left(refined, anchor - radius)
        if i < len(refined) and refined[i] <= anchor + radius:
            t = refined[i]
            before = x[max(0, t - 3 * radius) : t]
            after = x[t : t + 3 * radius]
            if len(before) and np.mean(after**2) > 10 * np.mean(before**2):
                a = t
        if not output or a > output[-1]:
            output.append(a)
    return _contacts(x, rate, output, style)


def _change_point(y, span, search):
    """Maximum-likelihood split into a quiet and a loud interval."""
    power = y[: 2 * span] ** 2
    prefix = np.empty(2 * span + 1)
    prefix[0] = 0
    np.cumsum(power, dtype=np.float64, out=prefix[1:])
    n = span + search
    left = prefix[n] / n + 1e-12
    right = (prefix[-1] - prefix[n]) / (2 * span - n) + 1e-12
    cost = n * np.log(left) + (2 * span - n) * np.log(right)
    i = cost.argmin()
    return int(search[i]), right[i] > 12 * left[i]


def _contacts(x, rate, points, style):
    """Distinguish a damping click from a picked note with its own body."""

    def ms(value):
        return round(value * rate / 1000)

    guard = ms(50)
    span = ms(10)
    search = np.arange(-ms(6), ms(6) + 1)
    found = []
    for i, p in enumerate(points):
        if (
            p < guard
            or p + guard > len(x)
            or (i and p - points[i - 1] < guard)
            or (i + 1 < len(points) and points[i + 1] - p < guard)
        ):
            found.append(p)
            continue

        before = np.mean(x[p - ms(13) : p - ms(3)] ** 2)
        body = np.mean(x[p + ms(8) : p + ms(27)] ** 2)
        if body < 0.5 * before and body < 0.5 * np.mean(x[p - guard : p - ms(15)] ** 2):
            change, contact = _spectral_change(x, rate, p)
            if change < 0.25 and not contact:
                # Compression can obscure a re-pick of the same pitch.
                # A fresh broadband strike still protects the candidate.
                click = np.diff(x[p - ms(2) : p + ms(7)], axis=0)
                prior = np.diff(x[p - ms(13) : p - ms(3)], axis=0)
                if np.mean(click**2) < 10 * np.mean(prior**2):
                    continue

        # A chord is a spread of contacts. Do not chase an inner string.
        position = p
        if style == "picked" and body > 2 * before:
            clip = x[p - span : p + span + 1]
            channel = np.argmax(np.sum(clip**2, axis=0))
            y = clip[:, channel]
            edge, loud = _change_point(y, span, search)
            if loud:
                click, sharp = _change_point(np.diff(y), span, search)
                # Both attacks must agree to within one analysis hop. Keep
                # the original sample for small, ambiguous advances.
                shift = max(edge, click)
                if (
                    sharp
                    and abs(edge - click) <= ms(2)
                    and (shift > 0 or shift < -ms(2))
                ):
                    position += shift
        found.append(position)
    return found


def _spectral_change(x, rate, center):
    """Compare 32 ms frames either side of a 32 ms attack region."""
    from scipy.fft import rfft

    n = round(0.016 * rate)
    if center < 3 * n or center + 3 * n > len(x):
        return 0.0, False
    pair = np.stack((x[center - 3 * n : center - n], x[center + n : center + 3 * n]))
    spectrum = rfft(pair * np.hanning(2 * n)[None, :, None], axis=1)
    before, after = np.sqrt(np.mean(abs(spectrum) ** 2, axis=2))
    level = np.linalg.norm(after)
    if level < 1e-9:
        return 0.0, False
    change = np.linalg.norm(np.maximum(after - before, 0)) / level
    high = round(2000 * 2 * n / rate)
    contact = level >= 0.7 * np.linalg.norm(before) and np.linalg.norm(
        after[high:]
    ) > 1.4 * np.linalg.norm(before[high:])
    return float(change), bool(contact)


def pick_contact(x, rate, center):
    """A compressed pick must change both the body spectrum and treble."""
    change, contact = _spectral_change(x, rate, center)
    return change > 0.5 and contact
