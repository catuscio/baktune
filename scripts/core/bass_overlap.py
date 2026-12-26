"""Local optional onset research. Existing marker list remains authoritative."""

import numpy as np


def backtrack(x, rate, point):
    """Refine one finger-bass marker given mono float PCM and source sample rate."""
    step = round(rate / 3000)
    if point < 180 * step or point + 72 * step > len(x):
        return point
    y = (
        x[point - 180 * step : point + 72 * step]
        .reshape(-1, step)
        .mean(axis=1, dtype=np.float64)
    )
    head = np.std(y[:90])
    body = np.std(y[180:])
    if body < max(1e-6, 1.1 * head):
        return point
    frames = np.lib.stride_tricks.sliding_window_view(y, 24)
    predictors = frames[:, :18]
    target = frames[:, -1]
    prior = predictors[:65]
    beta = np.linalg.solve(
        prior.T @ prior + np.eye(18) * max(head**2 * 0.005, 1e-14),
        prior.T @ target[:65],
    )
    residual = abs(target - predictors @ beta)
    # A predictable sustained note can hide a new attack even when the
    # total level barely rises. Keep strict gates for irregular tails and
    # abrupt releases where the discontinuity can mimic a prediction miss.
    peak = residual[:70].max()
    delta = np.diff(x[point - 90 * step : point + 30 * step])
    smooth = abs(delta).max() <= 12 * np.std(delta)
    if (not smooth or peak > 0.2 * head) and body < 1.8 * head:
        return point
    sigma, margin = (4, 1.5) if smooth else (5, 2)
    threshold = max(sigma * np.std(residual[:70]), body * 0.012, margin * peak)
    active = (
        np.convolve((residual > threshold).astype(int), np.ones(4), mode="valid") >= 3
    )
    indices = np.flatnonzero(active)
    if not len(indices):
        return point
    frame = indices[0] + 23
    if frame < 106 or frame >= 180:
        return point
    if active[indices[0] : indices[0] + 35].sum() < 6:
        return point
    # A short prediction miss can occur on a naturally changing harmonic
    # tail. Demand sustained innovation OR a local energy rise, and reject
    # abrupt drops even when the residual is strong.
    before = np.std(y[frame - 30 : frame])
    after = np.std(y[frame : frame + 30])
    if after < 0.65 * before or (
        after < 1.1 * before
        and np.median(residual[indices[0] : indices[0] + 30]) < 1.5 * threshold
    ):
        return point
    return int(point + (frame - 180) * step)


def _bright_tail(y, rate, point):
    """Look away from the attack, so the pick itself cannot trip the gate."""
    prior = y[max(0, point - rate // 25) : max(0, point - rate // 100)]
    if len(prior) < rate // 50 or rate <= 12000:
        return False
    if np.std(prior) <= 0.05 * np.std(y[point : point + rate // 25]):
        return False
    # A hard cut creates broadband leakage. Reject tails dominated by
    # an isolated impulse in waveform curvature before counting partials.
    curvature = np.diff(prior, n=2)
    if np.max(abs(curvature)) > 12 * np.std(curvature):
        return False
    powers = abs(np.fft.rfft(prior * np.hanning(len(prior)))) ** 2
    freqs = np.fft.rfftfreq(len(prior), 1 / rate)
    high = powers[freqs > 6000]
    if not len(high):
        return False
    peak = powers[(freqs >= 1500) & (freqs < 5000)].max()
    return peak > 8 * high.mean() + 1e-6 * powers.sum()


def select_bass(x, rate, centers, refined):
    """Choose one timing convention per mono/stereo passage of finger bass.

    Inputs contain only peaks accepted by the shared detector. Require
    recurring upper partials in preceding tails to trust the spectral
    clock over the local waveform. Retain sample ordering and cardinality.
    """
    if len(centers) != len(refined):
        raise ValueError("Expected corresponding spectral and waveform markers")
    if not len(centers):
        return []
    y = x[:, 0] if x.shape[1] == 1 else x[:, np.argmax(np.sum(x * x, axis=0))]
    if sum(_bright_tail(y, rate, c) for c in centers) * 3 >= len(centers):
        return list(centers)
    found = []
    for p in refined:
        t = backtrack(y, rate, p)
        found.append(p if found and t <= found[-1] else t)
    return found
