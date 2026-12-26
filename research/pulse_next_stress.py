"""Synthetic ambiguity checks on actual WAVs. No models or recordings."""

import argparse
import tempfile
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import numpy as np

from studio import audio_io
from tempo_estimate import _BPMS, _scores, estimate
from track_index import TrackIndex

RATE = 24000


def samples(seed):
    rng = np.random.default_rng(seed)
    t = np.arange(16 * RATE) / RATE
    attack = t[: RATE // 8]
    note = np.sin(attack * 2 * np.pi * 414) * np.exp(-attack * 28)

    def phrase(times):
        x = np.zeros_like(t)
        for at in times:
            i = round(at * RATE)
            if i + len(note) <= len(t):
                x[i : i + len(note)] += note
        return x

    for _ in range(60):
        yield "tone", np.sin(t * 2 * np.pi * rng.uniform(65, 650))
        yield "noise", rng.normal(0, 0.01, len(t))
        yield "sparse", phrase(rng.uniform(0.1, 15.8, 5))
        yield "random", phrase(rng.uniform(0.1, 15.8, 50))
        yield (
            "ramp",
            phrase(
                np.cumsum(
                    60 / np.linspace(rng.uniform(75, 85), rng.uniform(135, 145), 28)
                )
            ),
        )
        yield (
            "mixed",
            phrase(np.arange(0.2, 16, 60 / rng.uniform(75, 85)))
            + phrase(np.arange(0.2, 16, 60 / rng.uniform(105, 120))),
        )
        yield "steady", phrase(np.arange(0.2, 16, 60 / rng.uniform(75, 120)))


def run(seed, direct):
    counts = {}
    with (
        tempfile.TemporaryDirectory() as tmp,
        patch("tempo_estimate.runtime.beats", return_value=None),
    ):
        root = Path(tmp).resolve()
        wav = root / "guitar.wav"
        for label, x in samples(seed):
            audio_io.write(wav, x, RATE, subtype="FLOAT")
            if direct:
                from core.pulse import flux_pairs

                candidates = flux_pairs(wav, audio_io.info(wav), [], _scores, _BPMS)
            else:
                candidates = estimate(TrackIndex(root)).candidates
            counts.setdefault(label, Counter())[len(candidates)] += 1
    print(seed, counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--direct", action="store_true", help="Run only the new spectral fallback"
    )
    parser.add_argument("--seed", type=int, default=9726)
    args = parser.parse_args()
    run(args.seed, args.direct)
