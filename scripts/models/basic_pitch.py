"""String onset evidence from Spotify Basic Pitch v0.4.0, never edit targets."""

from math import gcd

import numpy as np
from scipy.signal import find_peaks, resample_poly

RATE = 22050
HOP = 256
SIZE = 2 * RATE - HOP
EDGE = 15
STRIDE = SIZE - 2 * EDGE * HOP
INPUT = "serving_default_input_2:0"
ONSETS = "StatefulPartitionedCall:2"
NOTES = "StatefulPartitionedCall:1"


def _blocks(session, samples, rate, names):
    """Read both requested heads in a single inference per window."""
    x = np.asarray(samples)
    if (
        x.ndim != 1
        or x.dtype.kind != "f"
        or not np.isfinite(x).all()
        or type(rate) is not int
        or not 8000 <= rate <= 384000
    ):
        raise ValueError("Expected finite mono guitar samples and a valid sample rate")
    if not len(x) or not x.any():
        return
    divisor = gcd(rate, RATE)
    y = resample_poly(
        x.astype(np.float32, copy=False), RATE // divisor, rate // divisor
    )
    if not np.isfinite(y).all():
        raise ValueError("Invalid resampled guitar signal")
    padded = np.pad(y, (EDGE * HOP, SIZE))
    for start in range(0, len(y), STRIDE):
        block = padded[start : start + SIZE][None, :, None]
        outputs = session.run(names, {INPUT: block})
        if len(outputs) != len(names) or any(
            not isinstance(m, np.ndarray)
            or m.shape != (1, 172, 88)
            or m.dtype.kind != "f"
            or not np.isfinite(m).all()
            or m.min() < 0
            or m.max() > 1
            for m in outputs
        ):
            raise ValueError("Invalid Basic Pitch probabilities")
        # The stride is fractional in frames. Restart the lattice on each
        # window to avoid accumulating timing errors across a performance.
        yield start, [m[0, EDGE:-EDGE, :] for m in outputs]


def analyze(session, samples, rate) -> list[int]:
    """Accept a verified session and return local frame offsets at source rate."""
    scores = []
    times = []
    for start, (onsets,) in _blocks(session, samples, rate, [ONSETS]):
        scores.extend(onsets.max(axis=1))
        times.extend(range(start, start + HOP * len(onsets), HOP))
    peaks, _ = find_peaks(scores, height=0.5, distance=3)
    frames = [round(times[i] * rate / RATE) for i in peaks]
    return [frame for frame in frames if frame < len(samples)]


def matrices(session, samples, rate):
    """Return model sample indices (22050 Hz) and onset/note rows [N, 88].

    Keep the last window's padding so onset peak picking is identical to
    analyze(). Exclude padded frames before using a pitch or sustained note.
    """
    parts = []
    times = []
    for start, heads in _blocks(session, samples, rate, [ONSETS, NOTES]):
        times.extend(range(start, start + HOP * len(heads[0]), HOP))
        parts.append(heads)
    empty = np.empty((0, 88), np.float32)
    if not parts:
        return np.empty(0, np.int64), empty, empty.copy()
    onsets, notes = (
        np.concatenate(rows, dtype=np.float32) for rows in zip(*parts, strict=True)
    )
    return np.asarray(times, dtype=np.int64), onsets, notes


def evidence(session, samples, rate) -> dict[str, list[int]]:
    """Tag existing onset peaks with fresh, sustained evidence at their pitch."""
    times, onsets, notes = matrices(session, samples, rate)
    peaks, _ = find_peaks(onsets.max(axis=1), height=0.5, distance=3)
    anchors = []
    sustained = []
    for i in peaks:
        frame = round(int(times[i]) * rate / RATE)
        if frame >= len(samples):
            continue
        anchors.append(frame)
        # Skip the onset and one preceding frame. Compare about 58 ms of
        # note activity on either side. A repeated note may not rise again.
        if (
            i < 6
            or i + 5 >= len(times)
            or int(times[i + 5]) * rate >= len(samples) * RATE
        ):
            continue
        pitch = onsets[i].argmax()
        after = notes[i + 1 : i + 6, pitch].mean()
        before = notes[i - 6 : i - 1, pitch].mean()
        if after >= 0.5 and after >= before + 0.2:
            sustained.append(frame)
    return {"onsets": anchors, "sustained": sustained}
