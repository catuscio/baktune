"""Compare three public onset estimators against the same bass labels, without retiming."""

import argparse
from collections import defaultdict
from importlib import import_module
from itertools import chain
from pathlib import Path

import numpy as np
from bass_next import recorded
from bass_next_contact import CONFIRM, FIRST, FRESH
from bass_release import HOLDOUT, RETEST
from groove_transfer import match

from evaluate_onsets import pair
from performance_analysis import _measure

sf = import_module("soundfile")


def estimate(x, rate):
    aubio = import_module("aubio")
    librosa = import_module("librosa")
    hop = 256
    detector = aubio.onset("default", 1024, hop, rate)
    frames = np.pad(x, (0, -len(x) % hop)).reshape(-1, hop)
    peaks = [detector.get_last() / rate for frame in frames if detector(frame)[0]]
    yield "aubio", peaks
    yield "librosa", librosa.onset.onset_detect(y=x, sr=rate, units="samples") / rate


TOLS = (2, 5, 10, 20, 30, 50)


def agree(primary, other):
    return [(primary[i] + other[j]) / 2 for i, j in match(primary, other, 0.005)]


def run(args):
    totals = defaultdict(list)
    for key, path, truth in chain(
        recorded(args.idmt, args.first, FIRST),
        recorded(None, args.fresh, FRESH),
        recorded(None, args.confirm, CONFIRM),
        recorded(None, args.holdout, HOLDOUT),
        recorded(None, args.retest, RETEST),
    ):
        x, rate = sf.read(path, dtype="float32", always_2d=True)
        if hasattr(path, "seek"):
            path.seek(0)
        samples = _measure(path, 100, None, "bass", "finger")[0]
        group = "IDMT" if key == "idmt" else "Filo"
        predictions = {
            "BakTune": np.array(samples) / rate,
            **dict(estimate(x.mean(axis=1), rate)),
        }
        predictions["consensus"] = agree(predictions["BakTune"], predictions["aubio"])
        for method, found in predictions.items():
            totals[group, method].append(
                [len(truth), len(found), *[len(pair(truth, found, t)) for t in TOLS]]
            )
        print(key, len(truth), flush=True)
    for (group, method), rows in totals.items():
        a = np.asarray(rows)
        n, p, *hits = a.sum(axis=0)
        print(
            group,
            method,
            n,
            p,
            hits,
            np.round(200 * np.array(hits) / (n + p), 2),
            flush=True,
        )
        idx = np.random.default_rng(39153).integers(0, len(a), (4000, len(a)))

        def scores(b, idx=idx):
            s = np.asarray(b)[idx].sum(axis=1)
            return 200 * s[:, 3] / (s[:, 0] + s[:, 1])

        print(
            "5ms P/R",
            round(100 * hits[1] / p, 2),
            round(100 * hits[1] / n, 2),
            "BakTune minus method interval",
            np.round(
                np.percentile(
                    scores(totals[group, "BakTune"]) - scores(a), [2.5, 97.5]
                ),
                2,
            ),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("idmt", "first", "fresh", "confirm"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--holdout", type=Path)
    parser.add_argument("--retest", type=Path)
    run(parser.parse_args())
