"""Compare two local join implementations under identical independent checks.

From the repository root (only load trusted Python):
  git show 2aedac1:scripts/adaptive_joins.py > /tmp/baseline_joins.py
  PYTHONPATH=scripts python research/joins_benchmark.py /tmp/baseline_joins.py

Primary metric: median across examples of worst 12 ms power loss in dB.
Filter the rendered waveform, including fade modulation, before comparing
to the interpolated powers of both filtered dry handles. Also report excess
power, review counts, and wall time including independent verification.
These isolated DSP fixtures do not evaluate agent behavior or musical feel.
"""

import argparse
import importlib.util
import statistics
import time

import numpy as np
from scipy.signal import butter, sosfiltfilt

import adaptive_joins
from group_edits import sections

RATE = 48000
TARGET = RATE // 2


def fixture(seed, instrument, channels):
    rng = np.random.default_rng(seed)
    t = np.arange(RATE) / RATE
    hits = np.rint(RATE * np.array([0.413, 0.5, 0.586])).astype(int)
    base = {"bass": 64, "guitar": 233, "drums": 128}[instrument]
    audio = []
    for ch in range(channels):
        f = base + rng.uniform(-2, 2)
        y = rng.normal(0, 0.003, RATE)
        for hit in hits:
            start = hit + 6 * ch
            age = t[: RATE - start]
            carrier = sum(np.sin(2 * np.pi * f * k * age) / k for k in range(1, 7))
            noise = rng.normal(size=len(age))
            y[start:] += 0.12 * (
                carrier * np.exp(-age * 9)
                + noise * np.exp(-age * (24 if instrument == "drums" else 95))
            )
        audio.append(y)
    return np.column_stack(audio), hits


def deviations(x, y, edits):
    # Independent filters and full-rate samples, including the dry shoulders
    # when the selected blend is shorter than 12 ms.
    half = round(0.006 * RATE)
    changes = []
    for band in ((35, 210), (310, 3100), (4500, 16000)):
        sos = butter(3, band, fs=RATE, btype="bandpass", output="sos")
        raw = sosfiltfilt(sos, x, axis=0)
        out = sosfiltfilt(sos, y, axis=0)
        previous = 0
        for start, delay, size, _curve in edits:
            idx = start + size // 2 + np.arange(-half, half)
            w = (
                np.sin(np.pi / 2 * np.clip((idx - start) / (size - 1), 0, 1))[:, None]
                ** 2
            )
            expected = (
                (1 - w) * raw[idx - previous] ** 2 + w * raw[idx - delay] ** 2
            ).mean(axis=0)
            actual = (out[idx] ** 2).mean(axis=0)
            changes.extend(10 * np.log10((actual + 1e-8) / (expected + 1e-8)))
            previous = delay
    return max(0, -min(changes)), max(0, *changes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", help="Trusted local Python module")
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("baseline", args.baseline)
    if spec is None or spec.loader is None:
        raise ValueError("Missing Python module")
    baseline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(baseline)
    modules = [baseline, adaptive_joins]
    records = {m: [] for m in modules}
    for i in range(24):
        instrument = ("drums", "guitar", "bass")[i % 3]
        x, hits = fixture(317 + i, instrument, (1, 8)[(i // 3) % 2])
        request = {
            "first": 1,
            "last": 1,
            "beat": 3,
            "sample": TARGET,
            "ms": (-13, -6, 9, 17)[i // 6],
        }
        edits = sections([request], 240, RATE, RATE, "en")["1"]["versions"]["B"]
        for module in modules[:: (-1) ** i]:
            start = time.perf_counter()
            chosen, rendered, report = module.refine(
                x, edits, RATE, hits, instrument, TARGET, tempo=240, with_audio=True
            )
            ms = 1000 * (time.perf_counter() - start)
            assert report["integrity"] == "PASS"
            loss, boost = deviations(x, rendered, chosen)
            records[module].append((loss, boost, report["status"] != "PASS", ms))
    for m, rows in records.items():
        loss, boost, review, ms = zip(*rows, strict=True)
        print(
            f"{m.__name__} n={len(rows)} loss_dB={statistics.median(loss):.3f} "
            f"worst_loss_dB={max(loss):.3f} boost_dB={statistics.median(boost):.3f} "
            f"non_pass={sum(review)} median_ms={statistics.median(ms):.2f} "
            f"mono_ms={statistics.median([v for i, v in enumerate(ms) if (i // 3) % 2 == 0]):.2f} "
            f"eight_ms={statistics.median([v for i, v in enumerate(ms) if (i // 3) % 2]):.2f}"
        )


if __name__ == "__main__":
    main()
