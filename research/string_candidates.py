"""Supplemental string probes. Synthetic inputs and hash-checked model only."""

import json
import sys
from importlib import import_module
from pathlib import Path

import numpy as np
from basic_pitch_pack import verify
from onset_holdout import signal
from scipy.signal import lfilter
from survey_comparison import bass

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from core.events import detect
from evaluate_onsets import metrics
from models.basic_pitch import analyze


def corroborate(dsp, model, rate):
    # Single-use, unambiguous corroboration without moving attack anchors.
    result = []
    for point in dsp:
        support = [p for p in model if abs(p - point) <= rate * 0.025]
        if (
            len(support) == 1
            and sum(abs(p - support[0]) <= rate * 0.025 for p in dsp) == 1
        ):
            result.append(point)
    return result


def refine_bass(x, rate, points):
    """Research-only backtracking to a break in local waveform slope."""
    adjusted = []
    for p in points:
        left = max(0, p - round(rate * 0.035))
        diff = np.abs(np.diff(x[left : p + 1], n=3))
        if len(diff) < rate * 0.02:
            adjusted.append(p)
            continue
        prior = diff[: round(rate * 0.010)]
        center = np.median(prior)
        floor = max(1e-9, center + 10 * np.median(abs(prior - center)))
        hits = np.flatnonzero(diff > floor)
        # Earlier derivative spikes may be release boundaries.
        candidate = left + int(hits[-1]) + 2 if len(hits) else p
        adjusted.append(candidate if not adjusted or adjusted[-1] < candidate else p)
    return adjusted


def evaluate_bass():
    for length in (175, 250, 325, 375, 425):
        for attack in (2, 25, 45):
            y, rate, truth = bass(length, attack)
            yield f"sweep-{length}-{attack}", y[:, 0], rate, truth.tolist()
    for rate in (24000, 44100, 48000):
        for seed in range(11000, 11004):
            y, times = signal("bass", "slow", rate, seed)
            yield "unseen-slow", y, rate, times
            rng = np.random.default_rng(seed + 300)
            # Independent overlapping harmonic notes with random phase and gain.
            x = np.zeros(3 * rate)
            starts = np.rint(
                (np.arange(9) * 0.25 + 0.3 + rng.uniform(-0.02, 0.02, 9)) * rate
            ).astype(int)
            for s in starts:
                t = np.arange(round(rate * rng.uniform(0.31, 0.48))) / rate
                phase = 2 * np.pi * rng.uniform(45, 130) * t + rng.uniform(-3, 3)
                env = (
                    np.minimum(t / rng.uniform(0.025, 0.05), 1)
                    * np.exp(-8 * t)
                    * np.minimum((t[-1] - t) / 0.02, 1)
                )
                x[s : s + len(t)] += (
                    rng.uniform(0.25, 0.5)
                    * (np.sin(phase) + 0.33 * np.sin(phase * 2))
                    * env
                )
            yield "unseen-overlap", x, rate, (starts / rate).tolist()
            yield (
                "unseen-noisy-overlap",
                x + rng.normal(0, 0.00025, len(x)),
                rate,
                (starts / rate).tolist(),
            )


def evaluate_guitar():
    for rate in (24000, 44100, 48000):
        for seed in range(12600, 12602):
            x, truth = signal("guitar", "pick", rate, seed)
            noise = np.random.default_rng(seed + 100).normal(size=len(x))
            noise *= np.std(x) * 10 ** (-12 / 20)
            # Drive, treble roll-off, two short reflections. No lookahead.
            y = lfilter([0.35], [1, -0.65], np.tanh(6 * x))
            for delay, gain in ((0.038, 0.28), (0.091, 0.16)):
                offset = round(rate * delay)
                y[offset:] += gain * y[:-offset]
            yield "clean", x, rate, truth
            yield "noise", x + noise, rate, truth
            yield "fx", y, rate, truth
            yield "fx-noise", y + noise * (np.std(y) / np.std(x)), rate, truth


def main():
    ort = import_module("onnxruntime")
    ort.disable_telemetry_events()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    session = ort.InferenceSession(verify(), opts, providers=["CPUExecutionProvider"])
    rows = {}
    for name, x, rate, truth in evaluate_bass():
        dsp = detect(x[:, None], rate, 100, 16, "finger")
        for label, points in (("dsp", dsp), ("refined", refine_bass(x, rate, dsp))):
            rows.setdefault(name + "/" + label, []).append(
                (truth, [p / rate for p in points])
            )
    for name, x, rate, truth in evaluate_guitar():
        model = analyze(session, x, rate)
        dsp = detect(x[:, None], rate, 100, 16, "strum")
        for label, points in (
            ("dsp", dsp),
            ("model", model),
            ("supported", corroborate(dsp, model, rate)),
        ):
            rows.setdefault(name + "/" + label, []).append(
                (truth, [p / rate for p in points])
            )
    print(
        json.dumps(
            {k: metrics(v, 5) for k, v in rows.items()}, allow_nan=False, indent=2
        )
    )


if __name__ == "__main__":
    main()
