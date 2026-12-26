"""Grouped calibration audit for markers eligible before timing-plan guards."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
from unittest.mock import patch

import confidence_rework as prior
import numpy as np
from confidence_dec26 import bins
from confidence_probe import selected

NAMES = ("mdb", "guitar", "bass")


def gather(root, name):
    # Keep all normal observations when assigning annotations and gaps.
    # Eligibility is a separate mask, never an extra fit feature.
    keep = []
    source = prior.sources

    def subset(folder, kind):
        for held, take in source(folder, kind):
            eligible = {m.sample for m in selected(take, "edit")}
            normal = [m.sample for m in selected(take, "normal")]
            if len(set(normal)) != len(normal) or not eligible.issubset(normal):
                raise ValueError("Ambiguous eligibility")
            keep.extend(p in eligible for p in normal)
            yield held, take

    with patch.object(prior, "sources", subset):
        rows = prior.extract(root, name)
    if len(rows) != len(keep):
        raise ValueError("Mask length mismatch")
    return np.column_stack((rows, keep))


def collect(root, cache):
    if any(cache.glob("*.npy")):
        raise ValueError("Use a fresh private cache")
    cache.mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=3) as pool:
        for name, data in zip(
            NAMES, pool.map(partial(gather, root), NAMES), strict=True
        ):
            np.save(cache / f"{name}.npy", data, allow_pickle=False)
            print(name, len(data), flush=True)


def estimates(dev, test):
    def fit(rows, target):
        # No separating evidence is available in a single-class subset.
        values = np.unique(rows[:, target])
        if len(values) == 1:
            return np.full(len(test), values[0])
        return prior.predict(rows, test, target)

    presence = fit(dev, 2)
    precise = fit(dev[dev[:, 2] == 1], 3)
    return presence, presence * precise


def stats(y, predictions, groups):
    _, index = np.unique(groups, return_inverse=True)
    n = index.max() + 1
    rng = np.random.default_rng(582)
    resamples = rng.integers(0, n, size=(4000, n))
    size = np.bincount(index)[resamples].sum(axis=1)
    loss = (predictions - y) ** 2
    result = {}
    for name, p, errors in zip(
        ("raw", "constant", "all", "eligible"), predictions, loss, strict=True
    ):
        result[name] = {
            "brier": float(errors.mean()),
            "ece": float(abs(np.bincount(bins(p, 10), weights=p - y)).sum() / len(y)),
        }
        if name in ("all", "eligible"):
            diff = np.bincount(index, weights=errors - loss[1])
            result[name].update(
                wins=int((diff < 0).sum()),
                delta95=np.quantile(
                    diff[resamples].sum(axis=1) / size, [0.025, 0.975]
                ).tolist(),
            )
    return result


def audit(data):
    train = data[:, 0] == 0
    mask = data[:, -1] == 1
    dev = data[train, :-1]
    fit = data[train & mask, :-1]
    test = data[~train & mask, :-1]
    all_estimates = estimates(dev, test)
    eligible_estimates = estimates(fit, test)
    result = {
        "dev": len(fit),
        "dev_hits": [int(fit[:, i].sum()) for i in (2, 3)],
        "test": len(test),
        "all_test": int((~train).sum()),
        "groups": len(np.unique(test[:, 1])),
    }
    for i, name in enumerate(("presence", "joint")):
        y = test[:, 2 + i]
        constant = np.full(len(y), fit[:, 2 + i].mean())
        predictions = np.stack(
            [test[:, 4], constant, all_estimates[i], eligible_estimates[i]]
        )
        result[name] = {
            "matches": int(y.sum()),
            "prior": float(constant[0]),
            **stats(y, predictions, test[:, 1]),
        }
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("cache", type=Path)
    cli.add_argument("--extract", type=Path)
    args = cli.parse_args()
    if args.extract:
        collect(args.extract, args.cache)
    else:
        for name in NAMES:
            print(
                name,
                json.dumps(
                    audit(np.load(args.cache / f"{name}.npy", allow_pickle=False)),
                    indent=2,
                ),
            )
