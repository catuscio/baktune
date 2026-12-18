"""Low-drum tests with known start times, isolated ringing and independent doubles.

Use PYTHONPATH from the build under test. Separate development and test seeds.
The sampled cases deliberately reuse one waveform. A quiet retrigger and
an identical echo are not distinguishable in one microphone.
"""

import argparse
import json
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import signal

import analyze
from evaluate_onsets import metrics
from studio import audio_io


def strike(rate, role, kind, rng):
    t = np.arange(round(0.32 * rate)) / rate
    hz = rng.uniform(45, 85) if role == "kick" else rng.uniform(100, 235)
    phase = hz * (t + rng.uniform(0.005, 0.026) * (1 - np.exp(-t / 0.012)))
    envelope = np.exp(-t * rng.uniform(6, 20)) * (-np.expm1(-t / 0.0009))
    fundamental = np.sin(2 * np.pi * phase)
    partial = np.sin(2 * np.pi * phase * rng.uniform(1.2, 2.2))
    click = rng.normal(0, 0.28, len(t)) * np.exp(-t / rng.uniform(0.001, 0.007))
    x = envelope * (fundamental + 0.32 * partial) + click
    if kind == "soft":
        x = signal.sosfilt(signal.butter(2, 325, fs=rate, output="sos"), x)
    end = round(0.03 * rate)
    x[-end:] *= np.linspace(1, 0, end)
    return x / np.max(abs(x))


def track(rate, role, kind, rng):
    conditions = ["single", "echo", "strong", "quiet", "soft_double", "repeated"] * 5
    rng.shuffle(conditions)
    block = round(0.65 * rate)
    audio = rng.normal(0, 0.0003, len(conditions) * block)
    labels = []
    for i, case in enumerate(conditions):
        p = i * block + int(rng.uniform(0.03, 0.09) * rate)
        first = strike(rate, role, kind, rng)
        audio[p : p + len(first)] += first
        truth = [p]
        if case != "single":
            delay = (
                rng.uniform(0.008, 0.047)
                if case == "echo"
                else rng.uniform(0.035, 0.112)
            )
            q = p + round(rate * delay)
            second = (
                first if case in {"echo", "repeated"} else strike(rate, role, kind, rng)
            )
            gain = {
                "strong": 1.0,
                "quiet": 0.55,
                "soft_double": 0.27,
                "echo": 0.32,
                "repeated": 0.55,
            }[case]
            audio[q : q + len(second)] += gain * second
            if case != "echo":
                truth.append(q)
        labels.append((case, truth))
    return audio * (0.82 / max(abs(audio))), labels, block


def measure(split):
    first = 4221 if split == "dev" else 95731
    groups = defaultdict(list)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "low.wav"
        for role in ("kick", "tom"):
            for rate in (24000, 44100, 48000):
                for kind in ("bright", "soft"):
                    for seed in range(first, first + 4):
                        x, labels, block = track(
                            rate, role, kind, np.random.default_rng(seed)
                        )
                        audio_io.write(path, x, rate, subtype="PCM_24")
                        if hasattr(analyze, "onset_events"):
                            from core.onsets import select

                            hits = analyze.onset_events(path, role)
                            observations = {
                                k: [e.sample for e in select(hits, k)]
                                for k in ("normal", "protect")
                            }
                        else:
                            observations = {
                                "normal": [
                                    round(t * rate)
                                    for t, _ in analyze.events(path, role)
                                ]
                            }
                        for purpose, obs in observations.items():
                            for i, (case, truth) in enumerate(labels):
                                row = (
                                    [t / rate for t in truth],
                                    [t / rate for t in obs if t // block == i],
                                )
                                for label in (case, kind, "all"):
                                    groups[(role, purpose, label)].append(row)
    return {
        "/".join(key): {str(m): metrics(rows, m) for m in (2, 5, 10)}
        for key, rows in groups.items()
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    print(json.dumps(measure(parser.parse_args().split), indent=2, allow_nan=False))
