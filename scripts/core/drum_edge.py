"""Locate the start of a low-drum attack before its first loud cycle."""

import numpy as np


def refine(x, sr, role, positions, centers):
    """Only adjust timestamps, retaining the candidate count and channel phase."""
    points = np.asarray(positions, dtype=np.int64)
    clocks = np.asarray(centers, dtype=np.int64)
    if points.shape != clocks.shape or points.ndim != 1:
        raise ValueError("Expected one spectral center per low-drum candidate")
    hop = max(1, round(sr * 0.001))
    count = len(x) // hop
    if role not in ("kick", "tom") or not len(points) or count < 20:
        return points.copy()

    # A tom's fast stick contact is usually already sharper than a 16 ms FFT.
    # Revisit only disagreements well outside the normal two-frame spread.
    mask = (points >= 10 * hop) & (points < (count - 5) * hop)
    if role == "tom":
        mask &= np.abs(points - clocks) > 4 * hop
    if not mask.any():
        return points.copy()
    blocks = x[: count * hop].reshape(count, -1)
    power = np.einsum(
        "ij,ij->i", blocks, blocks, dtype=np.result_type(blocks.dtype, np.float32)
    )
    index = points[mask] // hop
    around = power[index[:, None] + np.arange(-10, 5)]
    floor = np.mean(around[:, :4], axis=1)
    peak = np.max(around[:, 8:], axis=1)
    # Look for an RMS rise of roughly -18 dB relative to the local peak.
    threshold = floor + 0.12**2 * (peak - floor)
    first = np.argmax(around[:, 4:] > threshold[:, None], axis=1)
    onset = (index - 6 + first) * hop
    # A ringing tail or an unrelated rise preceding the flux maximum does
    # not give reliable evidence for moving the timestamp.
    clean = (peak > 64 * floor) & (np.abs(onset - clocks[mask]) <= 4 * hop)
    result = points.copy()
    result[mask] = np.where(clean, onset, points[mask])
    return result
