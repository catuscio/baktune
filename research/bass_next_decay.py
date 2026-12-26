"""Research only. Check whether vetoing suspected releases loses soft notes."""

import argparse
import io
from collections import defaultdict
from pathlib import Path

import numpy as np
from bass_next import recorded
from bass_transfer import regularity

from core.events import _pitched_rise, detect
from evaluate_onsets import metrics
from performance_analysis import _measure
from studio import audio_io


def decay(x, r, p):
    b = round(r * 0.01)
    if p < 6 * b or p + 6 * b > len(x):
        return False
    prior = x[p - 6 * b : p - b]
    after = x[p + b : p + 6 * b]
    head = x[p : p + b]
    base = np.std(prior)
    if np.std(after) >= base or np.std(head) >= 1.4 * base:
        return False
    if abs(np.diff(head)).max() >= 1.5 * abs(np.diff(prior)).max():
        return False
    rise, period = _pitched_rise(x[p - 6 * b : p], x[p : p + 6 * b], r)
    return rise < 0.2 and period < 0.1


def protected(x, r, p):
    if not decay(x, r, p):
        return False
    b = round(r * 0.01)
    a = x[p - 6 * b : p - b]
    y = x[p + b : p + 6 * b]
    if np.std(x[p - b : p]) < 0.5 * np.std(a):
        return False
    ref, cur = abs(np.fft.rfft(np.stack([a, y]) * np.hanning(len(a))))
    return np.linalg.norm((cur - ref).clip(0)) <= 0.35 * np.linalg.norm(cur)


def quiet():
    for seed in range(96):
        rate = [24000, 44100, 48000][seed % 3]
        rng = np.random.default_rng(391711 + seed)
        starts = np.rint(rate * np.cumsum(rng.uniform(0.115, 0.24, 13))).astype(int)
        x = np.zeros(starts[-1] + rate)
        t = np.arange(round(rate * 0.38)) / rate
        for i, s in enumerate(starts):
            f = 55.0 if seed % 2 else 41.203 * 2 ** (int(rng.integers(0, 15)) / 12)
            phase = 2 * np.pi * t * f + rng.uniform(-3, 3)
            wave = sum(np.sin(h * phase) * h**-1.4 for h in range(1, 9))
            env = (1 - np.exp(-t / rng.uniform(0.0008, 0.009))) * np.exp(
                -rng.uniform(3, 7) * t
            )
            x[s : s + len(t)] += (
                wave * env * (rng.uniform(0.05, 0.45) if i % 2 else 0.95)
            )
        yield "soft", x, rate, (starts / rate).tolist()


def data(args):
    for name, x, r, t in quiet():
        yield name, x, r, t, detect(x[:, None], r, 100, 16, "finger")
    stems = ("Fried-Bananas", "Soon", "Montmartre", "Namely-You", "I-ll-Remember-April")
    for g, path, t in recorded(args.idmt, args.filo, stems):
        y, _, _ = _measure(path, 100, None, "bass", "finger")
        if isinstance(path, io.BytesIO):
            path.seek(0)
        x, r = audio_io.read(path, always_2d=True)
        yield g, x[:, 0], r, t, y


def main(args):
    rows = defaultdict(list)
    for g, x, r, t, y in data(args):
        rows[g, "current"].append((t, [p / r for p in y]))
        for f in (decay, protected):
            z = [p / r for p in y if not f(x, r, p)]
            rows[g, f.__name__].append((t, z))
    for (g, f), items in rows.items():
        ms = [metrics(items, t) for t in (5, 30, 50, 65)]
        print(
            g,
            f,
            sum(len(t) for t, y in items),
            sum(len(y) for t, y in items),
            [m["matches"] for m in ms],
            np.round([m["f1"] for m in ms], 5),
        )
    if args.idmt:
        print(
            "Lattice within 1ms, labels and predictions",
            np.array([regularity(t, y) for t, y in rows["idmt", "current"]]).sum(
                axis=0
            ),
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--idmt", type=Path)
    cli.add_argument("--filo", type=Path)
    main(cli.parse_args())
