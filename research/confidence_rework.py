"""Research only. Separate marker presence from precise placement."""

import argparse
import json
from pathlib import Path

import numpy as np
from confidence_dec26 import bins, sources
from confidence_probe import selected
from groove_transfer import match
from scipy.optimize import minimize
from scipy.special import expit


def extract(root, name):
    groups = [{}, {}]
    rows = []
    for held, take in sources(root, name):
        group = groups[held].setdefault(take.cluster, len(groups[held]))
        markers = selected(take, "normal")
        samples = [m.sample for m in markers]
        if samples != sorted(samples) or take.truth != sorted(take.truth):
            raise ValueError("Markers and annotations must be sorted")
        pairs = match(take.truth, samples, round(0.020 * take.rate))
        errors = {i: abs(samples[i] - take.truth[j]) for j, i in pairs}
        for i, m in enumerate(markers):
            gaps = [
                min(1.0, abs(m.sample - samples[j]) / take.rate)
                if 0 <= j < len(samples)
                else 1.0
                for j in (i - 1, i + 1)
            ]
            if not 0 <= m.confidence <= 1:
                raise ValueError("Invalid score")
            rows.append(
                (
                    held,
                    group,
                    i in errors,
                    errors.get(i, np.inf) <= round(0.005 * take.rate),
                    m.confidence,
                    m.editable,
                    *gaps,
                )
            )
    if groups[0].keys() & groups[1].keys():
        raise ValueError("Overlapping groups")
    return np.asarray(rows, dtype=float)


def predict(train, test, target):
    def features(d):
        s = d[:, 4]
        return np.column_stack((s, s * s, d[:, 5], np.log1p(1000 * d[:, 6:])))

    x = features(train)
    center = x.mean(axis=0)
    scale = x.std(axis=0)
    scale[scale < 1e-8] = 1
    x = np.column_stack((np.ones(len(x)), (x - center) / scale))
    y = train[:, target]
    if len(np.unique(y)) != 2:
        raise ValueError("Need both outcome classes")

    def objective(b):
        z = x @ b
        reg = b.copy()
        reg[0] = 0
        return (np.logaddexp(0, z) - y * z).sum() + 0.5 * (reg @ reg), x.T @ (
            expit(z) - y
        ) + reg

    result = minimize(objective, np.zeros(x.shape[1]), jac=True, method="L-BFGS-B")
    if not result.success:
        raise RuntimeError(result.message)
    return expit(result.x[0] + ((features(test) - center) / scale) @ result.x[1:])


def evaluate(data):
    dev, test = data[data[:, 0] == 0], data[data[:, 0] == 1]
    if not len(dev) or not len(test):
        raise ValueError("Need development and test markers")
    detection = predict(dev, test, 2)
    placement = predict(dev[dev[:, 2] == 1], test, 3)
    report = {}
    for name, target, p in (
        ("presence", 2, detection),
        ("conditional", 3, placement),
        ("joint", 3, detection * placement),
    ):
        conditional = name == "conditional"
        mask = test[:, 2] == 1 if conditional else np.ones(len(test), dtype=bool)
        y = test[mask, target]
        prior = (dev[dev[:, 2] == 1] if conditional else dev)[:, target].mean()
        predictions = np.stack([test[mask, 4], np.full_like(y, prior), p[mask]])
        loss = (predictions - y) ** 2
        group = test[mask, 1].astype(int)
        delta = np.bincount(group, weights=loss[2] - loss[1])
        report[name] = {
            "markers": len(y),
            "brier": loss.mean(axis=1).tolist(),
            "ece": [
                float(abs(np.bincount(bins(v, 10), weights=v - y)).sum() / len(y))
                for v in predictions
            ],
            "wins": int((delta < 0).sum()),
            "groups": len(np.unique(group)),
        }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("dataset", choices=("mdb", "guitar", "bass"))
    args = parser.parse_args()
    print(json.dumps(evaluate(extract(args.root, args.dataset)), indent=2))
