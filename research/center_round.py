"""Fixed multiscale rising envelope experiment. Never a source coordinate."""

import argparse
from pathlib import Path
from statistics import mean

import numpy as np
from centers import labels, onset, sf

from core.groove import p_center


def estimate(x, rate, *, envelope=True):
    hop = round(rate * 0.002)
    rms = np.sqrt(np.mean(x[: 60 * hop].reshape(60, -1) ** 2, axis=1))
    # Do not count a tremolo or oscillation below an earlier peak twice.
    weights = (
        np.diff(np.maximum.accumulate(rms), prepend=0)
        if envelope
        else np.maximum(0, np.diff(rms**2, prepend=0))
    )
    return (
        mean(
            float(np.average(np.arange(n) + 0.5, weights=weights[:n]))
            for n in (30, 45, 60)
        )
        * hop
        * 1000
        / rate
    )


def evaluate(folder):
    conditions, _ = labels(folder)
    for db in (-40, -30, -50):
        pairs = []
        for i in range(1, 10):
            path = folder / f"Audio_{i}.mp3"
            header = path.read_bytes()[:128]
            (name,) = [k for k in conditions if k.encode() in header]
            x, rate = sf.read(path)
            t = onset(x, rate, db)
            base = 1000 * (p_center(x, rate, t) - t) / rate
            candidate = estimate(x[t:], rate)
            rise = estimate(x[t:], rate, envelope=False)
            ys = conditions[name]
            pairs.append(
                [
                    [abs(v - mean(ys)), mean(abs(v - y) for y in ys)]
                    for v in (base, candidate, rise)
                ]
            )
        print(db, np.mean(pairs, axis=0).round(3).tolist())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    evaluate(parser.parse_args().folder)
