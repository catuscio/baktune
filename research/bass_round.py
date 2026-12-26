"""Evaluate held-out bass placement from local energy and marker context."""

import argparse
import io
from multiprocessing import get_context
from pathlib import Path

import numpy as np
from bass_attack import fashion
from bass_change import SPLITS
from bass_next import recorded
from confidence_probe import strings
from groove_transfer import match

from studio import audio_io


def profile(wav, truth):
    take = strings("", wav, truth, "bass", "finger")
    y, rate = audio_io.read(io.BytesIO(wav))
    if y.ndim == 2:
        y = y[:, 0]
    samples = np.array([m.sample for m in take.markers], dtype=int)
    s = round(rate * 0.005)
    w = np.lib.stride_tricks.sliding_window_view(
        np.pad(y, (4 * s + 1, 4 * s)), 8 * s + 1
    )[samples].astype(float)

    def contour(x):
        power = np.mean(x.reshape(len(x), 8, s) ** 2, axis=2)
        energy = np.log(power + 1e-12)
        return np.clip(energy - energy.mean(axis=1, keepdims=True), -8, 8)

    confidence = np.array([m.confidence for m in take.markers])
    editable = np.array([m.editable for m in take.markers])
    gaps = np.log1p(
        1000
        * np.minimum(1, np.diff(samples, prepend=-rate, append=len(y) + rate) / rate)
    )
    features = np.column_stack(
        (
            confidence,
            confidence**2,
            editable,
            gaps[:-1],
            gaps[1:],
            contour(w[:, 1:]),
            contour(np.diff(w, axis=1)),
        )
    )
    return rate, np.array(take.truth), samples, features


def batch(args):
    root, group = args
    if isinstance(group, int):
        return [
            profile(w.getvalue(), t)
            for _, _, w, t in fashion(root / "bass-attack/fashion.zip", group)
        ]
    _split, folder, key = group
    _, path, truth = next(recorded(None, root / folder, [key]))
    return [profile(path.read_bytes(), truth)]


def collect(root, workers):
    dirs = {
        "first": "p13/bass2",
        "fresh": "next-bass/fresh",
        "confirm": "next-bass/confirm",
        "holdout": "bass-final/holdout",
        "retest": "bass-final/retest",
        "final": "bass-change/last",
    }
    groups = [1, 2, 3] + [
        (split, folder, key) for split, folder in dirs.items() for key in SPLITS[split]
    ]
    with get_context("spawn").Pool(workers) as pool:
        yield from zip(
            groups, pool.imap(batch, [(root, g) for g in groups]), strict=True
        )


def extract(root, folder, workers):
    folder.mkdir(exist_ok=True)
    if any(folder.glob("*.npz")):
        raise ValueError("Use a fresh cache directory")
    for index, (group, rows) in enumerate(collect(root, workers)):
        label = (
            ("rr1" if group == 1 else "rr23")
            if isinstance(group, int)
            else ("last" if group[0] == "final" else "dev")
        )
        np.savez(folder / f"{label}-{index}.npz", *(x for row in rows for x in row))
        print(index, label, len(rows), flush=True)


def read(folder, label):
    rows = []
    for path in sorted(folder.glob(label + "-*.npz")):
        with np.load(path, allow_pickle=False) as data:
            rows.extend(zip(*[iter(data.values())] * 4, strict=True))
    return rows


def aligned(rows):
    for rate, truth, samples, features in rows:
        j, i = (
            np.asarray(list(match(truth, samples, round(0.020 * rate))), dtype=int)
            .reshape(-1, 2)
            .T
        )
        delta = truth[j] - samples[i]
        yield features[i], 1000 * delta / rate, abs(delta) <= round(rate * 0.005)


def learn(dev, *, location=False):
    from scipy.optimize import minimize
    from scipy.special import expit

    x, delta, hit = map(np.concatenate, zip(*aligned(dev), strict=True))
    if location:
        x = x[:, 3:]
    mean = x.mean(0)
    scale = x.std(0)
    scale[scale < 1e-8] = 1

    def design(f):
        return np.column_stack((np.ones(len(f)), (f - mean) / scale))

    a = design(x)
    reg = np.eye(a.shape[1])
    reg[0, 0] = 0
    shift = np.linalg.solve(a.T @ a + 100 * reg, a.T @ delta)

    if location:
        return lambda f: design(f[:, 3:]) @ shift

    def objective(b):
        z = a @ b
        return np.sum(np.logaddexp(0, z) - hit * z) + 0.5 * b @ reg @ b, a.T @ (
            expit(z) - hit
        ) + reg @ b

    result = minimize(objective, np.zeros(a.shape[1]), method="L-BFGS-B", jac=True)
    if not result.success:
        raise RuntimeError(result.message)

    def predict(f):
        b = design(f)
        return np.clip(b @ shift, -4, 4), expit(b @ result.x)

    return predict


