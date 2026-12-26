"""Frozen, paired test of render-level cancellation *and* gain on new signals.

Primary statistic is median per-case worst absolute dB departure in a 12 ms
window. Also report the two signs independently, tails, integrity and costs.
Use the same file and a different PYTHONPATH to compare whole source trees.
"""

import argparse
import hashlib
import json
import time
from collections import defaultdict
from itertools import product

import numpy as np
from scipy.signal import butter, sosfiltfilt

from adaptive_joins import refine
from group_edits import sections

SPLITS = {
    "dev": (9343, 1),
    "test": (887071, 4),
    "confirm": (338813, 4),
    "reserve": (136501, 4),
}


def schedules(split):
    seed, repeats = SPLITS[split]
    for i, (repeat, inst, channels, rate, direction) in enumerate(
        product(
            range(repeats),
            ("drums", "bass", "guitar"),
            (1, 2, 6),
            (24000, 44100, 48000, 96000),
            (-1, 1),
        )
    ):
        rng = np.random.default_rng(seed + i)
        delay = int(rng.integers(5, 23)) * direction
        at = rate // 2
        hits = np.array(
            [
                at - round(rate * rng.uniform(0.083, 0.143)),
                at,
                at + round(rate * rng.uniform(0.083, 0.143)),
            ]
        )
        base = rng.uniform(
            *{"drums": (85, 230), "bass": (39, 122), "guitar": (96, 410)}[inst]
        )
        raw = np.zeros(rate)
        t = np.arange(rate) / rate
        for h in hits:
            u = t[: len(t) - h]
            f = base * rng.uniform(0.96, 1.04)
            theta = 2 * np.pi * f * (u + rng.uniform(-0.11, 0.22) * u**2)
            y = sum(
                rng.uniform(0.5, 1) * np.sin(theta * j + rng.normal(0, 0.35)) / j
                for j in range(1, 8)
            )
            if inst == "guitar":
                y += 0.4 * np.sin(theta * 1.5) * np.clip(100 * u - 1, 0, 1)
            noise = rng.normal(size=len(u))
            strength = 0.85 if inst == "drums" else 0.16
            raw[h:] += rng.uniform(0.6, 1) * (
                y * np.exp(-u * rng.uniform(4, 16))
                + strength * noise * np.exp(-u * rng.uniform(12, 56))
            )
        audio = []
        for ch in range(channels):
            # Direct signal and a reflected copy per microphone, occasionally
            # inverted. Every channel uses the same movement map.
            lag = round(rate * rng.uniform(0, 0.001))
            echo = round(rate * rng.uniform(0.002, 0.012))
            y = np.roll(raw, lag) + rng.uniform(-0.45, 0.45) * np.roll(raw, echo)
            y += rng.normal(0, rng.uniform(0.0007, 0.025), len(y))
            polarity = -1 if ch % 3 == 1 else 1
            audio.append(polarity * rng.uniform(0.45, 1) * y)
        x = np.stack(audio, axis=1)
        x *= (0.995 if (i + repeat) % 4 == 0 else 0.55) / np.max(abs(x))
        request = {"first": 1, "last": 1, "beat": 3, "sample": at, "ms": delay}
        edits = sections([request], 240, rate, len(x), "en")["1"]["versions"]["B"]
        yield inst, rate, hits, x.astype("f"), edits


def deviations(x, y, edits, rate):
    half = round(rate * 0.006)
    values = []
    if x.shape[1] > 1:
        x = np.column_stack((x, x.mean(axis=1)))
        y = np.column_stack((y, y.mean(axis=1)))
    for lo, hi in ((38, 215), (290, 3300), (4200, 15500)):
        filt = butter(
            3, (lo, min(hi, 0.46 * rate)), fs=rate, btype="bandpass", output="sos"
        )
        dry, out = np.split(
            sosfiltfilt(filt, np.column_stack((x, y)), axis=0), 2, axis=1
        )
        prev = 0
        for p, delay, size, _ in edits:
            idx = p + size // 2 + np.arange(-half, half)
            w = np.sin(np.pi / 2 * np.clip((idx - p) / (size - 1), 0, 1))[:, None] ** 2
            expected = (
                (1 - w) * dry[idx - prev] ** 2 + w * dry[idx - delay] ** 2
            ).mean(0)
            actual = (out[idx] ** 2).mean(0)
            values.extend(10 * np.log10((actual + 1e-8) / (expected + 1e-8)))
            prev = delay
    return max(0, -min(values)), max(0, *values)


def report(rows):
    loss, boost, review, cost = np.array(rows).T
    peak = np.maximum(loss, boost)
    return {
        "cases": len(loss),
        "median_db": np.median(peak),
        "p90_db": np.quantile(peak, 0.90),
        "worst_db": peak.max(),
        "median_loss_db": np.median(loss),
        "median_gain_db": np.median(boost),
        "worst_loss_db": loss.max(),
        "worst_gain_db": boost.max(),
        "non_pass": int(sum(review)),
        "above_3db": int(sum(peak > 3)),
        "median_ms": np.median(cost),
    }


def run(split, cases):
    groups = defaultdict(list)
    digest = hashlib.sha256()
    for inst, rate, hits, x, edits in cases:
        digest.update(x.tobytes())
        digest.update(json.dumps([inst, rate, hits.tolist(), edits]).encode())
        x.flags.writeable = False
        start = time.perf_counter()
        chosen, y, review = refine(
            x, edits, rate, hits, inst, rate // 2, tempo=240, with_audio=True
        )
        elapsed = (time.perf_counter() - start) * 1000
        if (
            review["integrity"] != "PASS"
            or [e[1] for e in edits] != [e[1] for e in chosen]
            or y.min() < -1
            or y.max() >= 1
            or not np.isfinite(y).all()
        ):
            raise AssertionError("Invalid linked render")
        row = (*deviations(x, y, chosen, rate), review["status"] != "PASS", elapsed)
        for key in ("all", inst, str(rate), f"{x.shape[1]}ch"):
            groups[key].append(row)
    return {
        "split": split,
        "sha256": digest.hexdigest(),
        "scores": {k: report(g) for k, g in groups.items()},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=SPLITS, default="dev")
    split = parser.parse_args().split
    print(json.dumps(run(split, schedules(split)), indent=2))
