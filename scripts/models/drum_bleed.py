"""Local, optional three-mic check on protected drum markers."""

import numpy as np

WIDTH = 86
MAX_ROWS = 32768


def observations(events, roles, rate):
    """Use identical time units and articulation flags for fitting and inference."""
    rows = [
        (
            e.sample,
            role,
            e.editable,
            e.confidence,
            e.strength,
            e.articulation == "ghost",
            e.articulation == "roll",
            e.articulation == "flam",
        )
        for e, role in zip(events, roles, strict=True)
    ]
    matrix = np.asarray(rows, dtype=float).reshape(-1, 8)
    matrix[:, 0] *= 1000 / rate
    return matrix


def _db(power):
    return 10 * np.log10(np.maximum(power, 1e-11))


def features(events, power, prior, rising):
    """Fixed ordering for drum-bleed-1. Each row describes one DSP marker.

    Inputs are time in ms, mic index in kick/snare/hat order, editability,
    confidence, strength and three articulation flags. Use time differences
    only. No paths, absolute timestamps or PCM leave this function.
    """
    t = events[:, 0]
    role = events[:, 1].astype(int)
    idx = np.arange(len(events))
    level = _db(power)
    rise = np.clip(level - _db(prior), -36, 48)
    relative = level - np.percentile(level, 92, axis=0)
    color = level - _db(power.sum(axis=2))[:, :, None]

    # Temporal context excludes the current event itself.
    nearest, history = [], []
    for mic in range(3):
        hits = t[role == mic]
        if not len(hits):
            nearest.append(np.full(len(t), 100.0))
            history.append(np.zeros(len(t)))
            continue
        previous = np.searchsorted(hits, t) - 1
        following = np.searchsorted(hits, t, side="right")
        left = np.where(previous >= 0, t - hits[np.maximum(previous, 0)], 1000)
        right = np.where(
            following < len(hits), hits[np.minimum(following, len(hits) - 1)] - t, 1000
        )
        nearest.append(np.minimum(left, right))
        history.append(left)

    matrix = np.column_stack(
        (
            relative.reshape(len(t), -1) / 20,
            rise.reshape(len(t), -1) / 20,
            color[idx, role] / 20,
            rising,
            np.eye(3)[role],
            events[:, 2:],
            relative[idx, role] / 20,
            rise[idx, role] / 20,
            (relative[idx, role] - np.median(relative, axis=1)) / 20,
            np.column_stack(nearest) / 12,
            np.column_stack(history)[idx, role] / 60,
        )
    )
    return np.clip(matrix, -2, 2).astype("f")


def analyze(session, samples, rate):
    """All three classifiers must agree. Return only indices for the parent to check."""
    if samples.size == 0 or samples.size % WIDTH or samples.size > MAX_ROWS * WIDTH:
        raise ValueError("Invalid drum evidence")
    rows = samples.reshape(-1, WIDTH)
    (result,) = session.run(["support"], {"events": rows})
    if result.shape != (len(rows), 1) or not np.isfinite(result).all():
        raise ValueError("Invalid drum scores")
    return np.flatnonzero(result[:, 0] < -3).tolist()
