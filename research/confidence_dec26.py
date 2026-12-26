"""Offline marker reliability audit with grouped train/test separation."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import confidence_probe as probe
import numpy as np
import precise_guitar
from bass_change import SPLITS
from bass_next import recorded
from groove_transfer import match


def sources(root, name):
    if name == "mdb":
        for take in probe.mdb(root / "p13/mdb"):
            yield take.cluster % 3 == 0, take
    if name == "guitar":
        folder = root / "p13/ag"
        for split in ("dev", "dev-rest", "test", "test-rest"):
            for player, _, audio, _, _, truth in precise_guitar.recordings(
                folder, split, folder / "audio.zip"
            ):
                yield (
                    player in precise_guitar.TEST,
                    probe.strings(player, audio, truth, "guitar", "picked"),
                )
    if name == "bass":
        dirs = {
            "first": "p13/bass2",
            "fresh": "next-bass/fresh",
            "confirm": "next-bass/confirm",
            "holdout": "bass-final/holdout",
            "retest": "bass-final/retest",
            "final": "bass-change/last",
        }
        for split, folder in dirs.items():
            for key, path, truth in recorded(None, root / folder, SPLITS[split]):
                yield (
                    split == "final",
                    probe.strings(key, path.read_bytes(), truth, "bass", "finger"),
                )


def bins(scores, n):
    return np.minimum(n - 1, np.floor(scores * n).astype(int))


def fit(dev):
    s, y = dev.T
    i = bins(s, 20)
    weights = np.bincount(i, minlength=20) + 32
    hits = np.bincount(i, weights=y, minlength=20) + 32 * y.mean()
    # Pool adjacent violators by weighted mean, including empty bins.
    blocks = []
    for j in range(20):
        blocks.append((1, hits[j], weights[j]))
        while len(blocks) >= 2:
            a, b = blocks[-2:]
            if a[1] / a[2] <= b[1] / b[2]:
                break
            blocks[-2:] = [tuple(x + y for x, y in zip(a, b, strict=True))]
    return np.concatenate([np.full(n, h / w) for n, h, w in blocks])


def audit(root, name):
    tolerance = 20 if name == "mdb" else 5
    groups = [defaultdict(list), defaultdict(list)]
    clips = [0, 0]
    for held, take in sources(root, name):
        clips[held] += 1
        markers = probe.selected(take, "normal")
        samples = [m.sample for m in markers]
        if samples != sorted(samples) or take.truth != sorted(take.truth):
            raise ValueError("Markers and annotations must be sorted")
        radius = round(tolerance * take.rate / 1000)
        hits = {i for _, i in match(take.truth, samples, radius)}
        groups[held][take.cluster].extend(
            (m.confidence, int(i in hits)) for i, m in enumerate(markers)
        )
    if set(groups[0]) & set(groups[1]):
        raise ValueError("Overlapping groups")
    dev, test = [
        np.asarray([row for rows in group.values() for row in rows], dtype=float)
        for group in groups
    ]
    if not all(np.all((d >= 0) & (d <= 1)) for d in (dev, test)):
        raise ValueError("Invalid score")
    table = fit(dev)
    prior = dev[:, 1].mean()
    s, y = test.T
    p = np.stack((s, np.full_like(s, prior), table[bins(s, 20)]))
    loss = (p - y) ** 2
    ece = [abs(np.bincount(bins(v, 10), weights=v - y)).sum() / len(y) for v in p]
    lengths = np.array([len(rows) for rows in groups[1].values() if rows])
    diff = np.add.reduceat(loss[2] - loss[1], lengths.cumsum() - lengths)
    rng = np.random.default_rng(20261226)
    idx = rng.integers(len(lengths), size=(10000, len(lengths)))
    boot = diff[idx].sum(axis=1) / lengths[idx].sum(axis=1)
    return {
        "dataset": name,
        "tolerance_ms": tolerance,
        "clips": clips,
        "groups": list(map(len, groups)),
        "markers": [len(dev), len(test)],
        "precision": [prior, y.mean()],
        "order": ["raw", "constant", "isotonic"],
        "brier": loss.mean(axis=1).tolist(),
        "ece10": ece,
        "better_groups": int((diff < 0).sum()),
        "paired_delta_vs_constant_95": np.percentile(boot, [2.5, 97.5]).tolist(),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("dataset", choices=("mdb", "guitar", "bass"))
    args = cli.parse_args()
    print(json.dumps(audit(args.root, args.dataset), allow_nan=False))
