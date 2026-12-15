"""Fast listening cues for shared drum edits. No changes to audio or decisions."""

import numpy as np
from scipy.signal import find_peaks


def attacks(x, rate, bpm):
    # Use per-mic peaks so inverted or quiet microphones do not disappear in a sum.
    hop = max(1, round(rate * 0.003))
    count = len(x) // hop
    if count < 3:
        return np.array([], dtype=int)
    blocks = x[: count * hop].reshape(count, hop, -1)
    levels = np.maximum(blocks.max(axis=1), -blocks.min(axis=1))
    levels /= np.maximum(levels.max(axis=0), 0.001)
    rise = (levels[1:] - levels[:-1]).max(axis=1)
    gap = min(0.030, 60 / bpm / 16)
    peaks, _ = find_peaks(
        np.r_[0, rise, 0], height=0.12, distance=max(1, rate * gap / hop)
    )
    return peaks * hop


def risks(x, z, hits, edits, rate, bpm):
    """Screen the source intervals on each side of every crossfade."""
    reasons = set()
    old = 0
    for j, new, length, _ in edits:
        a, b = j - old, j - new
        lo, hi = sorted((a, b))
        if np.any((hits >= lo + length) & (hits < hi)):
            reasons.add("repeat" if new > old else "skip")
        if any(np.any((hits >= edge) & (hits < edge + length)) for edge in (a, b)):
            reasons.add("attack")
        before = hits[hits < a]
        after = hits[hits >= b + length]
        if len(before) and len(after):
            spacing = after[0] + new - before[-1] - old
            tempo = bpm(j) if callable(bpm) else bpm
            nearby = [rate * 15 / tempo]
            if len(before) > 1:
                nearby.append(before[-1] - before[-2])
            if len(after) > 1:
                nearby.append(after[1] - after[0])
            if spacing < min(nearby) * 0.6:
                reasons.add("spacing")
        # Compare the centre of the blend with the same frames on both source arms.
        u, v = _power(x, a, length), _power(x, b, length)
        blended = _power(z, j, length)
        if np.any((np.minimum(u, v) > 1e-7) & (blended < 0.25 * np.minimum(u, v))):
            reasons.add("tail")
        old = new
    return sorted(reasons)


def _power(signal, start, length):
    quarter = length // 4
    window = signal[start + quarter : start + length - quarter]
    return np.mean(window * window, axis=0)
