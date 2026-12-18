"""Stress long decays, level control and drive on guitar. No recordings."""

import argparse
from collections import defaultdict
from time import perf_counter

import numpy as np
from scipy.signal import lfilter

from core.events import detect
from evaluate_onsets import metrics


def cases(seeds, rates):
    for r in rates:
        for seed in seeds:
            for style in ("picked", "strum"):
                for tail in (False, True):
                    rng = np.random.default_rng(seed)
                    times = (
                        np.cumsum(rng.uniform(0.185, 0.314, 12))
                        if not tail
                        else np.array([0.24])
                    )
                    starts = np.rint(times * r).astype(int)
                    y = np.zeros(starts[-1] + round(r * (2.6 if tail else 0.45)))
                    n = 1 if style == "picked" else 5
                    for i, p in enumerate(starts):
                        end = (
                            len(y)
                            if i + 1 == len(starts)
                            else starts[i + 1] + round(0.012 * r)
                        )
                        freq = rng.choice([110.0, 147.0, 196.0, 220.0, 247.0, 330.0])
                        spread = rng.uniform(0.008, 0.035)
                        for j, m in enumerate([1.0, 1.5, 2.0, 2.5, 3.0][:n]):
                            a = p + round(j * spread * r / n)
                            t = np.arange(end - a) / r
                            f = freq * m * rng.uniform(0.99, 1.01)
                            phase = 2 * np.pi * f * t + 0.3 * np.sin(
                                2 * np.pi * rng.uniform(3, 6) * t
                            )
                            tone = sum(
                                np.sin(k * phase + rng.uniform(0, 6)) / k**1.25
                                for k in range(1, 9)
                            )
                            env = np.minimum(
                                1, t / rng.uniform(0.0004, 0.002)
                            ) * np.minimum(1, (t[-1] - t) / 0.012)
                            pick = rng.normal(0, 0.18, len(t)) * np.exp(-t * 380)
                            y[a:end] += (
                                (tone * env + pick)
                                * np.exp(-t * rng.uniform(0.4, 1.3))
                                * rng.uniform(0.6, 1.0)
                            )
                    y /= np.max(abs(y))
                    smooth = np.exp(-1 / (0.011 * r))
                    rms = np.sqrt(lfilter([1 - smooth], [1, -smooth], y * y))
                    fx = np.tanh(6 * y)
                    for gap, gain in ((0.037, 0.22), (0.084, 0.13)):
                        lag = round(gap * r)
                        fx[lag:] += gain * fx[:-lag]
                    for label, x in [
                        ("dry", y),
                        ("limited", np.clip(4 * y, -0.65, 0.65)),
                        ("compressed", y / np.maximum(0.06, rms) ** 0.85),
                        ("fx", fx),
                    ]:
                        yield (
                            style,
                            tail,
                            label,
                            x[:, None] / max(abs(x)),
                            r,
                            starts / r,
                        )


def benchmark(cases):
    groups = defaultdict(list)
    elapsed = 0.0
    duration = 0.0
    for s, tail, fx, x, r, truth in cases:
        t = perf_counter()
        a = detect(x, r, 72, 16, s, instrument="guitar")
        elapsed += perf_counter() - t
        duration += len(x) / r
        for key in (fx, "all"):
            groups[s, key, tail].append((truth.tolist(), [k / r for k in a]))
    for (s, fx, tail), rows in groups.items():
        if tail:
            continue
        scores = [metrics(rows, tol) for tol in (2, 5, 10, 30)]
        tails = groups[s, fx, True]
        delays = sum(sum(t > truth[0] + 0.1 for t in times) for truth, times in tails)
        print(
            s,
            fx,
            *(round(v["f1"], 4) for v in scores),
            scores[1]["false_positives"],
            scores[1]["misses"],
            "tails",
            delays,
            "first5",
            metrics(tails, 5)["matches"],
            len(tails),
        )
    print(round(elapsed, 3), round(duration, 1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    benchmark(
        cases(
            range(88241, 88246) if args.test else range(11, 14),
            [24000, 48000] if args.test else [44100],
        )
    )
