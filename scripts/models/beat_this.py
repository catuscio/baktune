"""Optional Beat This! fixed 30-second ONNX adapter. No model loading or I/O."""

from functools import lru_cache
from math import gcd

import numpy as np
from scipy import fft, ndimage, signal

RATE = 22050
WIDTH = 1500
BORDER = 6
STEP = WIDTH - 2 * BORDER


@lru_cache(maxsize=1)
def _filters():
    # Slaney mel scale with a linear region up to 1 kHz. Match the training
    # front end's unnormalized triangular filters, excluding the two endpoints.
    step = np.log(6.4) / 27
    mel = np.linspace(30 * 0.015, 15 + np.log(11) / step, 130)
    edges = np.where(mel <= 15, mel / 0.015, 1000 * np.exp((mel - 15) * step))
    freq = fft.rfftfreq(1024, 1 / RATE)[:, None]
    left = (freq - edges[:-2]) / (edges[1:-1] - edges[:-2])
    right = (edges[2:] - freq) / (edges[2:] - edges[1:-1])
    return np.maximum(0, np.minimum(left, right)).astype("f")


def logmel(samples, rate):
    x = np.asarray(samples, dtype="f")
    if (
        x.ndim != 1
        or not np.isfinite(x).all()
        or len(x) < 1
        or not 8000 <= rate <= 384000
    ):
        raise ValueError("Expected finite mono audio")
    if rate != RATE:
        factor = gcd(rate, RATE)
        x = signal.resample_poly(x, RATE // factor, rate // factor)
    frames = np.lib.stride_tricks.sliding_window_view(
        np.pad(x, 512, mode="reflect"), 1024
    )[::441]
    window = signal.windows.hann(1024, sym=False).astype("f")
    result = np.empty((len(frames), 128), dtype="f")
    for i in range(0, len(frames), WIDTH):
        magnitude = abs(fft.rfft(frames[i : i + WIDTH] * window, norm="ortho"))
        result[i : i + WIDTH] = np.log1p(1000 * (magnitude @ _filters()))
    return result


def predict(session, spect):
    # Discard six frames at each edge. Back up for the final chunk so it
    # sees complete context, and keep earlier logits in the overlap.
    out = np.empty((2, len(spect)), dtype="f")
    for i in range(0, len(spect), STEP):
        start = min(i, max(0, len(spect) - STEP))
        base = max(0, start - BORDER)
        block = spect[base : start + STEP + BORDER]
        shift = max(0, BORDER - start)
        chunk = np.zeros((1, WIDTH, 128), dtype="f")
        chunk[0, shift : shift + len(block)] = block
        logits = np.asarray(session.run(["beat", "downbeat"], {"logmel": chunk}))
        if logits.shape != (2, 1, WIDTH) or not np.isfinite(logits).all():
            raise ValueError("Malformed beat model output")
        left = BORDER + i - start
        count = min(STEP, len(spect) - i)
        out[:, i : i + count] = logits[:, 0, left : left + count]
    return out


def _peaks(values):
    high = ndimage.maximum_filter1d(values, 7)
    indices = np.flatnonzero((values > 0) & (values == high))
    if not len(indices):
        return np.array([], dtype=float)
    return (
        np.array(
            [
                np.mean(run)
                for run in np.split(indices, np.flatnonzero(np.diff(indices) > 1) + 1)
            ]
        )
        / 50
    )


def analyze(session, samples, rate):
    beats, downs = map(_peaks, predict(session, logmel(samples, rate)))
    beats = beats[beats < len(samples) / rate]
    # Require local beat evidence before promoting a downbeat.
    aligned = set()
    for t in downs:
        pos = np.searchsorted(beats, t)
        neighbors = beats[max(0, pos - 1) : pos + 1]
        if len(neighbors):
            nearest = min(neighbors, key=lambda v: abs(v - t))
            if abs(nearest - t) <= 0.12:
                aligned.add(float(nearest))
    bpm = None
    if len(beats) >= 4:
        value = 60 / float(np.median(np.diff(beats)))
        if 20 <= value <= 400:
            bpm = round(value, 2)
    return {"bpm": bpm, "beats": beats.tolist(), "downbeats": sorted(aligned)}
