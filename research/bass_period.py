"""Independent periodic-body onset probe for the recorded bass subsets."""

import argparse
import json
from pathlib import Path
from time import process_time
from unittest.mock import patch

import numpy as np
from bass_release import cases, score
from scipy.signal import find_peaks

import performance_analysis
from core import events
from core.bass_overlap import backtrack

ORIGINAL = events.detect_interval


def bodies(y, rate):
    # Non-overlapping box means at roughly 2 kHz. Keep a physical time
    # origin for each block. Score normalized delayed correlation over
    # the new body, prior body and candidate discontinuity separately.
    stride = max(1, round(rate / 2000))
    x = y[: len(y) // stride * stride].reshape(-1, stride).mean(axis=1, dtype=float)
    if len(x) < 400:
        return np.array([], dtype=int)
    r = rate / stride
    x -= x.mean()
    width = round(0.04 * r)
    t = np.arange(round(0.1 * r), len(x) - round(0.1 * r), max(1, round(0.002 * r)))
    if len(t) == 0:
        return np.array([], dtype=int)
    energy = np.r_[0.0, np.cumsum(x * x)]

    def power(i):
        return energy[i + width] - energy[i]

    after = t + round(0.015 * r)
    prior = t - width - round(0.015 * r)
    new = power(after)
    old = power(prior)
    rms = np.sqrt(new / width)
    # Measure stability of each possible 36–250 Hz delay on the new
    # body and test its ability to explain the previous body.
    best = np.zeros(len(t))
    before = np.zeros(len(t))
    periods = np.zeros(len(t), dtype=int)
    eps = 1e-15
    for lag in range(round(r / 250), round(r / 36) + 1):
        cross = np.r_[0.0, np.cumsum(x[:-lag] * x[lag:])]

        def similarity(i, base, cross=cross, lag=lag):
            return 2 * (cross[i + width] - cross[i]) / (base + power(i + lag) + eps)

        corr = similarity(after, new)
        take = corr > best
        best[take] = corr[take]
        periods[take] = lag
        before[take] = similarity(prior - lag, power(prior - lag))[take]
    # Growth is necessary but each sustained new pitch should also
    # explain the future much better than a continuation of a tail.
    novelty = np.maximum(0, best - before) * np.maximum(0, np.sqrt(new) - np.sqrt(old))
    peaks, _ = find_peaks(
        novelty, distance=round(0.12 * r / (t[1] - t[0])) if len(t) > 1 else 1
    )
    result = []
    for i in peaks:
        if (
            best[i] < 0.8
            or best[i] - before[i] < 0.5
            or new[i] < 4 * old[i]
            or rms[i] < max(1e-5, 0.1 * rms.max())
        ):
            continue
        lag = periods[i]
        # Find sustained energy above the floor and verify it against
        # a future cycle before retaining the landmark.
        p = t[i]
        w = round(0.005 * r)
        q = np.arange(p - width, p + width)
        levels = (energy[q + w] - energy[q]) / w
        active = levels > max(4 * old[i] / width, 0.04 * new[i] / width)
        runs = np.flatnonzero(
            np.convolve(active.astype(int), np.ones(w), mode="valid") == w
        )
        if not len(runs) or runs[0] == 0:
            continue
        point = int(q[runs[0]] + w // 2)
        if abs(point - p) > round(0.025 * r):
            continue
        body = x[point : point + width]
        future = x[point + lag : point + width + lag]
        if 2 * (body @ future) < 0.5 * (body @ body + future @ future):
            continue
        result.append(point * stride)
    return np.array(result, dtype=int)


def probe(x, rate, interval, style, *, instrument=None, mode):
    y = x[:, 0] if x.shape[1] == 1 else x[:, np.argmax(np.sum(x * x, axis=0))]
    extra = bodies(y, rate)
    if mode == "body":
        return extra.tolist()
    base = ORIGINAL(x, rate, interval, style, instrument=instrument)
    if mode == "blend":
        result = []
        for p in base:
            near = extra[np.abs(extra - p) <= 0.012 * rate]
            q = round((p + int(near[0])) / 2) if len(near) == 1 else p
            result.append(q if not result or q > result[-1] else p)
        return result
    additions = []
    for p in extra.tolist():
        if any(abs(p - q) <= 0.15 * rate for q in base):
            continue
        if mode == "edge":
            point = events._attack(x, rate, p, True, "finger")
            if point is None:
                continue
            q = backtrack(y, rate, point)
            if abs(q - p) > 0.03 * rate:
                continue
            additions.append(q)
        else:
            additions.append(p)
    return sorted([*base, *additions])


def run(args):
    def candidate(*pos, **kw):
        return probe(*pos, **kw, mode=args.variant)

    with (
        patch.object(events, "detect_interval", candidate),
        patch.object(performance_analysis, "detect_interval", candidate),
    ):
        for name, source, rate, truth in cases(args):
            start = process_time()
            counts = score(source, rate, truth)
            print(json.dumps([name, *counts, process_time() - start]), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("idmt", "first", "fresh", "confirm", "holdout", "retest", "yr"):
        parser.add_argument("--" + arg, type=Path)
    for flag in ("synthetic", "stops", "damped"):
        parser.add_argument("--" + flag, action="store_true")
    parser.add_argument(
        "--variant", choices=("body", "blend", "extra", "edge"), required=True
    )
    run(parser.parse_args())
