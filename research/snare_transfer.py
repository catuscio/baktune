"""Synthetic long-tail transfer across detection and editing policies.

Run with PYTHONPATH=scripts python research/snare_transfer.py --split test.
Pass --baseline <trusted-scripts-directory> to compare another source snapshot.
Each variant runs in a separate child. No recordings or model packs are used.
"""

import argparse
import io
import json
import os
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import signal

RATES = (24000, 44100, 48000)
KINDS = (
    "noise",
    "mod",
    "decay",
    "ring",
    "pair",
    "colored",
    "acoustic",
    "mixed",
    "roll",
)
SPLITS = {"dev": range(700, 712), "test": range(58001, 58037)}
POLICIES = ("peaks", "protect", "normal", "edit")


def create(rate, seed, kind):
    rng = np.random.default_rng(seed)
    t = np.arange(round(0.50 * rate)) / rate
    x = rng.normal(0, 0.002, rate * 4)
    ts = []
    if kind in ["noise", "mod", "decay", "ring"]:
        if kind == "noise":
            return x, []
        if kind == "mod":
            xt = np.arange(len(x)) / rate
            return x * (0.75 + 0.25 * np.sin(xt * 2 * np.pi * 27)), []
        times = np.arange(0.1, 3.55, 0.42)
    elif kind in ["pair", "acoustic", "roll", "colored", "mixed"]:
        times = np.arange(0.12, 3.48, 0.39)
        steps = rng.uniform(0.015, 0.045, len(times))
        if kind == "roll":
            steps = rng.uniform(0.045, 0.077, len(times))
            times = np.sort(np.concatenate([times + i * steps for i in range(4)]))
        else:
            times = np.sort(np.r_[times, times + steps])
    else:
        raise ValueError("Unknown synthetic case")
    for j, time in enumerate(times):
        start = round(time * rate)
        if start + len(t) > len(x):
            break
        alpha = rng.uniform(8, 35)
        body = rng.uniform(120, 220)
        noise = rng.normal(size=len(t))
        y = noise
        if kind in ["ring", "acoustic", "mixed"]:
            y = (
                noise * 0.45
                + np.sin(2 * np.pi * body * t)
                + 0.28 * np.sin(2 * np.pi * body * 1.47 * t + 0.5)
            )
        if kind == "colored":
            y = signal.lfilter([0.15], [1, -0.85], noise)
        if kind == "ring":
            y *= 1 + 0.2 * np.cos(2 * np.pi * 41 * t)
        amp = rng.uniform(0.3, 1.0) if kind not in ["pair", "decay"] else 1.0
        if kind == "mixed" and j % 2:
            amp *= 0.42
        x[start : start + len(t)] += amp * y * np.exp(-alpha * t)
        ts.append(start / rate)
    return x, ts


def observations(split):
    from core import flux, onsets
    from studio import audio_io

    for kind in KINDS:
        for seed in SPLITS[split]:
            for rate in RATES:
                x, truth = create(rate, seed, kind)
                wav = io.BytesIO()
                audio_io.write(wav, x / (2 * abs(x).max()), rate, subtype="PCM_24")
                wav.seek(0)
                with audio_io.reader(wav) as stream:
                    samples = stream.read(len(stream), dtype="float32", always_2d=True)
                peaks = list(flux.detect(samples, rate, "snare"))
                events = flux.candidates(peaks, rate, "snare", "snare")
                result = {
                    p: [e.sample for e in onsets.select(events, p)]
                    for p in POLICIES[1:]
                }
                result["peaks"] = [int(p[0]) for p in peaks]
                result["strong"] = [int(p[0]) for p in peaks if p[2] >= 0.80]
                yield [kind, seed, rate, truth, result]


def run_child(root, split, ablate):
    env = {**os.environ, "PYTHONPATH": str(root.resolve())}
    code = "off" if ablate else "on"
    return json.loads(
        subprocess.check_output(
            [sys.executable, "-B", __file__, "--split", split, "--worker", code],
            env=env,
        )
    )


def summarize(rows, control):
    from evaluate_onsets import metrics

    groups = defaultdict(list)
    counts = defaultdict(int)
    for (kind, seed, rate, truth, hits), base in zip(rows, control, strict=True):
        if [kind, seed, rate, truth] != base[:4]:
            raise ValueError("Mismatched synthetic cases")
        before = base[4]
        for policy in POLICIES:
            frames = hits[policy]
            if frames != sorted(set(frames)):
                raise ValueError("Non-monotone frames")
            for key in ("all", kind):
                groups[key, policy].append((truth, [t / rate for t in frames]))
        counts["previous_strong"] += len(before["strong"])
        counts["strong_missing_from_peaks"] += len(
            set(before["strong"]) - set(hits["peaks"])
        )
        counts["strong_missing_from_normal"] += len(
            (set(before["strong"]) & set(before["normal"])) - set(hits["normal"])
        )
        counts["added_edit"] += len(set(hits["edit"]) - set(before["edit"]))
        counts["removed_edit"] += len(set(before["edit"]) - set(hits["edit"]))
        counts["changed_clips"] += before != hits
        if kind in ("pair", "colored", "acoustic", "mixed", "roll"):
            counts["edit_in_ornament_clips"] += len(hits["edit"])
    result: dict[str, dict] = {"counts": dict(counts)}
    for (kind, p), cases in groups.items():
        result.setdefault(kind, {})[p] = {str(t): metrics(cases, t) for t in (2, 5, 10)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=SPLITS, default="dev")
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--worker", choices=("on", "off"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        from contextlib import nullcontext
        from unittest.mock import patch

        # Disable only secondary confirmation and restore it on worker exit.
        guard = (
            patch("core.envelope.confirms", new=lambda *_: False)
            if args.worker == "off"
            else nullcontext()
        )
        with guard:
            print(json.dumps(list(observations(args.split)), allow_nan=False))
        return
    root = Path(__file__).resolve().parents[1] / "scripts"
    off = run_child(root, args.split, True)
    baseline = (
        off if args.baseline is None else run_child(args.baseline, args.split, False)
    )
    active = run_child(root, args.split, False)
    result = {
        "split": args.split,
        "clips": len(active),
        "off": summarize(off, baseline),
        "current": summarize(active, baseline),
    }
    if args.baseline is not None:
        result["baseline"] = summarize(baseline, baseline)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