def compare(rows, predict, cap=None):
    stats = np.empty((len(rows), 2, 2), dtype=int)
    n = 0
    for k, (rate, truth, samples, features) in enumerate(rows):
        if cap is None:
            shift, _ = predict(features)
        else:
            shift = np.clip(predict(features), -cap, cap)
            shift[(np.expm1(features[:, 3:5]) < 128).any(axis=1)] = 0
        proposal = samples + np.rint(shift * rate / 1000).astype(int)
        # Preserve the final marker, points near zero and both sides of
        # any gap that could close under two 4 ms shifts.
        boundary = (samples < 0.005 * rate) | (
            np.arange(len(samples)) == len(samples) - 1
        )
        close = np.diff(samples) <= round(0.009 * rate)
        held = boundary | np.r_[False, close] | np.r_[close, False]
        proposal[held] = samples[held]
        if np.any(np.diff(proposal) <= 0) or np.any(proposal < 0):
            raise ValueError("Unordered proposal")
        n += len(truth) + len(samples)
        for mode, points in enumerate((samples, proposal)):
            for i, ms in enumerate((5, 20)):
                stats[k, mode, i] = sum(
                    1 for _ in match(truth, points, round(ms * 0.001 * rate))
                )
    return stats, n


def score(dev, rows, predict):
    from confidence_dec26 import bins

    stats, n = compare(rows, predict)
    f, _, hit = map(np.concatenate, zip(*aligned(rows), strict=True))
    _, prob = predict(f)
    prior = np.mean(np.concatenate([r[-1] for r in aligned(dev)]))
    print(
        "tracks, markers, denominator, matches",
        len(rows),
        sum(len(r[2]) for r in rows),
        n,
        stats.sum(0),
    )
    print("F1", stats.sum(0) * 2 / n)
    changes = stats[:, 1] - stats[:, 0]
    print("wins", (changes > 0).sum(0), "losses", (changes < 0).sum(0))
    for p in (np.full(len(hit), prior), prob):
        print(
            "n, prior, brier, ece",
            len(hit),
            prior,
            np.mean((p - hit) ** 2),
            abs(np.bincount(bins(p, 10), weights=p - hit)).sum() / len(hit),
        )


def location_audit(training, tests, idmt):
    train = [r for rows in training for i, r in enumerate(rows) if i % 5]
    validation = [rows[::5] for rows in training]
    predict = learn(train, location=True)
    choices = []
    for cap in (2, 4):
        diffs = []
        for rows in validation:
            stats, n = compare(rows, predict, cap)
            diffs.append((stats[:, 1] - stats[:, 0]).sum(axis=0) * 2 / n)
        print("Development gain", cap, diffs)
        if all(d[1] >= 0 for d in diffs):
            choices.append((np.mean([d[0] for d in diffs]), -cap))
    if not choices:
        print("No qualifying cap")
        return
    cap = -max(choices)[1]
    predict = learn(training[0] + training[1], location=True)
    if idmt:
        tests["IDMT"] = [profile(w.getvalue(), t) for _, w, t in recorded(idmt, None)]
    for name, rows in tests.items():
        stats, n = compare(rows, predict, cap)
        diff = stats[:, 1] - stats[:, 0]
        print(
            "Location only",
            cap,
            name,
            len(rows),
            stats.sum(0),
            stats.sum(0) * 2 / n,
            "wins/losses",
            (diff > 0).sum(0),
            (diff < 0).sum(0),
        )


def audit(folder, idmt):
    dev, rr1, last, rr23 = [
        read(folder, label) for label in ("dev", "rr1", "last", "rr23")
    ]
    if list(map(len, (dev, rr1, last, rr23))) != [34, 300, 14, 600]:
        raise ValueError("Incomplete benchmark")
    location_audit((dev, rr1), {"Filo": last, "Fashion": rr23}, idmt)
    predict = learn(dev + rr1)
    for name, training, rows in (("FiloBass", dev, last), ("Fashionbass", rr1, rr23)):
        print(name, "pooled")
        score(training, rows, predict)
        print(name, "single-domain exploratory")
        score(training, rows, learn(training))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    p.add_argument("--extract", type=Path)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--idmt", type=Path)
    args = p.parse_args()
    if args.extract:
        extract(args.extract, args.cache, args.workers)
    else:
        audit(args.cache, args.idmt)
