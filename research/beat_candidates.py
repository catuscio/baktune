"""Offline synthetic pulse ambiguity, return from silence and downbeat probes.

PYTHONPATH=scripts python research/beat_candidates.py /path/to/small0.onnx
Run separately for each verified export to isolate resident memory.
"""

import argparse
import json
import resource
import sys
import time
from importlib import import_module
from pathlib import Path

import numpy as np

from models.beat_this import RATE, analyze


def synth(bpm):
    """Fixed 4/4 accents with one missing bar and quiet eighth notes."""
    rng = np.random.default_rng(128)
    times = 0.48 + np.arange(32) * 60 / bpm
    x = np.zeros(round(RATE * (times[-1] + 0.48)))
    t = np.arange(round(0.17 * RATE)) / RATE
    for i, start in enumerate(times):
        if 12 <= i < 16:
            continue
        kick = np.sin(2 * np.pi * (100 * t - 140 * t**2)) * np.exp(-23 * t)
        snare = rng.normal(0, 0.4, len(t)) * np.exp(-34 * t)
        attack = (0.85 if i % 4 == 0 else 0.57) * kick if i % 2 == 0 else 0.55 * snare
        for offset, a in [
            (0, attack),
            (30 / bpm, 0.08 * rng.normal(size=len(t)) * np.exp(-80 * t)),
        ]:
            pos = round((start + offset) * RATE)
            end = min(pos + len(t), len(x))
            if end > pos:
                x[pos:end] += a[: end - pos]
    return x.astype("f"), times


def f1(expected, observed):
    left = list(observed)
    count = 0
    for t in expected:
        if left:
            match = min(left, key=lambda p: abs(p - t))
            if abs(match - t) <= 0.07:
                count += 1
                left.remove(match)
    return round(2 * count / (len(expected) + len(observed)), 3)


def run(path):
    ort = import_module("onnxruntime")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    start = time.perf_counter()
    session = ort.InferenceSession(str(path), opts, providers=["CPUExecutionProvider"])
    print(
        json.dumps(
            {
                "model": path.name,
                "ort": ort.__version__,
                "load_s": time.perf_counter() - start,
            }
        )
    )
    for bpm in (72, 120, 144):
        x, beats = synth(bpm)
        start = time.perf_counter()
        result = analyze(session, x, RATE)
        elapsed = time.perf_counter() - start
        predicted = result["beats"]
        recovery = next(
            (
                i
                for i, t in enumerate(beats[16:])
                if any(abs(t - p) <= 0.07 for p in predicted)
            ),
            None,
        )
        print(
            json.dumps(
                {
                    "target": bpm,
                    "prediction": result["bpm"],
                    "beat_f1": f1(beats, predicted),
                    "downbeat_f1": f1(beats[::4], result["downbeats"]),
                    "return_beats_missed": recovery,
                    "seconds": elapsed,
                }
            )
        )
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps({"rss_bytes": peak if sys.platform == "darwin" else peak * 1024}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    run(parser.parse_args().path)
