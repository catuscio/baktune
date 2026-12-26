"""Paired re-decoding of local public benchmark logits. No downloads or weights."""

import argparse
import json
from pathlib import Path

import numpy as np

from evaluate_onsets import metrics
from models.beat_this import _peaks, _tempo


def decode(row, mode):
    beat_logit, bar_logit = np.array(row["values"])
    threshold = 1.0 if mode == "strict" else 0.0
    beats = _peaks(beat_logit - threshold)
    if mode == "parabolic":
        frames = beats * 50
        indices = np.rint(frames).astype(int)
        good = (
            (indices > 0)
            & (indices < len(beat_logit) - 1)
            & (abs(indices - frames) < 1e-5)
        )
        idx = indices[good]
        left, right = beat_logit[idx - 1], beat_logit[idx + 1]
        frames[good] += (
            0.5 * (right - left) / np.maximum(2 * beat_logit[idx] - left - right, 1e-7)
        )
        beats = frames / 50
    beats = beats[beats < row["duration"]]
    aligned = set()
    for pos in _peaks(bar_logit - threshold):
        if not len(beats):
            if mode == "upstream":
                aligned.add(pos)
            continue
        nearest = beats[np.argmin(abs(beats - pos))]
        if mode == "upstream" or abs(nearest - pos) <= 0.12:
            aligned.add(nearest)
    return beats, sorted(aligned)


def tempo(beats, average):
    if len(beats) < 4:
        return None
    gaps = np.diff(beats)
    period = np.median(gaps)
    if average:
        close = gaps[abs(gaps / period - 1) < 0.15]
        if 2 * len(close) >= len(gaps):
            period = close.mean()
    v = 60 / period
    return round(v, 2) if 20 <= v <= 400 else None


def measure(rows, mode):
    pairs = [decode(r, mode) for r in rows]
    for i, key in enumerate(("beats", "downbeats")):
        group = [(r[key], markers[i]) for r, markers in zip(rows, pairs, strict=True)]
        if not any(x for x, _ in group):
            continue
        m = metrics(group, 70)
        print(
            mode,
            key,
            {
                k: round(m[k], 5)
                for k in (
                    "matches",
                    "false_positives",
                    "misses",
                    "f1",
                    "precision",
                    "recall",
                    "bias_ms",
                    "median_abs_ms",
                )
            },
            "f1_20ms",
            round(metrics(group, 20)["f1"], 5),
        )
    before = np.zeros(len(rows), dtype=bool)
    before_octave = before.copy()
    for name, estimator in (
        ("median", lambda b: tempo(b, False)),
        ("unguarded", lambda b: tempo(b, True)),
        ("final", _tempo),
    ):
        ratios = np.array(
            [
                (estimator(b) or 0) / r["bpm"]
                for (b, _), r in zip(pairs, rows, strict=True)
            ]
        )
        hits = abs(ratios - 1) <= 0.03
        octaves = np.min(abs(ratios[:, None] / [0.5, 1, 2] - 1), axis=1) <= 0.03
        if name == "median":
            before = hits
            before_octave = octaves
        print(
            name,
            "strict, octave, lost, gained, lost_octave, absent",
            hits.sum(),
            octaves.sum(),
            (before & ~hits).sum(),
            (~before & hits).sum(),
            (before_octave & ~octaves).sum(),
            (ratios == 0).sum(),
        )

    if mode == "baseline":
        small = [
            (b[:4], r["bpm"])
            for (b, _), r in zip(pairs, rows, strict=True)
            if len(b) >= 4
        ]
        original = [abs((tempo(b, False) or 0) / t - 1) <= 0.03 for b, t in small]
        candidate = [abs((tempo(b, True) or 0) / t - 1) <= 0.03 for b, t in small]
        print(
            "first four, total, original, unguarded, lost",
            len(small),
            sum(original),
            sum(candidate),
            sum(x and not y for x, y in zip(original, candidate, strict=True)),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    for file in args.files:
        print(file.name)
        for method in ("baseline", "upstream", "strict", "parabolic"):
            measure(json.loads(file.read_text()), method)
