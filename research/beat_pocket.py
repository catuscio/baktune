"""Paired test of timing proposals across uneven repeats and meter changes.

Compare with PYTHONPATH set to a frozen scripts/ tree. No audio or model use.
The injected error is independent of natural jitter. A shift smaller than
3 ms is ignored for detection counts only, as in timing_comparison.py.
"""

import argparse
import hashlib
import json
from collections import Counter, defaultdict

import numpy as np

from core.quantize import plan

RATE = 48000
MS = RATE // 1000


def case(rng, bars, meter, subdivision, change, direction="outward"):
    # Random signed tendencies including a true zero. Vary reference and
    # player timing independently. No reference or target overlap.
    beat = int(rng.integers(380, 730))
    center = rng.choice([-21, -15, -10, 0, 10, 15, 21], size=(2, meter))
    error = int(rng.choice([-1, 1])) * int(rng.integers(22, 35))
    err_at = int(rng.integers(0, bars * meter))
    rows, refs, errors = [], [], []
    for i in range(bars * meter):
        bar, b = divmod(i, meter)
        section = int(change and bar >= bars // 2)
        tick = (i + 1) * beat + beat * subdivision // 4
        natural = int(rng.integers(-2, 3))
        ref = tick + int(rng.integers(-2, 3))
        # Outward errors isolate readily audible slips. Independent signs
        # also create near-unisons which the planner deliberately leaves dry.
        bias = int(center[section, b])
        added = error if i == err_at else 0
        if direction == "outward" and bias:
            added = int(np.sign(bias)) * abs(added)
        t = ref + bias + natural + added
        rows.append(
            {
                "source": "snare",
                "sample": t * MS,
                "bar": bar + 1,
                "beat": b + 1,
                "section": section,
                "sub": ("1", "e", "&", "a")[subdivision],
                "vs_grid_ms": t - tick,
                "editable": 1,
                "flags": "",
            }
        )
        refs.append(ref * MS)
        errors.append(added)
    return rows, refs, errors


def measure(seed, direction="outward"):
    stats = defaultdict(Counter)
    digest = hashlib.sha256()
    rng = np.random.default_rng(seed)
    for bars in (2, 3, 4, 7, 10):
        for meter in (3, 4, 5, 7):
            for subdivision in range(4):
                for _ in range(4):
                    change = bars == 10
                    data = case(rng, bars, meter, subdivision, change, direction)
                    digest.update(json.dumps(data, sort_keys=True).encode())
                    rows, refs, errors = data
                    for reference in ([], refs):
                        moves = plan(rows, reference, RATE, refs[-1] + RATE)
                        for (_, _, shift), error in zip(moves, errors, strict=True):
                            for name in ("all", f"{bars}bars"):
                                stats[name].update(
                                    hits=1,
                                    unwanted=int(not error and abs(shift) > 3 * MS),
                                    injected=int(bool(error)),
                                    missed=int(bool(error) and abs(shift) <= 3 * MS),
                                    worse=int(
                                        bool(error)
                                        and abs(error + shift / MS) > abs(error)
                                    ),
                                    abs_samples=abs(error * MS + shift),
                                )
    print(digest.hexdigest())
    for name, row in stats.items():
        print(
            name, dict(row), "MAE ms", round(row["abs_samples"] / MS / row["hits"], 4)
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--split", choices=["dev", "test"], required=True)
    cli.add_argument(
        "--direction", choices=("outward", "independent"), default="outward"
    )
    args = cli.parse_args()
    measure(297534 if args.split == "dev" else 957218, args.direction)
