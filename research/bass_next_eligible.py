"""Measure pre-planner edit eligibility on known starts, without making edits."""

import argparse
from collections import Counter
from itertools import chain

import numpy as np
from bass_next import synthetic
from bass_next_decay import quiet
from bass_next_proposals import trial

from core.events import detect, rms_blocks
from performance_analysis import _measurements


def eligible(x, rate, truth):
    x = x[:, None]
    positions = detect(x, rate, 100, 16, "finger")
    levels = []
    for i, p in enumerate(positions):
        stop = min(
            p + round(0.04 * rate),
            positions[i + 1] if i + 1 < len(positions) else len(x),
        )
        levels.append(float(np.sqrt(np.mean(x[p:stop] ** 2))))
    data = (positions, rms_blocks(x, rate), levels)
    rows, _ = _measurements(
        data, [], "bass", rate, len(x), 100, None, len(x), start=0, style="finger"
    )
    counts = Counter()
    for row in rows:
        if row["editable"]:
            counts["eligible"] += 1
            error = min(abs(t - row["sample"] / rate) for t in truth)
            for tol in (5, 20, 50):
                counts[f"outside_{tol}ms"] += int(error > tol / 1000)
    return counts


def main():
    summary = {}
    for name, x, r, truth in chain(synthetic(), quiet()):
        if name in ("release", "noise", "noise-effects", "soft"):
            summary.setdefault(name, Counter()).update(eligible(x, r, truth))
    for k, v in summary.items():
        print(k, dict(v))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--variant",
        choices=("current", "contact", "recover", "consensus"),
        default="current",
    )
    with trial(cli.parse_args().variant):
        main()
