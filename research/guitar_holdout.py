"""Synthetic guitar attack transfer test, independent of onset_holdout."""

import argparse
import importlib.util
from collections import defaultdict
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.signal import lfilter

from core.events import attack_candidates, detect_interval
from evaluate_onsets import metrics
from evaluate_strings import examples

STYLES = {
    "repeated": "picked",
    "arpeggio": "arpeggio",
    "narrow": "strum",
    "wide": "strum",
    "vibrato": "picked",
    "slide": "slide",
}


def render(kind, rate, seed):
    rng = np.random.default_rng(seed)
    steps = np.arange(12) * 0.205 + 0.21 + rng.uniform(-0.019, 0.019, 12)
    starts = np.rint(steps * rate).astype(int)
    y = np.zeros(3 * rate)
    chord = kind in ("narrow", "wide")
    spread = {"narrow": 0.009, "wide": 0.032}.get(kind, 0)
    for i, start in enumerate(starts):
        freqs = (
            [110, 165, 220, 277, 330]
            if chord
            else [110 if kind == "repeated" else [147, 220, 294, 392][i % 4]]
        )
        for j, f in enumerate(freqs):
            a = start + round(j * spread * rate / 4)
            t = np.arange(round(rate * 0.34)) / rate
            freq = np.full_like(t, f * rng.uniform(0.996, 1.004))
            if kind == "vibrato":
                freq *= 1 + 0.026 * np.sin(2 * np.pi * 6 * t)
            elif kind == "slide":
                freq *= 1 + 0.32 * np.clip((t - 0.05) / 0.08, 0, 1)
            phase = np.cumsum(2 * np.pi * freq / rate)
            wave = sum(
                np.sin(k * phase + rng.uniform(0, 6)) / k**1.25 for k in range(1, 7)
            )
            pick = rng.normal(0, 0.24, len(t)) * np.exp(-680 * t)
            attack = rng.uniform(0.0004, 0.003)
            envelope = (
                np.minimum(t / attack, 1)
                * np.exp(-t * rng.uniform(9, 18))
                * np.minimum((t[-1] - t) / 0.01, 1)
            )
            y[a : a + len(t)] += rng.uniform(0.35, 1) * (wave * envelope + pick)
    return y / max(abs(y)), (starts / rate).tolist()


def cases():
    for rate in (24000, 44100, 48000):
        for seed in range(37001, 37005):
            for kind, style in STYLES.items():
                dry, truth = render(kind, rate, seed)
                noise = np.random.default_rng(seed + 672).normal(size=len(dry))
                fx = lfilter([0.38], [1, -0.62], np.tanh(dry * 7))
                for gap, g in ((0.047, 0.28), (0.083, 0.17)):
                    n = round(rate * gap)
                    fx[n:] += g * fx[:-n]
                for label, x in (("dry", dry), ("fx", fx)):
                    for noisy in (False, True):
                        y = x + noise * np.std(x) * 10 ** (-10 / 20) if noisy else x
                        yield (
                            kind,
                            label + ("+noise" if noisy else ""),
                            style,
                            rate,
                            truth,
                            y[:, None],
                        )


def labelled(root):
    for kind, (x, rate), notes in examples(root):
        if kind == "guitar":
            yield "IDMT", "real", "strum", rate, sorted(t for t, _ in notes), x


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "baseline", help="Trusted copy of scripts/core/events.py from 2aedac1"
    )
    parser.add_argument("--root", type=Path, help="Private IDMT evaluation root")
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("baseline", args.baseline)
    if spec is None or spec.loader is None:
        raise ValueError("Expected a trusted Python source module")
    baseline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(baseline)
    groups = defaultdict(list)
    elapsed = np.zeros(3)
    seconds = 0
    for kind, signal, style, rate, truth, x in (
        labelled(args.root) if args.root else cases()
    ):
        seconds += len(x) / rate
        pre = perf_counter()
        old = baseline.detect_interval(x, rate, 0.15, style)
        t0 = perf_counter()
        _, points = attack_candidates(x, rate, 0.15, style)
        t1 = perf_counter()
        candidate = detect_interval(x, rate, 0.15, style, instrument="guitar")
        elapsed += [t0 - pre, t1 - t0, perf_counter() - t1]
        assert not candidate or (np.diff(candidate) > 0).all()
        for label, result in (
            ("preview", old),
            ("base", points),
            ("hybrid", candidate),
        ):
            for group in ("all",) if args.root else ("all", kind, signal):
                groups[group, label].append((truth, [s / rate for s in result]))
    for key, rows in groups.items():
        a, b, c, d = [metrics(rows, ms) for ms in (2, 5, 10, 30)]
        print(
            *key,
            *(round(s["f1"], 4) for s in (a, b, c, d)),
            round(b["precision"], 4),
            b["false_positives"],
            b["misses"],
        )
    print(seconds, "seconds", elapsed)


if __name__ == "__main__":
    main()
