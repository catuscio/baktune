"""Compare paired decoders using already collected model outputs, offline."""

import argparse
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from unittest.mock import patch

import numpy as np
from beat_ensemble_score import paired

from evaluate_onsets import metrics
from models import beat_this as bt

_original_bar = bt._bar_support


def recurring(logits, ticks, strength):
    marked = _original_bar(logits, ticks, strength)
    strong = set(ticks[marked & (logits >= 3)])
    # Only fill one interior gap. The decoder still requires a local
    # positive maximum from at least one model's downbeat head.
    for period in (3, 4, 6):
        interior = [t for t in strong if t + 2 * period in strong]
        if interior:
            marked |= np.isin(ticks, np.asarray(interior) + period) & (logits > -1)
    return marked


def isolated_gap(logits, ticks, strength):
    marked = _original_bar(logits, ticks, strength)
    strong = set(ticks[marked & (logits >= 3)])
    accepted = set(ticks[marked])
    for t in strong:
        for k in (3, 4, 6):
            if t + 2 * k not in strong or (
                t - k not in strong and t + 3 * k not in strong
            ):
                continue
            if accepted.isdisjoint(range(t + 1, t + 2 * k)):
                marked |= (ticks == t + k) & (logits > -1)
    return marked


def measure(rows, old):
    methods = (old._paired_markers, bt._paired_markers)
    times = [[], []]
    down = [[], [], []]
    changed = [0, 0]
    for i, (ref, z) in enumerate(rows):
        args = (*z[:, 0], ref["duration"])
        if not i:
            for fn in methods:
                fn(*args)
        out = {}
        for idx in (i % 2, 1 - i % 2):
            start = perf_counter_ns()
            out[idx] = methods[idx](*args)
            times[idx].append((perf_counter_ns() - start) / 1e6)
        np.testing.assert_array_equal(out[0][0], out[1][0])
        assert out[0][1] == out[1][1]
        down[0].append((ref["downbeats"], out[0][1]))
        for k, method in enumerate((recurring, isolated_gap)):
            with patch.object(bt, "_bar_support", method):
                trial = bt._paired_markers(*args)
            np.testing.assert_array_equal(out[0][0], trial[0])
            changed[k] += trial[1] != out[0][1]
            down[k + 1].append((ref["downbeats"], trial[1]))
    print(
        "rows",
        len(times[0]),
        "ms",
        *[round(median(t), 4) for t in times],
        "changed",
        changed,
    )
    if any(x for x, _ in down[0]):
        for tol in (70, 20):
            print(tol, *[round(metrics(group, tol)["f1"] * 100, 3) for group in down])
    return times


if __name__ == "__main__":
    from importlib import import_module

    parser = argparse.ArgumentParser()
    parser.add_argument("prefixes", nargs="+", type=str)
    args = parser.parse_args()
    paths = [(Path(f"{p}small.json"), Path(f"{p}full.json")) for p in args.prefixes]
    measure(paired(paths), import_module("beat_baseline"))
