"""Controlled synthetic close-mic leakage test, independent of performance audio.

PYTHONPATH=scripts python research/kit_transfer.py --split dev

Analyze complete tracks. One isolated or simultaneous pattern per slot.
Kick in/out observe a single drum. Tom mics represent two independent heads.
Truth is the start sample on the directly played drum, not delayed spill.
No detector-derived stimulus, manual approval, edit or recording required.
"""

import argparse
import csv
import hashlib
import json
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

VOICES = ("kick", "snare", "hat", "tom1", "tom2")
MICS = ("kick1", "kick2", "snare1", "hat1", "tom1", "tom2")
PATTERNS = (
    ("kick",),
    ("snare",),
    ("hat",),
    ("tom1",),
    ("tom2",),
    ("kick", "snare"),
    ("kick", "hat"),
    ("snare", "hat"),
    ("tom1", "tom2"),
    ("tom1", "snare"),
    ("tom2", "kick"),
    ("tom1", "tom2", "kick"),
    ("tom1", "tom2", "snare"),
    ("tom1", "hat"),
    ("tom2", "hat"),
    ("tom2", "snare", "kick"),
)


def source(rate, rng, voice, pitch):
    t = np.arange(round(0.31 * rate)) / rate
    noise = rng.standard_normal(len(t))
    tone = np.sin(2 * np.pi * pitch * (t + 0.004 * (1 - np.exp(-t / 0.012))))
    if voice == "kick":
        x = tone * np.exp(-t / 0.078) + 0.18 * noise * np.exp(-t / 0.002)
    elif voice == "snare":
        x = (tone + 0.8 * noise) * np.exp(-t / 0.04)
    elif voice == "hat":
        x = np.diff(noise, prepend=0) * np.exp(-t / 0.045)
    else:
        x = (tone + 0.40 * np.sin(2 * np.pi * 1.52 * pitch * t)) * np.exp(
            -t / rng.uniform(0.07, 0.15)
        )
        x += 0.35 * noise * np.exp(-t / 0.003)
    fade = round(0.02 * rate)
    x[-fade:] *= np.linspace(1, 0, fade)
    return x / np.sqrt(np.mean(x[: round(rate * 0.01)] ** 2))


def voice_of(tag):
    return tag if tag.startswith("tom") else tag.rstrip("12")


def simulate(rate, seed, *, soft=False):
    rng = np.random.default_rng(seed)
    slots = list(PATTERNS) * 4
    if soft:
        slots.extend(list(PATTERNS[5:]) * 6)
    rng.shuffle(slots)
    width = round(0.5 * rate)
    channels = {m: rng.normal(0, 0.0008, width * len(slots)) for m in MICS}
    pitches = {
        "kick": rng.uniform(48, 86),
        "snare": rng.uniform(170, 245),
        "hat": 0,
        "tom1": rng.uniform(134, 194),
        "tom2": rng.uniform(82, 128),
    }
    # Each take has a fixed kit layout and independent preamp gains.
    paths = {}
    for v in VOICES:
        for m in MICS:
            direct = voice_of(m) == v
            if m == "kick2" and direct:
                delay = rng.uniform(0.0004, 0.002)
                level = rng.uniform(0.55, 0.95)
                fc = rng.uniform(500, 2500)
            elif direct:
                delay, level, fc = 0, 1, 0.45 * rate
            else:
                delay = rng.uniform(0.0008, 0.006)
                level = rng.uniform(0.04, 0.30)
                fc = rng.uniform(850, 6500)
            paths[v, m] = (
                round(delay * rate),
                level * rng.choice([-1, 1]),
                fc,
                round(rate * rng.uniform(0.007, 0.036)),
                rng.uniform(0.06, 0.28),
            )

    labels = []
    for i, voices in enumerate(slots):
        when = i * width + round(rate * rng.uniform(0.06, 0.095))
        truth = {}
        for voice in voices:
            pos = when + round(rate * rng.uniform(0, 0.006))
            truth[voice] = pos
            if soft:
                gain = (
                    rng.uniform(0.55, 1)
                    if voice == voices[0]
                    else rng.choice([0.04, 0.12, 0.24])
                )
            else:
                gain = rng.uniform(0.3, 1)
            x = (
                source(rate, rng, voice, pitches[voice] * rng.uniform(0.96, 1.04))
                * gain
            )
            for mic in MICS:
                lag, level, fc, echo, mix = paths[voice, mic]
                # Small spectral and attenuation changes, a delayed reflection,
                # and a local drum resonance when a different drum is played.
                fc = min(rate * 0.46, fc * rng.uniform(0.76, 1.24))
                a = np.exp(-2 * np.pi * fc / rate)
                y = level * rng.uniform(0.90, 1.1) * signal.lfilter([1 - a], [1, -a], x)
                if voice_of(mic) != voice and mic.startswith("tom"):
                    t = np.arange(len(y)) / rate
                    y += (
                        level
                        * gain
                        * rng.uniform(0.08, 0.30)
                        * np.sin(2 * np.pi * pitches[mic] * t)
                        * np.exp(-t / 0.045)
                    )
                start = pos + lag
                channels[mic][start : start + len(y)] += y
                channels[mic][start + echo : start + echo + len(y)] += mix * y
        labels.append(truth)
    for x in channels.values():
        x[:] *= 10 ** (rng.uniform(-8, 8) / 20)
    scale = 30000 / max(np.max(np.abs(x)) for x in channels.values())
    return (
        {m: np.rint(x * scale).astype("<i2") for m, x in channels.items()},
        labels,
        width,
    )


