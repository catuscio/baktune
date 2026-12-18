"""Synthetic decision-only benchmark. Run with PYTHONPATH=scripts."""

from collections import Counter
from itertools import pairwise

import numpy as np

from core.alignment import align
from core.groove import p_center
from core.quantize import optimize, plan

RATE = 48000
MS = RATE // 1000
STEP = MS * 125


def dtw_repeats(samples, refs):
    """Count extra uses of each reference in a standard global DTW path."""
    n, m = len(samples), len(refs)
    costs = np.full((n + 1, m + 1), np.inf)
    costs[0, 0] = 0
    prev = {}
    for i, s in enumerate(samples, 1):
        for j, r in enumerate(refs, 1):
            p = min(((i - 1, j - 1), (i - 1, j), (i, j - 1)), key=lambda ij: costs[ij])
            costs[i, j] = costs[p] + abs(s - r)
            prev[i, j] = p
    i, j = n, m
    repeated = 0
    while i and j:
        a, b = prev[i, j]
        repeated += int(b == j)
        i, j = a, b
    return repeated


def take(seed):
    rng = np.random.default_rng(seed)
    refs, rows, errors = [], [], []
    for i in range(48):
        grid = (i + 2) * STEP
        ref = grid + round(rng.normal(0, 2) * MS)
        if i % 11 != 4:
            refs.append(ref)
        offset = (12, -9, 8, -11)[i % 4] * (-1) ** seed
        error = (24 if i % 2 else -24) * MS if i in (6, 13, 25, 36, 41) else 0
        sample = ref + offset * MS + error + round(rng.normal(0, 1) * MS)
        flam = i in (2, 16, 31)
        for t in (
            [sample, sample + int(rng.integers(15 * MS, 45 * MS))] if flam else [sample]
        ):
            rows.append(
                {
                    "sample": t,
                    "source": "snare",
                    "sub": i % 4,
                    "vs_grid_ms": (t - grid) / MS,
                    "editable": "0" if flam else "1",
                    "flags": "",
                }
            )
            errors.append(error)
    return rows, refs, np.array(errors)


def ordered(rows, refs):
    """One-to-one assignment then least-cost ordered moves, no pocket prior."""
    samples = [r["sample"] for r in rows]
    active = [t for t, r in zip(samples, rows, strict=True) if r["editable"] == "1"]
    matched = dict(zip(active, align(active, refs, 85 * MS), strict=True))
    options = []
    for t in samples:
        ref = matched.get(t)
        if ref is None:
            options.append({0: 0.0})
            continue
        grid = round(t / STEP) * STEP
        options.append(
            {
                d: (0.2 * (t + d - grid) ** 2 + 0.8 * (t + d - ref) ** 2 + 0.35 * d * d)
                / MS**2
                for d in (0, grid - t, ref - t)
                if abs(d) <= 35 * MS
            }
        )
    # Transform the ordered path constraint to require a 12 ms gap.
    return optimize(
        [t - i * (12 * MS - 1) for i, t in enumerate(samples)], options, RATE
    )


def compare():
    stats = {name: Counter() for name in ("dry", "A", "B", "C")}
    dtw = dp = 0
    for seed in range(601, 625):
        rows, refs, errors = take(seed)
        samples = [r["sample"] for r in rows]
        dtw += dtw_repeats(samples, refs)
        matched = [r for r in align(samples, refs, 85 * MS) if r is not None]
        dp += len(matched) - len(set(matched))
        c = plan(rows, refs, RATE, 52 * STEP)
        for name, moves in (
            ("dry", np.zeros(len(rows), int)),
            ("A", [round(0.7 * (round(t / STEP) * STEP - t)) for t in samples]),
            ("B", ordered(rows, refs)),
            ("C", [p[2] for p in c]),
        ):
            d = np.asarray(moves)
            residual = np.abs(errors + d)
            stats[name].update(
                hits=len(rows),
                unwanted=int(((errors == 0) & (abs(d) > 3 * MS)).sum()),
                missed=int(((errors != 0) & (abs(d) <= 3 * MS)).sum()),
                error=int(residual.sum()),
                protected=int(
                    sum(
                        bool(m) and r["editable"] == "0"
                        for m, r in zip(d, rows, strict=True)
                    )
                ),
                close=sum(int(b - a < 12 * MS) for a, b in pairwise(samples + d)),
            )
    print(f"Reference reuse DTW={dtw} DP={dp}")
    for name, s in stats.items():
        mae = s.pop("error") / MS / s["hits"]
        print(name, dict(s), f"MAE={mae:.3f} ms")


def landmarks():
    origin = None
    age = np.arange(100 * MS) / MS
    for rise, hz in ((2, 120), (2, 55), (15, 55), (35, 55), (50, 55)):
        x = (
            np.sin(2 * np.pi * hz * age / 1000)
            * np.minimum(age / rise, 1)
            * np.exp(-age / 100)
        )
        point = p_center(x, RATE, 0)
        if hz == 120:
            origin = point
        else:
            assert origin is not None
            print(f"rise={rise} ms relative proxy={-12 + (point - origin) / MS:.2f} ms")


if __name__ == "__main__":
    compare()
    landmarks()
