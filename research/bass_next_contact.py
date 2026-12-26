"""Test acoustic onset clocks on published bass recordings and controlled schedules."""

import argparse
import hashlib
import io
import json
from collections import defaultdict
from importlib import import_module
from pathlib import Path
from time import process_time

import numpy as np
from bass_next import recorded, synthetic
from bass_next_decay import quiet
from bass_next_proposals import trial

from core.events import detect
from evaluate_onsets import pair
from performance_analysis import _measure
from studio import audio_io

FIRST = ("Fried-Bananas", "Soon", "Montmartre", "Namely-You", "I-ll-Remember-April")
FRESH = (
    "Three-Little-Words",
    "Dear-Old-Stockholm",
    "UMMG",
    "Come-Rain-or-Come-Shine",
    "Step-Lightly",
    "All-the-Things-You-Are",
)
CONFIRM = (
    "Satin-Doll",
    "Sonnymoon-for-Two",
    "On-Green-Dolphin-Street",
    "Honeysuckle-Rose",
)
TOLS = (2, 5, 10, 20, 50)


def yamaha(root):
    sf = import_module("soundfile")
    rate = 44100
    digest = hashlib.sha256()
    banks = defaultdict(list)
    for path in sorted((root / "samples").glob("*/*.flac")):
        digest.update(
            path.relative_to(root).as_posix().encode() + b"\0" + path.read_bytes()
        )
        x, r = sf.read(path)
        if r != rate or x.ndim != 1:
            raise ValueError("Expected mono 44.1 kHz FLAC")
        banks[path.parent.name].append(x)
    if (
        digest.hexdigest()
        != "7cdcc8dfcc1e6890f34ffc5e2cd41ce3af8421fb409e97088f68ff65d204ccec"
    ):
        raise ValueError("Check FreePats bass samples")
    for voice, bank in banks.items():
        for x in bank:
            yield voice + "_tail", np.pad(x, (rate // 5, rate // 5)), rate, [0.2]
        for i in range(60):
            rng = np.random.default_rng(83493 + i)
            starts = np.rint(np.cumsum(rng.uniform(0.17, 0.33, 12)) * rate).astype(int)
            for mode in ("legato", "cut", "soft"):
                y = np.zeros(starts[-1] + rate)
                for j, p in enumerate(starts):
                    note = bank[rng.integers(len(bank))]
                    length = round(0.35 * rate)
                    if mode == "cut" and j + 1 < len(starts):
                        length = (
                            starts[j + 1] - p - round(rng.uniform(0.01, 0.06) * rate)
                        )
                    wave = note[:length].copy()
                    fade = round((0.003 if mode == "cut" else 0.14) * rate)
                    wave[-fade:] *= np.linspace(1, 0, fade)
                    gain = 0.2 if mode == "soft" and j % 2 else 0.8
                    y[p : p + length] += gain * wave
                yield voice + "_" + mode, y, rate, (starts / rate).tolist()


def run(args):
    scores = defaultdict(list)

    def draw(name, truth, points, rate, cpu):
        if points != sorted(set(points)):
            raise ValueError("Check marker order")
        seconds = [t / rate for t in points]
        counts = [len(pair(truth, seconds, t)) for t in TOLS]
        scores[name].append([len(truth), len(seconds), *counts, cpu])

    for cases in (
        synthetic() if args.synthetic else (),
        quiet() if args.synthetic else (),
        yamaha(args.yr) if args.yr else (),
    ):
        for k, x, r, t in cases:
            start = process_time()
            y = detect(x[:, None], r, 100, 16, "finger")
            draw(k, t, y, r, process_time() - start)
    for k, path, t in recorded(
        args.idmt,
        args.filo,
        CONFIRM if args.confirm else FRESH if args.fresh else FIRST,
    ):
        r = audio_io.info(path).samplerate
        if isinstance(path, io.BytesIO):
            path.seek(0)
        start = process_time()
        y, _, _ = _measure(path, 100, None, "bass", "finger")
        draw(k, t, y, r, process_time() - start)
    return scores


def compare(paths):
    old, new = [json.loads(p.read_text()) for p in paths]
    for k in old:
        a, b = np.array(old[k]), np.array(new[k])
        if not np.array_equal(a[:, 0], b[:, 0]):
            raise ValueError("Changed labels")
        print(
            k,
            *np.sum(a[:, :-1], axis=0).astype(int),
            "delta",
            *np.sum((b - a)[:, 1:-1], axis=0).astype(int),
            "cpu",
            round(sum(a[:, -1]), 3),
            round(sum(b[:, -1]), 3),
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for flag in ("idmt", "filo", "yr"):
        cli.add_argument("--" + flag, type=Path)
    cli.add_argument("--compare", type=Path, nargs=2)
    groups = cli.add_mutually_exclusive_group()
    groups.add_argument("--fresh", action="store_true")
    groups.add_argument("--confirm", action="store_true")
    cli.add_argument("--synthetic", action="store_true")
    cli.add_argument(
        "--variant",
        choices=("current", "contact", "recover", "consensus"),
        default="current",
    )
    opts = cli.parse_args()
    if opts.compare:
        compare(opts.compare)
    else:
        with trial(opts.variant):
            print(json.dumps(run(opts)))
