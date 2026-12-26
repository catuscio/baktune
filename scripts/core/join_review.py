"""Listening cues for shared edits. No changes to audio or decisions."""

import numpy as np
from scipy.signal import find_peaks

from core import flux, onsets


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
    # Preserve the original envelope guards and add independent quiet attacks.
    # Use channel pairs so a large mic group cannot exhaust FFT scratch space.
    guards = peaks * hop
    supplemental = []
    audio = x.reshape(len(x), -1)
    for left in range(0, len(audio), 12 * rate):
        base = max(0, left - rate)
        for channel in range(0, audio.shape[1], 2):
            block = audio[base : left + 13 * rate, channel : channel + 2]
            detected = list(flux.detect(block, rate, "drum"))
            found = flux.candidates(detected, rate, "drum", "group")
            supplemental.extend(
                base + e.sample
                for e in onsets.select(found, "protect")
                if left <= base + e.sample < left + 12 * rate
            )
    # Prefer existing markers for coincident evidence, retaining close flams.
    added = []
    for pos in sorted(supplemental):
        idx = np.searchsorted(guards, pos)
        if any(abs(v - pos) < 0.010 * rate for v in guards[max(0, idx - 1) : idx + 1]):
            continue
        if not added or pos - added[-1] >= 0.010 * rate:
            added.append(pos)
    return np.union1d(guards, np.array(added, dtype=int))


def risks(x, z, hits, edits, rate, bpm):
    """Screen the source intervals on each side of every crossfade."""
    reasons = set()
    old = 0
    may_reuse = False
    for j, new, length, _ in edits:
        may_reuse |= new - old > length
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
            # The same hit can arrive on another mic or be picked a few
            # samples apart by the local and whole-song detectors. It still
            # protects both fade arms above, but cannot define the pulse.
            radius = round(0.008 * rate)
            prior = before.searchsorted(before[-1] - radius)
            following = after.searchsorted(after[0] + radius, side="right")
            if prior:
                nearby.append(before[-1] - before[prior - 1])
            if following < len(after):
                nearby.append(after[following] - after[0])
            if spacing < min(nearby) * 0.6:
                reasons.add("spacing")
        # Compare the centre of the blend with the same frames on both source arms.
        u, v = _power(x, a, length), _power(x, b, length)
        blended = _power(z, j, length)
        if np.any((np.minimum(u, v) > 1e-7) & (blended < 0.25 * np.minimum(u, v))):
            reasons.add("tail")
        old = new
    if may_reuse and "repeat" not in reasons and reuses_audio(x, edits):
        reasons.add("reused")
    return sorted(reasons)


def reuses_audio(x, edits):
    """Find changing source material copied twice outside all fades."""
    # Match render's half-open, unmixed spans. A nearby fade may cut off
    # either copy, so a delay jump alone is insufficient evidence.
    spans = []
    start = delay = 0
    for frame, new, size, _ in edits:
        if start < frame:
            spans.append((start - delay, frame - delay))
        start, delay = frame + size, new
    spans.append((start - delay, len(x) - delay))
    through = 0
    for left, right in sorted(spans):
        stop = min(through, right)
        # Two adjacent frames must recur in both spans. Ignore silence and DC
        # per microphone, even if the channels have different polarities.
        if stop - left >= 2 and np.any(np.ptp(x[left:stop], axis=0)):
            return True
        through = max(through, right)
    return False


def _power(signal, start, length):
    quarter = length // 4
    window = signal[start + quarter : start + length - quarter]
    return np.mean(window * window, axis=0)
