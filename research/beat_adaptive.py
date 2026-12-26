"""Re-score the same saved paired logits, with bounded two-head interpolation."""

import argparse
from pathlib import Path

import numpy as np
from beat_ensemble_score import paired
from scipy.ndimage import maximum_filter1d
from scipy.special import expit

from evaluate_onsets import metrics
from models import beat_this as bt


def refine(markers, scores, duration):
    beats, downs = markers
    if len(beats) == 0 or scores.shape[-1] < 3:
        return markers
    result = beats.copy()
    agreement = np.ones(len(beats), dtype=bool)
    estimates, votes = [], []
    for head, prior in zip(scores[:, 0, :].astype(float), (0.6, 0.4), strict=True):
        peaks = (head > 0) & (head == maximum_filter1d(head, 7))
        candidates = np.rint(beats * 50).astype(int)[:, None] + np.arange(-1, 2)
        legal = (candidates > 0) & (candidates < len(head) - 1)
        near = candidates.clip(1, max(1, len(head) - 2))
        ok = legal & peaks[near]
        agreement &= ok.sum(axis=1) == 1
        k = near[np.arange(len(beats)), ok.argmax(axis=1)]
        a, b, c = head[k - 1], head[k], head[k + 1]
        curvature = 2 * b - a - c
        agreement &= (curvature > 0) & (abs(k - beats * 50) <= 1)
        vertex = k + 0.5 * (c - a) / np.maximum(curvature, 1e-8)
        estimates.append(vertex)
        votes.append(prior * expit(b) * np.clip(curvature, 0, 4))
    position = np.sum(np.array(estimates) * votes, axis=0) / np.maximum(
        np.sum(votes, axis=0), 1e-8
    )
    proposal = beats + np.clip(position / 50 - beats, -0.01, 0.01)
    use = agreement & (proposal >= 0) & (proposal < duration)
    result[use] = proposal[use]
    assert np.all(np.diff(result) > 0)
    mapped = dict(zip(beats, result, strict=True))
    return result, [float(mapped[d]) for d in downs]


def evaluate(rows):
    readings = []
    for ref, z in rows:
        heads = z[:, 0]
        duration = ref["duration"]
        base = bt._paired_markers(*heads, duration)
        trial = refine(base, heads, duration)
        assert np.all(abs(base[0] - trial[0]) <= 0.01000001)
        readings.append((ref, base, trial))
    return readings


def report(name, rows):
    changes = sum(np.count_nonzero(a[0] != b[0]) for _, a, b in rows)
    print(name, len(rows), changes, sum(len(a[0]) for _, a, _ in rows))
    reference = None
    for method in (1, 2):
        f1 = []
        for k, label in enumerate(("beats", "downbeats")):
            pairs = [(row[0][label], row[method][k]) for row in rows if row[0][label]]
            if k == 0 and pairs:
                inside = metrics(pairs, 19.99999)
                inclusive = metrics(pairs, 20)
                print(
                    "beat boundary",
                    inclusive["matches"] - inside["matches"],
                    "under 20 F1",
                    round(100 * inside["f1"], 3),
                    "median at 70",
                    round(metrics(pairs, 70)["median_abs_ms"], 3),
                )
            f1.extend(
                round(100 * metrics(pairs, tol)["f1"], 3) if pairs else None
                for tol in (20, 70)
            )
        estimates = [row[method][0] for row in rows]
        bpm = [bt.steady_tempo(x, bt._tempo(x)) or 0 for x in estimates]
        relative = np.abs(bpm / np.array([row[0]["bpm"] for row in rows]) - 1)
        print(
            method,
            f1,
            [int((relative <= tol).sum()) for tol in (0.002, 0.005, 0.01, 0.03)],
        )
        if reference is None:
            reference = relative <= 0.03
        else:
            print(
                "strict gains and losses",
                int((~reference & (relative <= 0.03)).sum()),
                int((reference & (relative > 0.03)).sum()),
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", nargs="+", action="append", required=True)
    args = parser.parse_args()
    pooled = []
    for name, *prefixes in args.group:
        if not prefixes:
            parser.error("Each group requires at least one pair prefix")
        paths = [(Path(p + "small.json"), Path(p + "full.json")) for p in prefixes]
        rows = evaluate(paired(paths))
        report(name, rows)
        pooled.extend(rows)
    report("pooled", pooled)