def run(rate, channels):
    from analyze import analyze

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        tracks = {}
        for mic, x in channels.items():
            path = root / (mic + ".wav")
            wavfile.write(path, rate, x)
            tracks.setdefault(mic.rstrip("12"), []).append(str(path))
        config = root / "config.json"
        config.write_text(
            json.dumps(
                {
                    "tracks": tracks,
                    "instrument": "drums",
                    "bpm": 120,
                    "beats": 4,
                    "downbeat_sec": 0,
                }
            )
        )
        analyze(config, root / "result", announce=False)
        with (root / "result" / "hits.csv").open(encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))


def score(rate, rows, labels, width, ms):
    result = {}
    grouped = [[] for _ in labels]
    for row in rows:
        grouped[int(row["sample"]) // width].append(row)
    for truth, group in zip(labels, grouped, strict=True):
        for voice in VOICES:
            observed = [
                int(row["sample"]) for row in group if voice_of(row["source"]) == voice
            ]
            expected = voice in truth
            hit = expected and any(
                abs(t - truth[voice]) <= round(rate * ms * 0.001) for t in observed
            )
            extras = len(observed) - int(hit)
            counts = Counter(tp=int(hit), fp=extras, fn=int(expected and not hit))
            if not expected:
                counts["absent_slots"] = 1
                counts["spill_slots"] = int(bool(observed))
                counts["spill_markers"] = len(observed)
                if group and "editable" in group[0]:
                    counts["spill_editable"] = sum(
                        row["editable"] == "1"
                        for row in group
                        if voice_of(row["source"]) == voice
                    )
            for key in [voice, "tom" if voice.startswith("tom") else "non_tom"]:
                result.setdefault(key, Counter()).update(counts)
        n = sum(v.startswith("tom") for v in truth)
        if n == 0:
            name = "no_tom"
        elif n == 2:
            name = "two_toms"
        elif len(truth) == 1:
            name = "solo_tom"
        else:
            name = "one_tom_plus_other"
        events = [row for row in group if row["source"].startswith("tom")]
        valid = sum(
            any(
                row["source"] == v
                and abs(int(row["sample"]) - t) <= round(rate * ms * 0.001)
                for row in events
            )
            for v, t in truth.items()
            if v.startswith("tom")
        )
        result.setdefault(name, Counter()).update(
            slots=1,
            exact=int(valid == n == len(events)),
            tp=valid,
            fp=len(events) - valid,
            fn=n - valid,
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    parser.add_argument(
        "--soft",
        action="store_true",
        help="Use quieter secondary strokes in denser simultaneous patterns",
    )
    args = parser.parse_args()
    first = 45310 if args.split == "dev" else 95310
    rates = (24000, 44100, 48000)
    if args.soft:
        first = 403051 if args.split == "dev" else 903051
    else:
        rates *= 2
    digest = hashlib.sha256()
    totals = {}
    for i, rate in enumerate(rates):
        channels, labels, width = simulate(
            rate, first + (938 if args.soft else 1) * i, soft=args.soft
        )
        for x in channels.values():
            digest.update(x.tobytes())
        digest.update(json.dumps(labels).encode())
        rows = run(rate, channels)
        if args.soft:
            # Preserve the pilot's 5.01 ms strict window for the separate
            # primary/secondary breakdown. Main counts use rounded samples.
            observed = {v: [] for v in VOICES}
            for row in rows:
                observed[voice_of(row["source"])].append(int(row["sample"]))
            counts = totals.setdefault("gain-5.01", Counter())
            for truth in labels:
                for index, (voice, t) in enumerate(truth.items()):
                    key = "primary" if index == 0 else "soft"
                    counts[key] += 1
                    counts[key + "-tp"] += int(
                        any(abs(x - t) < 0.00501 * rate for x in observed[voice])
                    )
        for ms in (5, 10):
            values = score(rate, rows, labels, width, ms)
            for key, c in values.items():
                totals.setdefault(f"{key}-{ms}", Counter()).update(c)
    print(
        json.dumps(
            {
                "split": args.split,
                "seed": first,
                **({"soft": True, "seed_stride": 938} if args.soft else {}),
                "sha256": digest.hexdigest(),
                "counts": totals,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
