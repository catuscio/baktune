"""Hold out complete seed families and use paired micro F1 bootstrap."""

import json
import sys
from pathlib import Path
from time import process_time

import numpy as np
from bass_overlap import accepted, metrics, prediction, synth

from core.bass_overlap import backtrack, select_bass

GROUPS = ("isolated", "release", "overlap", "noise", "effects", "noise-effects")
COUNT = 48


def validate(hybrid=False):
    indices = np.random.default_rng(24973).integers(0, COUNT, (4000, COUNT))
    report = {}
    counts = np.zeros((COUNT, 3), dtype=int)
    total = 0
    baseline = extra = 0.0
    for group in GROUPS:
        data = []
        scores = []
        for i in range(COUNT):
            x, rate, t = synth(
                (660031 if hybrid else 420011) + i, (24000, 44100, 48000)[i % 3], group
            )
            start = process_time()
            centers, d = accepted(x, rate)
            baseline += process_time() - start
            start = process_time()
            guarded = (
                select_bass(x[:, None], rate, centers, d)
                if hybrid
                else [backtrack(x, rate, p) for p in d]
            )
            extra += process_time() - start
            old = [prediction(x, rate, p) for p in d]
            markers = [[p / rate for p in items] for items in (d, old, guarded)]
            data.append((t, markers))
            scores.append([metrics([(t, m)], 5) for m in markers])
            total += len(d)
        matches = np.array([[s["matches"] for s in row] for row in scores])
        denominator = np.array([len(t) + len(m[0]) for t, m in data])
        counts += np.column_stack((matches[:, 0], matches[:, 2], denominator))
        f1 = 2 * matches / denominator[:, None]
        diff = (
            2
            * (matches[:, 2] - matches[:, 0])[indices].sum(axis=1)
            / denominator[indices].sum(axis=1)
        )
        item: dict = {
            "interval": np.percentile(diff, [2.5, 97.5]).tolist(),
            "regressions": int(sum(f1[:, 2] < f1[:, 0])),
            "largest_drop": float(np.min(f1[:, 2] - f1[:, 0])),
            "improved": int(sum(f1[:, 2] > f1[:, 0])),
        }
        for index, label in enumerate(("dsp", "previous", "candidate")):
            item[label] = {
                str(t): metrics([(truth, markers[index]) for truth, markers in data], t)
                for t in (2, 5, 10)
            }
        report[group] = item
        print(
            group,
            item["regressions"],
            item["improved"],
            item["largest_drop"],
            np.round(item["interval"], 4),
        )
        for key in ("dsp", "previous", "candidate"):
            print(
                key,
                *[
                    round(item[key]["5"][k], 4)
                    for k in ("precision", "f1", "worst_take_f1", "p95_abs_ms")
                ],
            )
    delta = (
        2
        * (counts[:, 1] - counts[:, 0])[indices].sum(axis=1)
        / counts[:, 2][indices].sum(axis=1)
    )
    report["aggregate"] = {
        "interval": np.percentile(delta, [2.5, 97.5]).tolist(),
        "f1": (2 * counts[:, :2].sum(axis=0) / counts[:, 2].sum()).tolist(),
        "points": total,
        "cpu_detection": baseline,
        "cpu_extra": extra,
    }
    print(report["aggregate"])
    return report


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(
        json.dumps(validate("--hybrid" in sys.argv), indent=2, allow_nan=False)
    )
