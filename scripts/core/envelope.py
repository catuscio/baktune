"""Locate a renewal of attack energy against its own decaying tail."""

import numpy as np


def renewals(x, sr, centers):
    # 1 ms blocks. Stereo energy is measured without any polarity assumption.
    unit = max(1, round(sr * 0.001))
    n = len(x) // unit
    power = np.square(x[: n * unit]).reshape(n, -1).mean(axis=1)
    # Compare a fast forward detector to the previous 6 ms floor.
    padded = np.pad(power, (6, 3))
    fast = np.lib.stride_tricks.sliding_window_view(padded[6:], 3)[:n].mean(axis=1)
    slow = np.lib.stride_tricks.sliding_window_view(padded, 6)[:n].mean(axis=1)
    positions = np.clip(centers[:, None] // unit + np.arange(-8, 5), 0, n - 1)
    rise = fast[positions] - slow[positions]
    idx = positions[np.arange(len(centers)), rise.argmax(axis=1)]
    ratio = np.sqrt((fast[idx] + 1e-12) / (slow[idx] + 1e-12))
    return idx * unit, ratio


def confirms(x, sr, pos):
    """Does a weak renewal exceed the expected decay in both broadband and high-frequency energy?"""
    unit = round(sr * 0.001)
    if pos < 12 * unit or pos + 8 * unit > len(x):
        return False
    clip = x[pos - 12 * unit : pos + 8 * unit]
    # Compare both following 4 ms blocks to the prior 6 ms, adjusted
    # for the tail's local slope. Clamp extrapolation at a 25% power loss.
    older = np.mean(clip[: 6 * unit] ** 2)
    recent = np.mean(clip[6 * unit : 12 * unit] ** 2)
    decay = min(1.0, max(0.75, (recent + 1e-12) / (older + 1e-12)))
    after = clip[12 * unit :].reshape(2, -1)
    if np.min(np.mean(after**2, axis=1)) < 1.8 * recent * decay + 1e-12:
        return False
    # A ringing drum head can produce a second envelope peak. Look for
    # broadband attack energy over the full preceding 12 ms too.
    high = np.diff(clip, axis=0) ** 2
    return np.mean(high[12 * unit :]) > 2 * np.mean(high[: 12 * unit - 1]) + 1e-12
