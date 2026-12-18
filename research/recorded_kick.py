"""Probe paired kick microphones and synthetic tom ringing. Prints JSON only.

Pass aligned mono kick in and out WAVs. Use PYTHONPATH for the frozen
detector. Samples from both mics are cut together, without realignment.
Truth is the injected attack, never a judgment on the source performance.
"""

import argparse
import hashlib
import json
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile


def extract(paths, split):
    """Independent 1 ms RMS rises, mutual corroboration, no product selection."""
    sr = length = 0
    arrays = []
    edges = []
    for path in paths:
        rate, data = wavfile.read(path)
        if data.ndim != 1 or rate < 16000 or data.dtype.kind == "u":
            raise ValueError("Use mono signed or float WAVs at >=16 kHz")
        if arrays and (sr != rate or length != len(data)):
            raise ValueError("Inputs must be aligned")
        sr, length = rate, len(data)
        cut = length // 2
        x = (data[:cut] if split == "dev" else data[cut:]).astype(float)
        arrays.append(x)
        hop = round(0.001 * rate)
        envelope = np.sqrt(
            np.mean(x[: len(x) // hop * hop].reshape(-1, hop) ** 2, axis=1)
        )
        threshold = np.percentile(envelope, 99.5) * 0.65
        starts = []
        for p in signal.find_peaks(envelope, height=threshold, distance=60)[0]:
            if p < 80 or p + 245 >= len(envelope):
                continue
            if max(envelope[p - 49 : p - 15]) > envelope[p] * 0.20:
                continue
            if max(envelope[p + 70 : p + 220]) > envelope[p] * 0.55:
                continue
            edge = (
                p - 15 + int(np.argmax(envelope[p - 15 : p + 1] > 0.12 * envelope[p]))
            )
            starts.append(edge * hop)
        edges.append(np.asarray(starts))
    atoms = []
    last = -sr
    for inside in edges[0]:
        if not len(edges[1]):
            break
        outside = edges[1][np.argmin(abs(edges[1] - inside))]
        start = int(min(inside, outside))
        if abs(inside - outside) > 0.012 * sr or start - last < 0.24 * sr:
            continue
        left = start - round(0.004 * sr)
        x = np.array([a[left : start + round(0.21 * sr)] for a in arrays])
        x /= np.max(abs(x))
        pre = round(0.004 * sr)
        fade = round(0.04 * sr)
        x[:, :pre] *= np.linspace(0, 1, pre)
        x[:, -fade:] *= np.linspace(1, 0, fade)
        atoms.append((x, (int(inside - start), int(outside - start))))
        last = start
    if len(atoms) < 8:
        raise ValueError(f"Only {len(atoms)} paired transients")
    return sr, atoms


def tom(rate, rng):
    """One resonant membrane, two views. Second view is attenuated spill."""
    t = np.arange(round(0.44 * rate)) / rate
    f = rng.uniform(80, 190)
    phase = 2 * np.pi * f * (t + 0.006 * (1 - np.exp(-t / 0.019)))
    head = np.sin(phase) + 0.45 * np.sin(1.64 * phase)
    hit = head * np.exp(-t * rng.uniform(6, 13)) + 0.45 * rng.normal(
        size=len(t)
    ) * np.exp(-t / 0.002)
    hit /= max(abs(hit))
    d = round(rate * rng.uniform(0.001, 0.007))
    pre = round(0.004 * rate)
    x = np.zeros((2, pre + d + len(hit)))
    x[0, pre : pre + len(hit)] = hit
    x[1, pre + d :] = rng.uniform(0.13, 0.32) * signal.lfilter(
        [0.25, 0.50, 0.25], [1], hit
    )
    n = round(0.045 * rate)
    x[:, -n:] *= np.linspace(1, 0, n)
    return x, (0, d)


def mix(rate, atoms, rng):
    # Four balanced conditions. Keep both slices and their gain ratio intact.
    cases = ["native", "one_echo", "both_echo", "double"] * 24
    rng.shuffle(cases)
    width = round(0.75 * rate)
    wave = rng.normal(0, 0.0004, (2, len(cases) * width))
    labels = []
    for i, case in enumerate(cases):
        pos = i * width + round(rng.uniform(0.075, 0.13) * rate)
        truth = []
        echo = None
        for j in range(1 + int(case == "double")):
            if j:
                pos += round(rate * rng.uniform(0.032, 0.095))
            start = pos - round(0.004 * rate)
            x, delay = atoms[rng.integers(len(atoms))] if atoms else tom(rate, rng)
            y = x * rng.uniform(0.6, 0.95)
            wave[:, start : start + y.shape[1]] += y
            truth.append([pos + delay[0], pos + delay[1], pos])
            if case.endswith("echo"):
                lag = round(rate * rng.uniform(0.008, 0.045))
                echo = pos + lag
                reflection = y * rng.uniform(0.17, 0.45)
                if case == "one_echo":
                    reflection[0] = 0
                wave[:, start + lag : start + lag + y.shape[1]] += reflection
        labels.append((case, truth, echo))
    return np.rint(wave * (30000 / np.max(abs(wave)))).astype("<i2"), labels, width


def streams(paths, role, rate):
    import analyze

    if not hasattr(analyze, "onset_events"):
        mics = [
            [round(t * rate) for t, _ in analyze.events(path, role)] for path in paths
        ]
        # Legacy analyzer emitted both streams. Never add a retrospective merger.
        yield "legacy", [*mics, sorted(mics[0] + mics[1])]
        return
    from core.fusion import fuse
    from core.onsets import select

    named = {f"{role}{i}": p for i, p in enumerate(paths, 1)}
    obs = {name: analyze.onset_events(path, role) for name, path in named.items()}
    fused = [e for _, e in fuse(obs, named, rate)]
    for purpose in ("normal", "detail"):
        yield (
            purpose,
            [
                [e.sample for e in select(events, purpose)]
                for events in [*obs.values(), fused]
            ],
        )


def score(times, labels, width, rate, channel, ms):
    tolerance = round(rate * ms * 0.001)
    by_case = {}
    for i, (case, truth, echo) in enumerate(labels):
        row = by_case.setdefault(case, Counter())
        row["slots"] += 1
        observed = [p for p in times if i * width <= p < (i + 1) * width]
        if len(observed) > len(truth):
            row["surplus_slots"] += 1
        for hit in truth:
            target = hit[channel]
            if observed and min(abs(p - target) for p in observed) <= tolerance:
                p = min(observed, key=lambda p: abs(p - target))
                observed.remove(p)
                row["tp"] += 1
                row["signed_frames"] += p - target
                row["abs_frames"] += abs(p - target)
            else:
                row["fn"] += 1
        row["fp"] += len(observed)
        for p in observed:
            if min(abs(p - q[channel]) for q in truth) <= round(0.008 * rate):
                row["near"] += 1
            if (
                len(truth) == 1
                and 0.008 * rate <= p - truth[0][channel] <= 0.045 * rate
            ):
                row["late"] += 1
            if echo and abs(p - (echo + truth[0][channel] - truth[0][2])) <= tolerance:
                row["echo_match"] += 1
    return by_case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inside", type=Path)
    parser.add_argument("outside", type=Path)
    parser.add_argument("--split", choices=["dev", "test"], required=True)
    args = parser.parse_args()
    rate, atoms = extract([args.inside, args.outside], args.split)
    delays = np.array([b - a for _, (a, b) in atoms]) * 1000 / rate
    seed = 6201 if args.split == "dev" else 9201
    digest = hashlib.sha256()
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        paths = [Path(tmp) / f"mic{i}.wav" for i in range(2)]
        for role, bank in [("kick", atoms), ("tom", [])]:
            for j in range(4):
                audio, labels, width = mix(rate, bank, np.random.default_rng(seed + j))
                digest.update(audio.tobytes())
                digest.update(json.dumps(labels).encode())
                for path, x in zip(paths, audio, strict=True):
                    wavfile.write(path, rate, x)
                for policy, channels in streams(paths, role, rate):
                    for ms in (5, 10):
                        for n, times in enumerate(channels):
                            key = f"{role}-{policy}-{n}-{ms}"
                            values = results.setdefault(key, {})
                            for case, counts in score(
                                times, labels, width, rate, n, ms
                            ).items():
                                for field in (case, "all"):
                                    values.setdefault(field, Counter()).update(counts)
    print(
        json.dumps(
            {
                "split": args.split,
                "rate": rate,
                "atoms": len(atoms),
                "out_minus_in_ms": np.percentile(delays, [10, 50, 90]).tolist(),
                "digest": digest.hexdigest(),
                "results": results,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
