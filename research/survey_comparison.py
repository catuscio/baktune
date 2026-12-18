"""Compare pinned and candidate onset detectors on shared synthetic input only."""

import io
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from onset_holdout import BASE, ROOT, generate
from scipy.optimize import linear_sum_assignment
from scipy.signal import find_peaks


def optimal(truth, found, tolerance):
    """Maximize TP first, then minimize the sum of absolute matched errors."""
    delta = (np.subtract.outer(found, truth)) * 1000
    # One invalid match costs more than all possible valid errors together.
    cost = np.abs(delta)
    valid = cost <= tolerance + 1e-8
    i, j = linear_sum_assignment(
        np.where(valid, cost, (min(delta.shape) + 1) * (tolerance + 1))
    )
    return delta[i, j][valid[i, j]].tolist()


def snare_variants(x, rate, distance=8):
    """Pinned snare math for short single-block holdout takes, distance in hops."""
    from importlib import import_module

    _spectrum = vars(import_module("analyze"))["_spectrum"]

    hop = round(rate * 0.002)
    size = 8 * hop
    band = np.fft.rfftfreq(size, 1 / rate)
    frames = np.lib.stride_tricks.sliding_window_view(x.astype("f"), size, axis=0)[
        ::hop
    ]
    power = _spectrum(
        frames,
        np.hanning(size).astype("f"),
        slice(band.searchsorted(500), band.searchsorted(8500, side="right")),
    )
    flux = np.maximum(power[3:] - power[:-3], 0).sum(axis=1)
    peaks = find_peaks(
        flux, distance=distance, prominence=max(0.00001, 0.03 * flux.max())
    )[0]
    top = np.percentile(flux[peaks], 97)
    return {
        str(limit): [
            float((p + 7) * hop / rate)
            for p in peaks
            if flux[p] >= top * limit / 100 and flux[p] > 1e-5
        ]
        for limit in (25, 48)
    }


def bass(length, attack):
    """Same 48 kHz notes and 250 ms IOI for every condition, abrupt releases."""
    rate = 48000
    x = np.zeros(3 * rate)
    t = np.arange(length * 48) / rate
    starts = np.arange(12000, rate * 2, 12000)
    for i, s in enumerate(starts):
        f = 110 * (1 + (i % 3) * 0.12)
        x[s : s + len(t)] += (
            np.sin(2 * np.pi * f * t + 1.2 * np.sin(2 * np.pi * 6 * t))
            * np.exp(-8 * t)
            * np.minimum(1, t * 1000 / attack)
        )
    return (x / (2 * abs(x).max()))[:, None], rate, starts / rate


def evaluate(root, old):
    from evaluate_onsets import baseline, dataset_rows, max_flux, metrics, pair, refine
    from studio import audio_io

    groups = {}
    for row, path, _ in dataset_rows(root / "test.json", False, root / "dev.json"):
        kind = row["kind"]
        x, rate = audio_io.read(path, always_2d=True)
        dsp = baseline(path, kind, (x, rate))
        methods = {"baseline" if old else "adaptive": dsp}
        if old:
            methods["maxflux-dsp"] = refine(max_flux(x, rate), dsp)
            if kind == "snare":
                for ratio, found in snare_variants(x, rate).items():
                    methods["16ms-" + ratio] = found
        for method, found in methods.items():
            groups.setdefault(kind + "/" + method, []).append((row["onsets"], found))
    report = {}
    for key, pairs in groups.items():
        scores = {}
        for tolerance in (2, 5, 10, 30):
            result = metrics(pairs, tolerance)
            chronological = [e for t, f in pairs for e in pair(t, f, tolerance)]
            result["chronological_mae_ms"] = (
                float(np.mean(np.abs(chronological))) if chronological else None
            )
            errors = [e for t, f in pairs for e in optimal(t, f, tolerance)]
            if len(errors) != result["matches"]:
                raise ValueError("Match counts differ")
            result["minimum_mae_ms"] = (
                float(np.mean(np.abs(errors))) if errors else None
            )
            result["minimum_p95_ms"] = (
                float(np.percentile(np.abs(errors), 95)) if errors else None
            )
            scores[tolerance] = result
        report[key] = scores
    for length in (175, 250, 325, 375, 425):
        for attack in (2, 25, 45):
            x, rate, truth = bass(length, attack)
            found = baseline(None, "bass", (x, rate))
            report[f"length/{length}/{attack}"] = {
                "at_5ms": metrics([(truth.tolist(), found)], 5),
                "nearest_ms": [
                    round((min(found, key=lambda p: abs(p - t)) - t) * 1000, 2)
                    for t in truth
                ]
                if found
                else [],
            }
    return report


def compare(root):
    if (
        not np.allclose(optimal([0.1], [0.091, 0.101], 10), [1])
        or len(optimal([0.1, 0.108], [0.091, 0.101], 10)) != 2
    ):
        raise ValueError("Incorrect secondary matcher")
    generate(root)
    with TemporaryDirectory() as tmp:
        archive = subprocess.check_output(
            ["git", "archive", BASE, "scripts", "assets/player"], cwd=ROOT
        )
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(tmp, filter="data")
        for label, source in (("old", Path(tmp)), ("new", ROOT)):
            raw = subprocess.check_output(
                [sys.executable, __file__, str(root), label],
                env={**os.environ, "PYTHONPATH": str(source / "scripts")},
            )
            (root / (label + ".json")).write_bytes(raw)
            for key, result in json.loads(raw).items():
                if key.startswith("length/"):
                    print(
                        label,
                        key,
                        round(result["at_5ms"]["f1"], 3),
                        result["nearest_ms"],
                    )
                else:
                    v = result["10"]
                    print(
                        key,
                        *[round(result[k]["f1"], 4) for k in ("2", "5", "10")],
                        v["misses"],
                        v["false_positives"],
                        v["p95_abs_ms"],
                        v["minimum_p95_ms"],
                    )


if __name__ == "__main__":
    if len(sys.argv) == 2:
        compare(Path(sys.argv[1]))
    elif len(sys.argv) == 3:
        print(
            json.dumps(
                evaluate(Path(sys.argv[1]), sys.argv[2] == "old"),
                allow_nan=False,
                indent=2,
            )
        )
    else:
        raise SystemExit("Supply a new output folder")
