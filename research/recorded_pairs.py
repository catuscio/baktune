"""Private, semisynthetic close-mic probe. No model labels or audio saved.

Run with PYTHONPATH set to one frozen scripts directory, passing two aligned
mono snare WAVs, top first. Use --split test only after freezing all builds.
Metrics refer to mixed-in clip origins, never the original performance.
"""

import argparse
import hashlib
import inspect
import json
import tempfile
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile


def pool(top, bottom, split):
    """Keep independent per-half thresholds and disjoint recorded strokes."""
    rate, a = wavfile.read(top)
    sr, b = wavfile.read(bottom)
    if a.shape != b.shape or a.ndim != 1 or rate != sr or rate < 16000:
        raise ValueError("Use aligned equal-length mono WAVs at >=16 kHz")
    limit = len(a) // 2
    part = slice(0, limit) if split == "dev" else slice(limit, None)
    hop = round(rate * 0.001)

    def rms(samples):
        x = samples[part].astype("f")
        power = np.mean(np.square(x[: len(x) // hop * hop].reshape(-1, hop)), axis=1)
        levels = np.sqrt(power.astype(float))
        return levels / max(float(np.quantile(levels, 0.995)), 1e-10)

    primary, opposite = rms(a), rms(b)

    def isolated(level):
        peaks = signal.find_peaks(level, height=0.45, distance=20)[0]
        valid = []
        for p in peaks:
            if p < 160 or p + 160 >= len(level):
                continue
            if max(level[p - 24 : p - 6]) > level[p] * 0.30:
                continue
            if max(level[p + 30 : p + 150]) > level[p] * 0.55:
                continue
            valid.append(p)
        return np.array(valid)

    other = isolated(opposite)
    atoms = []
    last = -200
    for p in isolated(primary):
        if p - last < 180 or not np.any(abs(other - p) <= 6):
            continue
        # Label the independently measured first rise, retain 2 ms of pre-roll.
        before = primary[p - 6 : p + 1]
        edge = (p - 6 + int(np.argmax(before > 0.12 * primary[p]))) * hop
        pre = round(0.002 * rate)
        x = a[part][edge - pre : edge + round(0.14 * rate)].astype(float)
        x /= max(abs(x))
        x[:pre] *= np.linspace(0, 1, pre)
        n = round(0.024 * rate)
        x[-n:] *= np.linspace(1, 0, n)
        atoms.append(x)
        last = p
    if len(atoms) < 8:
        raise ValueError(f"Too few isolated strokes ({len(atoms)})")
    return rate, atoms


def mix(rate, atoms, rng, level):
    """Randomize order and gains within takes with matched negative controls."""
    groups = ["single", "flam", "roll", "ghost", "bed"] * 8
    rng.shuffle(groups)
    x = np.zeros(len(groups) * rate // 2)
    truth = []
    for i, group in enumerate(groups):
        offset = i * rate // 2
        section = x[offset : (i + 1) * rate // 2]
        # Randomize phases of late recorded ring. The broad taper avoids
        # discontinuities and the bed-only slots have no injected attacks.
        tail = atoms[rng.integers(len(atoms))][
            round(0.035 * rate) : round(0.115 * rate)
        ]
        mag = np.abs(np.fft.rfft(tail, n=len(section)))
        bed = np.fft.irfft(
            mag * np.exp(2j * np.pi * rng.random(len(mag))), n=len(section)
        )
        section += bed / bed.std() * level * np.hanning(len(section)) ** 0.5
        t = round(rng.uniform(0.070, 0.100) * rate)
        gain = rng.uniform(0.55, 1)
        match group:
            case "bed":
                gains = []
            case "single":
                gains = [gain]
            case "flam":
                gains = [gain * rng.uniform(0.35, 0.80), gain]
            case "roll":
                gains = gain * rng.uniform(0.50, 1, 4)
            case "ghost":
                gains = [gain, gain * rng.uniform(0.12, 0.35)]
            case _:
                raise ValueError(f"Unexpected pattern {group}")
        for j, g in enumerate(gains):
            if j:
                lo, hi = {"flam": (18, 47), "roll": (32, 67), "ghost": (130, 200)}[
                    group
                ]
                t += round(rng.uniform(lo, hi) * 0.001 * rate)
            start = t - round(0.002 * rate)
            atom = atoms[rng.integers(len(atoms))]
            section[start : start + len(atom)] += atom * g
            truth.append((offset + t, group == "ghost" and j == 1))
    y = np.rint(x * (30000 / max(abs(x)))).astype("<i2")
    return y, groups, truth


def score(rate, found, groups, truth, ms):
    stats = {g: np.zeros(4, dtype=int) for g in ["all", *groups]}
    radius = round(rate * ms / 1000)

    def count(pos, col):
        stats[groups[min(pos * 2 // rate, len(groups) - 1)]][col] += 1
        stats["all"][col] += 1

    # Sorted 1:1 earliest feasible match maximizes cardinality.
    i = 0
    for pos, quiet in truth:
        while i < len(found) and found[i] < pos - radius:
            count(found[i], 1)
            i += 1
        if i < len(found) and found[i] <= pos + radius:
            count(pos, 0)
            if quiet:
                count(pos, 3)
            i += 1
        else:
            count(pos, 2)
    for pos in found[i:]:
        count(pos, 1)
    return stats


def summary(values):
    tp, fp, fn, quiet = map(int, values)
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": tp / max(1, tp + fp),
        "recall": tp / max(1, tp + fn),
        "f1": 2 * tp / max(1, 2 * tp + fp + fn),
        "weak_hits": quiet,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("top", type=Path)
    parser.add_argument("bottom", type=Path)
    parser.add_argument("--split", choices=["dev", "test"], required=True)
    args = parser.parse_args()
    rate, atoms = pool(args.top, args.bottom, args.split)
    # Build every mix before loading the detector.
    seed = 24671 if args.split == "dev" else 91837
    mixes = [
        mix(rate, atoms, np.random.default_rng(seed + j), level)
        for level in (0.003, 0.020)
        for j in range(8)
    ]
    digest = hashlib.sha256()
    for y, groups, truth in mixes:
        digest.update(y.tobytes())
        digest.update(json.dumps([groups, truth]).encode())

    import analyze

    policies = (
        ["detail", "normal"]
        if "purpose" in inspect.signature(analyze.events).parameters
        else ["legacy"]
    )
    results = {}
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "take.wav"
        for j, (y, groups, truth) in enumerate(mixes):
            wavfile.write(path, rate, y)
            for policy in policies:
                options = {} if policy == "legacy" else {"purpose": policy}
                found = sorted(
                    round(t * rate) for t, _ in analyze.events(path, "snare", **options)
                )
                for ms in (5, 10):
                    stats = score(rate, found, groups, truth, ms)
                    for name in ["pooled", "soft" if j < 8 else "loud"]:
                        key = f"{policy}-{name}-{ms}"
                        total = results.setdefault(
                            key, {g: np.zeros(4, dtype=int) for g in stats}
                        )
                        for g, value in stats.items():
                            total[g] += value
    print(
        json.dumps(
            {
                "split": args.split,
                "atoms": len(atoms),
                "sha256": digest.hexdigest(),
                "takes": len(mixes),
                "results": {
                    k: {g: summary(v) for g, v in stats.items()}
                    for k, stats in results.items()
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
