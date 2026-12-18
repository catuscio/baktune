"""Synthetic-only bass ablation. Use dev before a single held-out test run."""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import lfilter
from string_candidates import refine_bass
from survey_comparison import bass

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from core import events
from evaluate_onsets import metrics


def accepted(x, rate):
    """Capture accepted spectral and waveform clocks before optional refinement."""
    return events.attack_candidates(x[:, None], rate, 0.15, "finger")


def prediction(x, rate, point, gate=True):
    """Forecast an ongoing tail using only history preceding the marker."""
    step = round(rate / 3000)
    if point < 180 * step or point + 72 * step > len(x):
        return point
    y = x[point - 180 * step : point + 72 * step].reshape(-1, step).mean(axis=1)
    head = np.std(y[:90])
    body = np.std(y[180:])
    if body < 1e-6 or (gate and body < 1.8 * head):
        return point
    # 6ms history predicts two ms ahead. Avoid adapting to a new attack.
    frames = np.lib.stride_tricks.sliding_window_view(y, 24)
    predictors = frames[:, :18]
    target = frames[:, -1]
    prior = predictors[:65]
    beta = np.linalg.solve(
        prior.T @ prior + np.eye(18) * max(head**2 * 0.005, 1e-14),
        prior.T @ target[:65],
    )
    residual = abs(target - predictors @ beta)
    threshold = max(5 * np.std(residual[:70]), body * 0.012, 2 * residual[:70].max())
    active = (
        np.convolve((residual > threshold).astype(int), np.ones(4), mode="valid") >= 3
    )
    indices = np.flatnonzero(active)
    if not len(indices):
        return point
    frame = indices[0] + 23
    if frame < 106 or frame >= 180:
        return point
    if gate:
        # Reject an isolated waveform discontinuity or release.
        if active[indices[0] : indices[0] + 35].sum() < 6:
            return point
        floor = np.std(y[frame - 30 : frame])
        if np.std(y[frame : frame + 30]) < 0.65 * floor:
            return point
    return int(point + (frame - 180) * step)


def synth(seed, rate, group):
    rng = np.random.default_rng(seed)
    x = np.zeros(3 * rate)
    starts = np.rint(
        (np.arange(9) * 0.25 + 0.3 + rng.uniform(-0.02, 0.02, 9)) * rate
    ).astype(int)
    for s in starts:
        length = {"isolated": (0.14, 0.19), "release": (0.22, 0.28)}.get(
            group, (0.31, 0.46)
        )
        t = np.arange(round(rate * rng.uniform(*length))) / rate
        phase = (
            2 * np.pi * rng.uniform(40, 130) * t
            + rng.uniform(-3, 3)
            + 0.08 * np.sin(2 * np.pi * 6 * t)
        )
        env = np.minimum(t / rng.uniform(0.001, 0.050), 1) * np.exp(
            -rng.uniform(6, 12) * t
        )
        if group != "release":
            env *= np.minimum((t[-1] - t) / 0.012, 1)
        wave = sum(np.sin(h * phase) / h**1.6 for h in range(1, rng.integers(3, 8)))
        x[s : s + len(t)] += rng.uniform(0.2, 0.5) * wave * env
    if group in {"effects", "noise-effects"}:
        x = lfilter([0.3], [1, -0.7], np.tanh(4 * x))
        d = round(0.057 * rate)
        x[d:] += 0.15 * x[:-d]
    if "noise" in group:
        x += rng.normal(0, np.std(x) * 10 ** (-rng.uniform(25, 44) / 20), len(x))
    return x, rate, (starts / rate).tolist()


def generate(split):
    if split == "dev":
        x, rate, truth = bass(425, 45)
        yield "425-45", x[:, 0], rate, truth.tolist()
    for group in (
        "isolated",
        "release",
        "overlap",
        "noise",
        "effects",
        "noise-effects",
    ):
        for i in range(9 if split == "dev" else 24):
            seed = (33701 if split == "dev" else 80211) + i
            yield group, *synth(seed, (24000, 44100, 48000)[i % 3], group)


def evaluate(split):
    groups = {}
    for group, x, rate, truth in generate(split):
        _, samples = accepted(x, rate)
        for name, markers in (
            ("dsp", samples),
            ("derivative", refine_bass(x, rate, samples)),
            ("predict", [prediction(x, rate, p, False) for p in samples]),
            ("gated", [prediction(x, rate, p) for p in samples]),
        ):
            groups.setdefault(group + "/" + name, []).append(
                (truth, [t / rate for t in markers])
            )
    report = {
        key: {str(t): metrics(rows, t) for t in (2, 5, 10)}
        for key, rows in groups.items()
    }
    for key, rows in groups.items():
        baseline = groups[key.split("/")[0] + "/dsp"]
        for t in (2, 5, 10):
            lost = sum(
                metrics([a], t)["f1"] > metrics([b], t)["f1"]
                for a, b in zip(baseline, rows, strict=True)
            )
            report[key][str(t)]["worse_takes"] = lost
    return report


if __name__ == "__main__":
    split = sys.argv[1]
    if split not in {"dev", "test"}:
        raise ValueError("Use dev or test")
    report = evaluate(split)
    Path(sys.argv[2]).write_text(json.dumps(report, indent=2, allow_nan=False))
    for k, r in report.items():
        print(
            k,
            *[round(m["f1"], 3) for m in r.values()],
            r["5"]["misses"],
            r["5"]["worse_takes"],
        )
