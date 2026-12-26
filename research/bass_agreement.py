"""Nonlearned two-scale Haar onset agreement, offline paired test only."""

import argparse
import io
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import batched
from pathlib import Path

import numpy as np
from bass_attack import fashion
from bass_change import SPLITS
from bass_next import recorded

import performance_analysis as pa
from core.bass_contact import guard
from evaluate_onsets import pair
from studio import audio_io


def crossing(integral, step, half):
    # Centered two-sided Haar detail. Ratio thresholds are scale invariant.
    center = integral[:, step:-step]
    power = (
        integral[:, step + half : step + half + center.shape[1]]
        - 2 * center
        + integral[:, step - half : step - half + center.shape[1]]
    ) ** 2
    energy = power.reshape(len(power), 60, step).mean(-1)
    floor = np.maximum(energy[:, :17].mean(1), 1e-14)
    body = energy[:, 33:50].mean(1)
    # Require a sustained excess above both the old floor and a small
    # fraction of the new body. Bound single impulses at one vote each.
    threshold = np.maximum(4 * floor, body * 0.02)
    votes = np.clip(
        np.log2(np.maximum(energy[:, 18:46], 1e-16) / threshold[:, None]), -1, 1
    )
    total = np.cumsum(votes, axis=1)
    burst = total - np.minimum.accumulate(np.minimum(total, 0), axis=1)
    reached = burst >= 3
    end = reached.argmax(1)
    # Recover the last minimum before the first three net votes.
    indices = np.arange(votes.shape[1])
    start = np.where((indices < end[:, None]) & (burst == 0), indices + 1, 0).max(1)
    ok = (
        reached.any(1)
        & (body > 8 * floor)
        & (start > 0)
        & (start < 24)
        & (end - start <= 5)
    )
    return start - 12, ok


def candidate(y, rate, points):
    p = np.asarray(points, dtype=int)
    step = round(rate / 1000)
    valid = np.flatnonzero(
        (p >= 31 * step)
        & (p + 31 * step < len(y))
        & (np.diff(p, prepend=-rate) >= 0.128 * rate)
        & (np.diff(p, append=len(y) + rate) >= 0.128 * rate)
    )
    out = p.copy()
    if not len(valid):
        return out.tolist()
    windows = np.lib.stride_tricks.sliding_window_view(y, 62 * step)
    for i in range(0, len(valid), 64):
        ids = valid[i : i + 64]
        integral = np.cumsum(windows[p[ids] - 31 * step], axis=1, dtype=float)
        a, left = crossing(integral, step, max(1, round(step / 4)))
        b, right = crossing(integral, step, step)
        use = left & right & (abs(a - b) <= 2) & (a * b > 0)
        # Move halfway to the mean agreed center, capped at 4 ms.
        shift = np.rint((a + b + 1) * 0.25 * step).astype(int)
        limit = rate * 4 // 1000
        out[ids[use]] += np.clip(shift[use], -limit, limit)
    return out.tolist()


def trial(item):
    group, path, truth = item
    p, env, levels = pa._measure(path, 100, None, "bass", "finger")
    if isinstance(path, io.BytesIO):
        path.seek(0)
    x, r = audio_io.read(path, always_2d=True)
    y = x[:, np.argmax(np.einsum("ij,ij->j", x, x))]

    def slot(t):
        key, seconds, step = pa._position(t, r, 100, None)
        return key, abs(round(1000 * (t / r - seconds), 1)) >= 400 * step

    alt = guard(p, candidate(y, r, p), env, r, 0, slot)

    def rows(samples):
        return pa._measurements(
            (samples, env, levels),
            [],
            "bass",
            r,
            len(y),
            100,
            None,
            len(y),
            start=0,
            style="finger",
        )[0]

    old, new = rows(p), rows(alt)
    counts = Counter(
        files=1,
        labels=len(truth),
        markers=len(p),
        changed=sum(a != b for a, b in zip(p, alt, strict=True)),
        eligibility=sum(
            a["editable"] != b["editable"] for a, b in zip(old, new, strict=True)
        ),
    )
    for tol in (5, 20):
        for name, points in (("old", p), ("new", alt)):
            counts[name + str(tol)] = len(pair(truth, np.array(points) / r, tol))
        diff = counts[f"new{tol}"] - counts[f"old{tol}"]
        counts[f"win{tol}"] = int(diff > 0)
        counts[f"loss{tol}"] = int(diff < 0)
    return group, counts


def samples(root, idmt):
    for _, path, truth in recorded(idmt, None):
        yield "IDMT", path, truth
    for rr in (2, 3):
        for _, _, path, truth in fashion(root / "bass-attack/fashion.zip", rr):
            yield "Fashionbass", path, truth
    folders = {
        "first": "p13/bass2",
        "fresh": "next-bass/fresh",
        "confirm": "next-bass/confirm",
        "holdout": "bass-final/holdout",
        "retest": "bass-final/retest",
        "final": "bass-change/last",
    }
    for split, folder in folders.items():
        for _, path, truth in recorded(None, root / folder, SPLITS[split]):
            yield split, path, truth


def run(root, idmt, workers):
    totals = defaultdict(Counter)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for batch in batched(samples(root, idmt), workers * 4):
            for name, counts in pool.map(trial, batch):
                totals[name].update(counts)
                if name in SPLITS:
                    totals["FiloBass"].update(counts)
    for group, n in (("IDMT", 17), ("FiloBass", 48), ("Fashionbass", 600)):
        if totals[group]["files"] != n:
            raise ValueError("Incomplete set")
    for name, c in totals.items():
        print(
            name,
            dict(c),
            [
                round(200 * c[k] / (c["labels"] + c["markers"]), 4)
                for k in ("old5", "new5", "old20", "new20")
            ],
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("idmt", type=Path)
    cli.add_argument("--workers", type=int, default=3)
    args = cli.parse_args()
    run(args.root, args.idmt, args.workers)
