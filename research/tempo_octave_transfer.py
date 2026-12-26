"""Transfer the frozen GuitarSet octave selector to drum recordings. Local inputs only."""

import argparse
import io
import os
import tempfile
import wave
from collections import Counter
from itertools import chain
from math import gcd
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from beat_decode import drums
from beat_ensembles import clips as acoustic
from beat_ensembles import sf
from pulse_refine import clips as electronic
from scipy.signal import resample_poly
from tempo_pair_round import collect, features, predict

from tempo_estimate import estimate
from track_index import TrackIndex


def inputs(args):
    short, medium, long, annotations = args.gmd
    yield (
        "GMD",
        chain(
            drums(short, annotations),
            electronic(medium, annotations, "first"),
            electronic(medium, annotations, "next"),
            electronic(long, annotations, "long"),
        ),
    )
    for name, splits, archives in (
        ("BRID", ["brid"], args.brid),
        ("Candombe", ["early", "late"], args.candombe),
    ):
        audio, labels = archives
        yield (
            name,
            chain.from_iterable(
                acoustic(SimpleNamespace(audio=audio, annotations=labels, split=s))
                for s in splits
            ),
        )


def mono(raw):
    audio, rate = sf.read(io.BytesIO(raw), dtype="float32", always_2d=True)
    start = max(0, (len(audio) - 16 * rate) // 2)
    section = audio[start : start + 16 * rate]
    x = section[:, np.argmax(np.sum(section**2, axis=0))]
    if rate != 44100:
        div = gcd(rate, 44100)
        x = resample_poly(x, 44100 // div, rate // div)
    return np.clip(np.rint(x * 32768), -32768, 32767).astype("<i2").tobytes()


def measure(clips, root):
    rows = []
    counts = Counter()
    for raw, ref in clips:
        pcm = mono(raw)
        with wave.open(str(root / "drums.wav"), "wb") as dst:
            dst.setparams((1, 2, 44100, 0, "NONE", "not compressed"))
            dst.writeframes(pcm)
        tempos = estimate(TrackIndex(root)).candidates
        counts["total"] += 1
        if not tempos:
            counts["unknown"] += 1
            continue
        if len(tempos) == 1:
            counts["singleton"] += 1
            counts["correct_singleton"] += int(abs(tempos[0] / ref["bpm"] - 1) <= 0.03)
            continue
        slow, fast = sorted(tempos)
        if abs(fast / slow - 2) >= 0.05:
            counts["other_pair"] += 1
            continue
        truth = np.abs(np.array([slow, fast]) / ref["bpm"] - 1) <= 0.03
        counts["octave"] += 1
        counts["possible"] += int(truth.any())
        rows.append(
            (features(pcm, slow), truth, tempos[0] == fast, slow * fast < 120**2)
        )
    print(dict(counts), flush=True)
    return rows


def score(training, test):
    if not test:
        return
    x, y = training
    z, truth, first, prior = map(np.asarray, zip(*test, strict=True))
    probability = predict(x, y, z)
    fast = probability > 0.5
    confident = abs(probability - 0.5) > 0.35
    for name, choice in (
        ("first", first),
        ("prior", prior),
        ("full", fast),
        ("guard", np.where(confident, fast, -1)),
        ("agreement", np.where(confident & (fast == prior), prior, -1)),
    ):
        offered = choice >= 0
        hit = offered & truth[np.arange(len(test)), choice.astype(int)]
        print(
            name, int(hit.sum()), int(offered.sum()), int((~offered).sum()), flush=True
        )


def main(args):
    with (
        tempfile.TemporaryDirectory() as home,
        patch.dict(os.environ, HOME=home),
        patch("tempo_estimate.runtime.beats", return_value=None),
    ):
        folder = Path(home) / "train"
        folder.mkdir()
        _, x, truth, _, _ = map(np.asarray, zip(*collect(args, folder), strict=True))
        usable = truth.any(axis=1)
        training = x[usable], truth[usable, 1]
        print("eligible training rows", int(usable.sum()), flush=True)
        root = Path(home) / "test"
        root.mkdir()
        total = []
        for name, clips in inputs(args):
            print(name, flush=True)
            rows = measure(clips, root)
            score(training, rows)
            total.extend(rows)
        print("all octave pairs")
        score(training, total)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("labels", type=Path)
    parser.add_argument("audio", type=Path, nargs=6)
    parser.add_argument("--gmd", type=Path, nargs=4, required=True)
    parser.add_argument("--brid", type=Path, nargs=2, required=True)
    parser.add_argument("--candombe", type=Path, nargs=2, required=True)
    main(parser.parse_args())
