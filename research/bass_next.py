"""Compare bass clocks on synthetic and optional public data with a frozen engine."""

import argparse
import io
import json
import sys
from collections import defaultdict
from importlib import import_module
from pathlib import Path
from time import process_time
from zipfile import ZipFile

import numpy as np
from onset_holdout import signal
from strings_transfer import tracks

from core import bass_overlap as engine
from core.events import detect
from evaluate_onsets import metrics
from performance_analysis import _measure
from studio import audio_io


def pluck(seed, rate):
    """Random plucking point and independently damped, inharmonic partials."""
    rng = np.random.default_rng(seed)
    starts = np.rint(rate * np.cumsum(rng.uniform(0.15, 0.37, 9))).astype(int)
    x = np.zeros(starts[-1] + rate)
    t = np.arange(round(0.6 * rate)) / rate
    for start in starts:
        pitch = 41.203 * 2 ** (int(rng.integers(0, 21)) / 12)
        pluck_at = rng.uniform(0.08, 0.4)
        pickup = rng.uniform(0.13, 0.3)
        decay = rng.uniform(3, 10)
        rise = rng.uniform(0.001, 0.038)
        wave = np.zeros_like(t)
        for h in range(1, 14):
            f = pitch * h * np.sqrt(1 + 0.0001 * h * h)
            gain = np.sin(np.pi * h * pluck_at) * np.sin(np.pi * h * pickup) / h**1.5
            wave += gain * np.exp(-(decay + h) * t) * np.cos(2 * np.pi * f * t)
        x[start : start + len(t)] += (
            rng.uniform(0.2, 0.6) * wave * (1 - np.exp(-t / rise))
        )
    x += rng.normal(0, 0.005 * np.std(x), len(x))
    return x, (starts / rate).tolist()


def synthetic():
    # Resolve the requested engine before this generator alters sys.path.
    synth = import_module("bass_overlap").synth
    for i in range(96):
        rate = (24000, 44100, 48000)[i % 3]
        for name in (
            "isolated",
            "release",
            "overlap",
            "noise",
            "effects",
            "noise-effects",
        ):
            x, _, truth = synth(803711 + i, rate, name)
            yield name, x, rate, truth
        for name in ("repeat", "slide", "slow"):
            x, truth = signal("bass", name, rate, 930011 + i)
            yield name, x, rate, truth
        x, truth = pluck(916211 + i, rate)
        yield "pluck", x, rate, truth


def recorded(idmt, filo, stems=("Fried-Bananas", "Soon")):
    if idmt:
        for label, _, _, wav, truth in tracks(idmt, None):
            if label == "bass":
                yield "idmt", io.BytesIO(wav), truth
    if filo:
        midi = import_module("mido")
        with ZipFile(filo / "tail") as z:
            for key in stems:
                data = z.read(
                    "FiloBass ISMIR Publication/midi_fully_aligned/" + key + ".mid"
                )
                truth = []
                elapsed = 0.0
                for msg in midi.MidiFile(file=io.BytesIO(data)):
                    elapsed += msg.time
                    if msg.type == "note_on" and msg.velocity:
                        truth.append(elapsed)
                yield key, filo / (key + ".wav"), truth


def record(rows, name, truth, samples, rate, seconds):
    if samples != sorted(set(samples)):
        raise ValueError("Unordered markers")
    pred = [p / rate for p in samples]
    scores = [metrics([(truth, pred)], t)["matches"] for t in (2, 5, 10, 30, 50)]
    rows[name].append([len(truth), len(pred), *scores, seconds])


def main(args):
    print("Engine", engine.__file__, file=sys.stderr)
    rows = defaultdict(list)
    for name, x, rate, truth in synthetic():
        start = process_time()
        samples = detect(x[:, None], rate, 100, 16, "finger")
        record(rows, name, truth, samples, rate, process_time() - start)
    for name, path, truth in recorded(args.idmt, args.filo):
        rate = audio_io.info(path).samplerate
        if isinstance(path, io.BytesIO):
            path.seek(0)
        start = process_time()
        samples, _, _ = _measure(path, 100, None, "bass", "finger")
        record(rows, name, truth, samples, rate, process_time() - start)
    print(json.dumps(rows))


def compare(paths):
    old, new = [json.loads(path.read_text()) for path in paths]
    for name in old:
        a, b = np.array(old[name]), np.array(new[name])
        if not np.array_equal(a[:, :2], b[:, :2]):
            raise ValueError("Marker count changed")
        print(name, len(a))
        for v in (a, b):
            y, p, *m, cpu = v.sum(axis=0)
            print(int(y), int(p), np.round(2 * np.array(m) / (y + p), 5), round(cpu, 3))
        print("worse/better", sum(b[:, 3] < a[:, 3]), sum(b[:, 3] > a[:, 3]))
    groups = ("isolated", "release", "overlap", "noise", "effects", "noise-effects")

    def aggregate(source):
        rows = np.stack([np.asarray(source[k], dtype=float) for k in groups])
        if rows.ndim != 3 or rows.shape[1] == 0 or rows.shape[2] != 8:
            raise ValueError("Expected non-empty, aligned seed rows with eight fields")
        return rows.sum(axis=0)

    a, b = aggregate(old), aggregate(new)
    indices = np.random.default_rng(70632).integers(0, len(a), (4000, len(a)))
    denom = a[:, :2].sum(axis=1)
    delta = 2 * (b[:, 3] - a[:, 3])[indices].sum(axis=1) / denom[indices].sum(axis=1)
    for v in (a, b):
        y, p, _, m = v.sum(axis=0)[:4]
        print("overlap suite P/R/F1", m / p, m / y, 2 * m / (p + y))
    print("delta interval", np.percentile(delta, [2.5, 97.5]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--idmt", type=Path)
    parser.add_argument("--filo", type=Path)
    parser.add_argument("--compare", type=Path, nargs=2)
    args = parser.parse_args()
    if args.compare:
        compare(args.compare)
    else:
        main(args)
