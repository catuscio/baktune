"""Guitar onset evidence from Spotify Basic Pitch v0.4.0, never edit targets."""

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


def analyze(session, samples, rate) -> list[int]:
    """Accept a verified session and return local frame offsets at source rate."""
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
        return []
    divisor = gcd(rate, RATE)
    y = resample_poly(
        x.astype(np.float32, copy=False), RATE // divisor, rate // divisor
    )
    if not np.isfinite(y).all():
        raise ValueError("Invalid resampled guitar signal")
    padded = np.pad(y, (EDGE * HOP, SIZE))
    scores = []
    times = []
    for start in range(0, len(y), STRIDE):
        block = padded[start : start + SIZE][None, :, None]
        (output,) = session.run([ONSETS], {INPUT: block})
        if (
            output.shape != (1, 172, 88)
            or not np.isfinite(output).all()
            or output.min() < 0
            or output.max() > 1
        ):
            raise ValueError("Invalid Basic Pitch onset probabilities")
        # Discard both margins. The stride is not an integer frame count:
        # restart the time lattice at each window to avoid accumulated drift.
        middle = output[0, EDGE:-EDGE, :].max(axis=1)
        scores.extend(middle)
        times.extend(range(start, start + HOP * len(middle), HOP))
    peaks, _ = find_peaks(scores, height=0.5, distance=3)
    frames = [round(times[i] * rate / RATE) for i in peaks]
    return [frame for frame in frames if frame < len(x)]
