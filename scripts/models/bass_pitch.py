"""Optional, read-only bass evidence from Basic Pitch and the local waveform."""

from bisect import bisect_left
from itertools import pairwise
from math import gcd

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, find_peaks, resample_poly, sosfiltfilt

from core.alignment import align
from models import basic_pitch


def _periodicity(x):
    """Maximum normalized cycle similarity at roughly 33–285 Hz, sampled at 4 kHz."""
    lags = np.arange(14, 121)
    power = np.cumsum(x * x, axis=1, dtype=float)
    auto = np.fft.irfft(abs(np.fft.rfft(x, n=2 * x.shape[1])) ** 2)
    energy = power[:, -1 - lags] + power[:, -1:] - power[:, lags - 1]
    return (2 * auto[:, lags] / np.maximum(energy, 1e-12)).max(axis=1)


def _verify(samples, rate, seconds):
    """Reject smooth pitch changes and seek a nearby multiband attack."""
    divisor = gcd(rate, 16000)
    signal = resample_poly(samples, 16000 // divisor, rate // divisor)
    centers = np.rint(seconds * 1000).astype(int)
    # Compare ~65 ms on either side. A continuing periodic waveform
    # on both sides can produce a new pitch without another pluck.
    y = resample_poly(signal, 1, 4)
    w = y[4 * centers[:, None] + np.arange(-260, 260)]
    smooth = np.minimum(_periodicity(w[:, :260]), _periodicity(w[:, 260:]))
    use = smooth < 0.9
    centers = centers[use]
    if not len(centers):
        return []
    # Four bands at 1 ms resolution. Strong periodic motion in the
    # fundamental alone is weak evidence of a new attack.
    at = centers[:, None] + np.arange(-20, 21)
    score = np.zeros_like(at, dtype=float)
    for left, right, weight in [
        (35, 240, 0.1),
        (240, 900, 1),
        (900, 2500, 1),
        (2500, 6000, 0.5),
    ]:
        sos = butter(2, [left, right], btype="bandpass", fs=16000, output="sos")
        filtered = sosfiltfilt(sos, signal)
        bins = filtered[: len(filtered) // 16 * 16].reshape(-1, 16)
        energy = (bins * bins).mean(axis=1)
        log = np.log(np.maximum(1e-13, uniform_filter1d(energy, 9)))
        score += weight * np.maximum(0, log[at + 5] - log[at - 5])
    score *= np.hanning(41) ** 0.35
    step = score.argmax(axis=1) - 20
    times = seconds[use] + np.where(abs(step) <= 15, step, 0) / 1000
    return [round(float(t) * rate) for t in times[score.max(axis=1) > 2]]


def analyze(session, samples, rate) -> list[int]:
    """Return local evidence coordinates only. No edit or timing decisions."""
    times, onsets, notes = basic_pitch.matrices(session, samples, rate)
    seconds = times / basic_pitch.RATE
    valid = seconds < len(samples) / rate
    seconds = seconds[valid]
    if len(seconds) < 16:
        return []
    # Onset evidence must be followed by a sustained gain at that pitch,
    # not just a different harmonic in the same note. A0 through E4.
    future = uniform_filter1d(notes[valid, :44], 7, axis=0, origin=-3)
    score = np.zeros(len(seconds))
    score[7:] = (onsets[valid, :44][7:] * (future[7:] - future[:-7])).max(axis=1)
    ix = find_peaks(score, height=0.2, distance=7)[0]
    t = seconds[ix]
    t = t[(t > 0.13) & (t < len(samples) / rate - 0.13)]
    return _verify(samples, rate, t) if len(t) else []


def evidence(positions, candidates, rate):
    """Bound optional review coordinates separately from DSP rows and edit IDs."""
    if any(a >= b for a, b in pairwise(candidates)):
        raise ValueError("Expected strictly ordered model evidence")
    matched = align(positions, candidates, round(0.035 * rate))
    review = []
    margin = round(0.09 * rate)
    for p in candidates:
        j = bisect_left(positions, p - margin)
        if j < len(positions) and positions[j] <= p + margin:
            continue
        if not review or p - review[-1] > margin:
            review.append(int(p))
    return {
        "pack": "bass",
        "status": "evidence",
        "dsp": len(positions),
        "model": len(candidates),
        "corroborated": sum(x is not None for x in matched),
        "review_only": True,
        "review_count": len(review),
        "review_samples": review[:128],
    }
