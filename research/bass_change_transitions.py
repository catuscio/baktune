"""Research-only low-string review points. Never feed these to the edit planner."""

import argparse
import io
import json
from bisect import bisect_left, insort
from pathlib import Path

import numpy as np
from bass_change import add_inputs
from bass_change_nn import inputs
from scipy.fft import rfft
from scipy.signal import find_peaks

from evaluate_onsets import pair
from performance_analysis import _measure
from studio import audio_io


def transitions(y, rate):
    """Look for two different stable periods separated by a break in periodicity."""
    stride = max(1, round(rate / 2400))
    x = y[: len(y) // stride * stride].reshape(-1, stride).mean(axis=1, dtype=float)
    r = rate / stride
    hop, width = round(r * 0.005), round(r * 0.045)
    lags = np.arange(round(r / 300), round(r / 35) + 1)
    t = np.arange(2 * width, len(x) - 2 * width, hop)
    if len(t) < 40:
        return
    es = np.r_[0, np.cumsum(x * x)]

    def power(a):
        return es[a + width] - es[a]

    cs = np.empty((len(t), len(lags)))
    for j, lag in enumerate(lags):
        start = t - (width + lag) // 2
        cross = np.r_[0, np.cumsum(x[lag:] * x[:-lag])]
        cs[:, j] = (
            2
            * (cross[start + width] - cross[start])
            / (power(start) + power(start + lag) + 1e-14)
        )
    top = cs.max(axis=1)
    middle = cs[:, 1:-1]
    local = (
        (middle >= cs[:, :-2]) & (middle > cs[:, 2:]) & (middle >= top[:, None] - 0.04)
    )
    idx = local.argmax(axis=1) + 1
    rows = np.arange(len(t))
    a, b, c = (cs[rows, idx + shift] for shift in (-1, 0, 1))
    period = lags[idx] + np.clip(
        0.5 * (a - c) / np.minimum(a - 2 * b + c, -1e-12), -0.5, 0.5
    )
    power_at = power(t - width // 2)
    notes = 12 * np.log2(period)
    ok = local.any(axis=1) & (b > 0.8) & (power_at > 0.001 * max(power_at.max(), 1e-12))
    seen = []
    for gap in (9, 14):
        center = np.arange(gap + 5, len(t) - gap - 5)
        pre = center[:, None] - gap - np.arange(5)
        post = center[:, None] + gap + np.arange(5)
        good = (
            ok[pre].all(axis=1)
            & ok[post].all(axis=1)
            & (np.ptp(notes[pre], axis=1) < 0.35)
            & (np.ptp(notes[post], axis=1) < 0.35)
        )
        delta = abs(notes[pre].mean(axis=1) - notes[post].mean(axis=1))
        good &= (delta > 0.72) & (delta < 16)
        before, after = center - gap, center + gap
        dist = b[before] + b[after] - cs[after, idx[before]] - cs[before, idx[after]]
        novelty = np.where(good, dist * (1 - np.minimum(0.99, top[center])), 0)
        for i in find_peaks(novelty, height=0.01, distance=24)[0]:
            p = center[i]
            if gap == 14 and any(abs(t[p] - q) < 0.1 * r for q in seen):
                continue
            seen.append(t[p])
            if (
                top[p] >= 0.8
                or power_at[p + gap] < 0.5 * power_at[p - gap]
                or dist[i] <= 0.5
                or abs(delta[i] - 12) <= 0.5
            ):
                continue
            # Minimize the sum of the old cycle's forward-prediction error
            # before the split and the new cycle's backward error after it.
            past, future = round(period[p - gap]), round(period[p + gap])
            ix = np.arange(t[p] - 8 * hop, t[p] + 8 * hop)
            old = (x[ix] - x[ix - past]) ** 2
            new = (x[ix] - x[ix + future]) ** 2
            split = ix[np.argmin(np.cumsum(old - new))]
            yield int(t[p] * stride), int(split * stride)


def verify(y, rate, center, split):
    """Require local agreement of upper-band and broadband attack evidence."""
    hop = round(rate * 0.002)
    w = hop * 24
    mid = (center + split) // 2
    if mid < 30 * hop or mid + 30 * hop > len(y):
        return None
    frames = np.lib.stride_tricks.sliding_window_view(
        y[mid - 30 * hop : mid + 30 * hop], w
    )[::hop]
    spec = abs(
        rfft(frames.astype(np.float32) * np.hanning(w).astype(np.float32), axis=1)
    )
    freq = np.fft.rfftfreq(w, 1 / rate)
    band = np.sqrt(spec[:, (freq > 50) & (freq < 6000)])
    edge = np.linalg.norm(spec[:, (freq >= 900) & (freq <= 6000)], axis=1)
    support = np.hanning(31) ** 0.5
    a = (
        mid
        + (np.argmax(np.maximum(band[6:] - band[:-6], 0).sum(axis=1) * support) - 15)
        * hop
    )
    b = mid + (np.argmax(np.maximum(edge[6:] - edge[:-6], 0) * support) - 15) * hop
    if abs(a - b) <= 0.005 * rate and abs(b - split) <= 0.015 * rate:
        return int(b)
    return None


def review(x, rate, points):
    y = x[:, 0] if x.shape[1] == 1 else x[:, np.argmax(np.einsum("ij,ij->j", x, x))]

    def close(v, p):
        i = bisect_left(v, p)
        return (i > 0 and p - v[i - 1] <= 0.1 * rate) or (
            i < len(v) and v[i] - p <= 0.1 * rate
        )

    extra = []
    for center, split in transitions(y, rate):
        if close(points, split):
            continue
        p = verify(y, rate, center, split)
        if p is not None and not close(points, p) and not close(extra, p):
            insort(extra, p)
    # A terminal release can also split two stable notes across silence.
    # Require continuing power 20–60 ms past the proposed attack.
    width = round(0.010 * rate)
    return [
        p
        for p in extra
        if 6 * width <= p <= len(y) - 6 * width
        and np.mean(y[p + 2 * width : p + 6 * width] ** 2)
        > 0.25 * np.mean(y[p - 6 * width : p - 2 * width] ** 2)
    ]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    add_inputs(cli)
    for key in ("urmp", "cello"):
        cli.add_argument("--" + key, type=Path)
    for group, k, path, t in inputs(cli.parse_args()):
        pts, _, _ = _measure(path, 100, None, "bass", "finger")
        if isinstance(path, io.BytesIO):
            path.seek(0)
        x, r = audio_io.read(path, always_2d=True)
        extra = review(x, r, pts)

        def counts(markers, truth=t, rate=r):
            return [
                len(pair(truth, np.asarray(markers) / rate, i))
                for i in (5, 10, 20, 30, 50)
            ]

        gain = np.subtract(counts(sorted(pts + extra)), counts(pts)).tolist()
        print(json.dumps([group, k, r, extra, gain]), flush=True)
