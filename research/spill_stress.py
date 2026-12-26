"""Repeated independent soft strikes vs spill. Run with PYTHONPATH=scripts.

One pair per synthetic take. Each starts with isolated accents so the test
can expose a detector that mistakes consistent soft accompaniment for bleed.
Known candidate and waveform detection arms use the same generated PCM.
"""

import argparse
import hashlib
import json
import tempfile
from collections import Counter
from pathlib import Path
from typing import TypedDict

import numpy as np
from kit_transfer import source
from scipy import signal
from scipy.io import wavfile

PAIRS = (("kick1", "snare1"), ("kick1", "tom2"), ("tom1", "tom2"), ("tom1", "snare1"))
GAINS = (0.03, 0.06, 0.12, 0.20, 0.30)
CALIBRATION = 12
TRIALS = 24


def scene(pair, rate, seed, mode, gain, delay_kind):
    rng = np.random.default_rng(seed)
    width = round(0.36 * rate)
    pitch = {"kick1": 65, "snare1": 196, "tom1": 167, "tom2": 103}
    audio = rng.normal(0, 0.0002, (2, width * (CALIBRATION + TRIALS)))
    mic_gain = 10 ** (rng.uniform(-6, 6, 2) / 20)
    probes = [[], []]
    labels = []
    spill_delay = round(0.003 * rate)
    for i in range(CALIBRATION + TRIALS):
        start = i * width + round(0.018 * rate)
        offset = rng.uniform(-0.0075, 0.0075)
        ghost = start + (spill_delay if delay_kind == "fixed" else round(offset * rate))
        level = rng.uniform(0.8, 1)
        x, y = [
            source(rate, rng, tag.rstrip("12"), pitch[tag] * rng.uniform(0.96, 1.04))
            for tag in pair
        ]
        if i < CALIBRATION:
            audio[1, start : start + len(y)] += level * y
            probes[1].append((start, level))
            continue
        audio[0, start : start + len(x)] += level * x
        probes[0].append((start, level))
        spill = start + spill_delay
        fc = rng.uniform(1800, 4900)
        if mode != "isolated":
            a = np.exp(-2 * np.pi * fc / rate)
            audio[1, spill : spill + len(x)] += (
                0.11 * level * signal.lfilter([1 - a], [1, -a], x)
            )
        if mode != "null":
            audio[1, ghost : ghost + len(y)] += gain * level * y
        target = spill if mode == "null" else ghost
        probes[1].append((target, max(gain, 0.11 if mode != "isolated" else 0) * level))
        labels.append((i * width, target))
    audio *= mic_gain[:, None]
    return (
        np.rint(audio * 30000 / np.max(abs(audio))).astype("<i2"),
        probes,
        labels,
        width,
    )


class _Extras(TypedDict, total=False):
    power: float


def known(tag, wave, probes, rate):
    from core.onsets import OnsetEvent

    out = []
    for t, strength in probes:
        kwargs: _Extras = {}
        if "power" in OnsetEvent.__dataclass_fields__:
            kwargs["power"] = float(
                np.mean((wave[t : t + round(0.024 * rate)].astype(float) / 32768) ** 2)
            )
        quiet = strength < 0.42
        out.append(
            OnsetEvent(
                t,
                tag.rstrip("12"),
                strength,
                0.93,
                1.0,
                (tag,),
                "ghost" if quiet else None,
                True,
                not quiet,
                **kwargs,
            )
        )
    return out


def summarize(events, labels, width, rate, negative):
    from core.onsets import select

    metrics = Counter(slots=len(labels))
    for purpose in ("normal", "protect", "edit", "bleed"):
        selected = (
            [e for e in events if e.articulation == "bleed"]
            if purpose == "bleed"
            else select(events, purpose)
        )
        times = {e.sample // width: [] for e in selected}
        for e in selected:
            times[e.sample // width].append(e.sample)
        for start, target in labels:
            # Null slots contain no target. Any target-mic marker is spurious.
            values = times.get(start // width, ())
            if any(negative or abs(p - target) <= round(0.005 * rate) for p in values):
                metrics[purpose] += 1
    return metrics


def run(folder, pair, rate, seed, mode, gain, kind, digest):
    from analyze import onset_events
    from core.fusion import fuse

    audio, probes, labels, width = scene(pair, rate, seed, mode, gain, kind)
    digest.update(audio.tobytes())
    paths = {}
    supplied = {}
    detected = {}
    for tag, x, points in zip(pair, audio, probes, strict=True):
        path = folder / (tag + ".wav")
        wavfile.write(path, rate, x)
        paths[tag] = path
        supplied[tag] = known(tag, x, points, rate)
        detected[tag] = onset_events(path, tag.rstrip("12"))
    target = pair[1]
    for name, obs in [("known", supplied), ("detected", detected)]:
        after = [e for tag, e in fuse(obs, paths, rate) if tag == target]
        counts = summarize(after, labels, width, rate, mode == "null")
        before = summarize(obs[target], labels, width, rate, mode == "null")
        counts.update({"pre_" + k: v for k, v in before.items() if k != "slots"})
        yield name, counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    args = parser.parse_args()
    first = 7400 if args.split == "dev" else 8400
    digest = hashlib.sha256()
    result = {}
    with tempfile.TemporaryDirectory() as tmp:
        for i, pair in enumerate(PAIRS):
            for j, rate in enumerate((24000, 44100, 48000)):
                seed = first + 10 * i + j
                for mode in ("isolated", "mixed", "null"):
                    for kind in ("fixed",) if mode == "null" else ("fixed", "jitter"):
                        for gain in (0.0,) if mode == "null" else GAINS:
                            for arm, counts in run(
                                Path(tmp), pair, rate, seed, mode, gain, kind, digest
                            ):
                                key = f"{arm}/{mode}/{kind}/{gain:.2f}/{pair[0]}-{pair[1]}"
                                result.setdefault(key, Counter()).update(counts)
    print(
        json.dumps(
            {"split": args.split, "digest": digest.hexdigest(), "results": result},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
