"""Offline octave-pair selection. No shipped weights, no audio output."""

import argparse
import io
import os
import tempfile
import wave
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from beat_decode import guitar
from scipy.optimize import minimize
from scipy.special import expit

from tempo_estimate import estimate
from track_index import TrackIndex


def features(pcm, slow):
    x = np.frombuffer(pcm, dtype="<i2").astype(float)
    frames = x[: len(x) // 441 * 441].reshape(-1, 441)
    mag = np.log1p(np.abs(np.fft.rfft(frames * np.hanning(441))))
    positive = np.maximum(np.diff(mag, axis=0), 0)
    env = np.add.reduceat(positive, [0, 5, 24], axis=1)
    env -= env.mean(axis=0)
    clock = np.arange(len(env)) * slow / 6000
    phase = np.exp(2j * np.pi * np.outer([0.5, 1, 2, 4, 8], clock))
    return (abs(phase @ env) / np.maximum(1, abs(env).sum(axis=0))).ravel()


def collect(args, path):
    rows = []
    counts = [0, 0, 0]
    single_hits = 0
    for i, z in enumerate(args.audio):
        with ZipFile(z) as f:
            names = f.namelist()
            if len(names) > 60:
                names = names[60 * i : 60 * (i + 1)]
        for name, (raw, ref) in zip(names, guitar(z, args.labels, i), strict=True):
            group = name.split("_")[0]
            with wave.open(io.BytesIO(raw)) as src:
                assert (
                    src.getframerate() == 44100
                    and src.getnchannels() == 1
                    and src.getsampwidth() == 2
                )
                n = min(src.getnframes(), 16 * 44100)
                src.setpos((src.getnframes() - n) // 2)
                pcm = src.readframes(n)
            with wave.open(str(path / "guitar.wav"), "wb") as dst:
                dst.setparams((1, 2, 44100, 0, "NONE", "not compressed"))
                dst.writeframes(pcm)
            pair = estimate(TrackIndex(path)).candidates
            counts[len(pair)] += 1
            if len(pair) == 1:
                single_hits += int(abs(pair[0] / ref["bpm"] - 1) <= 0.03)
            if len(pair) != 2:
                continue
            slow, fast = sorted(pair)
            if abs(fast / slow - 2) >= 0.05:
                continue
            target = np.abs(np.array([slow, fast]) / ref["bpm"] - 1) <= 0.03
            rows.append(
                (
                    group,
                    features(pcm, slow),
                    target,
                    pair[0] == fast,
                    slow * fast < 120**2,
                )
            )
    print(counts, single_hits)
    return rows


def predict(x, y, test):
    mean = x.mean(axis=0)
    sd = x.std(axis=0).clip(1e-8)
    train = np.column_stack((np.ones(len(x)), (x - mean) / sd))

    def loss(w):
        z = train @ w
        penalty = w.copy()
        penalty[0] = 0
        return np.sum(np.logaddexp(0, z) - y * z) + penalty @ penalty / 2, train.T @ (
            expit(z) - y
        ) + penalty

    result = minimize(loss, np.zeros(train.shape[1]), jac=True, method="L-BFGS-B")
    if not result.success:
        raise RuntimeError(result.message)
    return expit(result.x[0] + ((test - mean) / sd) @ result.x[1:])


def score(rows):
    group, x, truth, first, prior = map(np.asarray, zip(*rows, strict=True))
    output = np.zeros(len(rows))
    for g in np.unique(group):
        test = group == g
        train = (~test) & truth.any(axis=1)
        output[test] = predict(x[train], truth[train, 1], x[test])
    for name, choice in (
        ("first", first),
        ("prior", prior),
        ("full", output > 0.5),
        ("guard", np.where(abs(output - 0.5) > 0.35, output > 0.5, -1)),
        (
            "agreement",
            np.where((abs(output - 0.5) > 0.35) & ((output > 0.5) == prior), prior, -1),
        ),
    ):
        offered = choice >= 0
        hit = offered & truth[np.arange(len(rows)), choice.astype(int)]
        print(
            name,
            int(hit.sum()),
            int(offered.sum()),
            int((~offered).sum()),
            [
                (int(hit[group == g].sum()), int(offered[group == g].sum()))
                for g in np.unique(group)
            ],
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("labels", type=Path)
    parser.add_argument("audio", nargs=6, type=Path)
    with (
        tempfile.TemporaryDirectory() as home,
        patch.dict(os.environ, HOME=home),
        patch("tempo_estimate.runtime.beats", return_value=None),
    ):
        root = Path(home) / "song"
        root.mkdir()
        score(collect(parser.parse_args(), root))
