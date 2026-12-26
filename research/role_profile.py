"""Noncommercial local experiment. Per-role marker triage with a held-out drummer."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import kit_enst as enst
import numpy as np
import reabeat
from scipy.io import wavfile
from scipy.optimize import minimize
from scipy.special import expit

from analyze import onset_events
from core.onsets import select


def features(x, events):
    # Four 11.6 ms windows around the marker at 22.05 kHz. Normalize per recording, never by labels.
    t = np.array([h.sample for h in events], dtype=int)
    if not len(t):
        return np.empty((0, 34))
    blocks = np.pad(x.astype(float), (256, 768))[t[:, None] + np.arange(1024)]
    power = abs(np.fft.rfft(blocks.reshape(-1, 4, 256) * np.hanning(256), axis=-1)) ** 2
    bands = np.log1p(np.add.reduceat(power, [0, 2, 4, 8, 16, 32, 64, 96], axis=-1))
    relative = bands - np.percentile(bands[:, 1:3], 90, axis=(0, 1))
    return np.column_stack(
        [
            relative.reshape(len(t), 32),
            [h.confidence for h in events],
            [np.log1p(h.strength) for h in events],
        ]
    )


def collect(root, drummer, *, augment=None):
    trials = []
    original = enst.references
    with TemporaryDirectory() as folder:
        path = Path(folder) / "mono.wav"
        current = {}

        def capture(paths):
            for role, src in paths.items():
                rate, x = wavfile.read(src)
                pcm = np.clip(
                    np.rint(reabeat.mono(x.astype(float), rate)), -32768, 32767
                ).astype("<i2")
                wavfile.write(path, reabeat.RATE, pcm)
                hits = select(onset_events(path, role), "normal")
                if augment is not None:
                    hits = augment(pcm, hits, role)
                current[role] = (
                    np.array([2 * h.sample for h in hits], dtype=int),
                    features(pcm, hits),
                )
            return {}

        def labels(waves, annotation):
            for role, truth, others, quiet in original(waves, annotation):
                t, x = current.pop(role)
                trials.append((drummer, role, t, x, truth, others, quiet))
                yield role, truth, others, quiet

        with (
            patch.object(enst, "engine", capture),
            patch.object(enst, "references", labels),
        ):
            enst.run(root, False, drummer)
    return trials


def fit(train):
    x = np.concatenate([row[3] for row in train])
    y = []
    for _, _, ts, _, truth, _, _ in train:
        j = 0
        for t in ts:
            while j < len(truth) and truth[j] < t - 882:
                j += 1
            match = j < len(truth) and truth[j] <= t + 882
            y.append(int(match))
            j += int(match)
    y = np.array(y)
    mean = x.mean(0)
    scale = np.maximum(x.std(0), 1e-6)
    a = np.column_stack([np.ones(len(x)), (x - mean) / scale])

    def obj(w):
        z = a @ w
        reg = w.copy()
        reg[0] = 0
        return np.sum(np.logaddexp(0, z) - y * z) + 2 * (reg @ reg), a.T @ (
            expit(z) - y
        ) + 4 * reg

    result = minimize(
        obj, np.zeros(a.shape[1]), jac=True, method="L-BFGS-B", options={"maxiter": 300}
    )
    if not result.success:
        raise ValueError(result.message)
    w = result.x
    return lambda v: expit(w[0] + ((v - mean) / scale) @ w[1:])


def main(root):
    rows = [row for d in (1, 2, 3) for row in collect(root, d)]
    scores = defaultdict(Counter)
    for role in enst.ROLES:
        for held in (1, 2, 3):
            model = fit([r for r in rows if r[0] != held and r[1] == role])
            for drummer, part, t, x, truth, others, quiet in rows:
                if drummer != held or part != role:
                    continue
                proba = model(x)
                for threshold in (0, 0.2, 0.4):
                    events = [(int(u), False) for u in t[proba >= threshold]]
                    for ms in (5, 20):
                        c = enst.measure(truth, others, quiet, events, ms)
                        for group in ("all", role, str(held)):
                            scores[group, threshold, ms].update(c)
    for key, c in sorted(scores.items()):
        print(
            *key,
            c["tp"],
            c["fp"],
            round(200 * c["tp"] / (c["labels"] + c["tp"] + c["fp"]), 2),
            round(100 * c["quiet_tp"] / c["quiet"], 2),
            round(100 * c["simultaneous_tp"] / c["simultaneous"], 2),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    main(parser.parse_args().root)
