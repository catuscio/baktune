"""Repeated spill with a corroborating mic and an optional unrelated player.

Run PYTHONPATH=scripts python research/spill_ensemble.py --split dev.
Use the same generated PCM across revisions. Reserve --split test for
confirmation. All timestamps refer to injected actions in synthetic tracks.
"""

import argparse
import hashlib
import json
import tempfile
from collections import Counter
from itertools import product
from pathlib import Path

import numpy as np
from kit_transfer import source
from scipy.io import wavfile
from scipy.signal import lfilter

from analyze import onset_events
from core.fusion import fuse
from core.onsets import select

PAIRS = (("kick1", "kick2"), ("snare1", "bottom1"))
# Quiet stroke, spill, lead gain, witness gain, receiving gain, extra gain.
MIXES = (
    (0.04, 0.16, 1.0, 0.63, 1.45, 0.9),
    (0.12, 0.11, 0.75, 1.45, 0.65, 1.2),
    (0.26, 0.07, 1.3, 0.70, 1.1, 0.65),
)
RATES = (24000, 48000)
SEEDS = {"dev": 680531, "test": 830921}
PITCH = {"kick": 66, "snare": 182, "tom": 142, "hat": 0}
CALIBRATION = 12
PROBES = 24


def filtered(x, rate, cutoff):
    a = np.exp(-2 * np.pi * cutoff / rate)
    return lfilter([1 - a], [1, -a], x)


def scene(rate, seed, pair, target, mix, pattern, clock, extra):
    rng = np.random.default_rng(seed)
    lead, witness = pair
    other = "hat1" if target == "tom1" else "tom1"
    soft, spill, *gains = MIXES[mix]
    width = round(0.37 * rate)
    size = width * (CALIBRATION + PROBES)
    tags = (lead, witness, target, other)
    channels = {tag: rng.normal(0, 0.0002, size) for tag in tags}
    present = rng.permutation(PROBES) < PROBES // 2
    busy = rng.permutation(PROBES) < PROBES // 2
    labels = []
    witness_lag = round((0.0014 if lead == "kick1" else 0.00065) * rate)
    spill_lag = round(0.003 * rate)

    def note(tag):
        voice = tag.rstrip("1")
        return source(rate, rng, voice, PITCH[voice] * rng.uniform(0.97, 1.03))

    def add(tag, pos, x):
        channels[tag][pos : pos + len(x)] += x

    for i in range(CALIBRATION + PROBES):
        pos = i * width + round(rate * 0.025)
        amplitude = rng.uniform(0.78, 1)
        y = note(target)
        if i < CALIBRATION:
            add(target, pos, amplitude * y)
            continue
        j = i - CALIBRATION
        x = amplitude * note(lead)
        z = note(other) * rng.uniform(0.4, 0.8)
        onset = pos + round(rate * rng.uniform(-0.007, 0.007))
        lag = round(rate * rng.uniform(-0.0075, 0.0075))
        at = pos + (spill_lag if clock == "fixed" else lag)
        active = pattern == "always" or bool(present[j])
        unrelated = extra and bool(busy[j])
        # Keep the spill path present even when the quiet player plays every time.
        add(lead, pos, x)
        add(
            witness,
            pos + witness_lag,
            (-0.65 if lead == "snare1" else 0.75) * filtered(x, rate, 3800),
        )
        add(target, pos + spill_lag, spill * filtered(x, rate, rng.uniform(2450, 3350)))
        if active:
            add(target, at, soft * amplitude * y)
        if unrelated:
            add(other, onset, z)
            add(target, onset + round(rate * 0.004), 0.06 * filtered(z, rate, 4200))
        labels.append((i, pos, at, active, unrelated))
    if not extra:
        del channels[other]
    for tag, gain in zip(tags, gains, strict=True):
        if tag in channels:
            channels[tag] *= gain
    scale = 30000 / max(np.max(abs(v)) for v in channels.values())
    return (
        {tag: np.rint(x * scale).astype("<i2") for tag, x in channels.items()},
        labels,
        width,
        witness_lag,
    )


def event_slots(events, width, purpose):
    hits = {}
    for event in select(events, purpose):
        hits.setdefault(event.sample // width, []).append(event)
    return hits


def evaluate(folder, rate, pair, target, scene_data, digest):
    audio, labels, width, lag = scene_data
    digest.update(json.dumps(labels).encode())
    paths = {}
    detections = {}
    for tag, x in audio.items():
        digest.update(x.tobytes())
        paths[tag] = folder / (tag + ".wav")
        wavfile.write(paths[tag], rate, x)
        detections[tag] = onset_events(
            paths[tag], "snare" if tag == "bottom1" else tag.rstrip("12")
        )
    fused = fuse(detections, paths, rate)
    observed = [e for tag, e in fused if tag == target]
    report = {}
    for name, events in (("pre", detections[target]), ("post", observed)):
        for purpose in ("normal", "protect", "edit"):
            report[name + "_" + purpose] = event_slots(events, width, purpose)
    a, b = pair
    lead = event_slots(detections[a], width, "normal")
    witness = event_slots(detections[b], width, "normal")
    paired = event_slots(
        [e for tag, e in fused if tag in pair and set(pair) <= set(e.sources)],
        width,
        "normal",
    )
    threshold = round(0.005 * rate)

    def near(items, i, t):
        return any(abs(e.sample - t) <= threshold for e in items.get(i, ()))

    for i, pos, t, active, unrelated in labels:
        counts = Counter(slots=1)
        counts["both_observed"] = int(
            near(lead, i, pos) and near(witness, i, pos + lag)
        )
        counts["paired"] = int(near(paired, i, pos))
        for name, items in report.items():
            counts[name] = int(near(items, i, t) if active else bool(items.get(i)))
        counts["suppressed"] = int(counts["pre_normal"] and not counts["post_normal"])
        yield active, unrelated, counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=SEEDS, required=True)
    args = parser.parse_args()
    totals = {}
    digest = hashlib.sha256()
    with tempfile.TemporaryDirectory() as tmp:
        for index, (rate, pair, target) in enumerate(
            product(RATES, PAIRS, ("tom1", "hat1"))
        ):
            seed = SEEDS[args.split] + index
            for mix, pattern, clock, extra in product(
                range(len(MIXES)),
                ("always", "half"),
                ("fixed", "jitter"),
                (False, True),
            ):
                rendered = scene(rate, seed, pair, target, mix, pattern, clock, extra)
                for active, unrelated, c in evaluate(
                    Path(tmp), rate, pair, target, rendered, digest
                ):
                    key = "/".join(
                        (
                            str(rate),
                            pair[0],
                            target,
                            str(mix),
                            pattern,
                            clock,
                            "four" if extra else "three",
                            "present" if active else "absent",
                            "busy" if unrelated else "alone",
                        )
                    )
                    totals.setdefault(key, Counter()).update(c)
    print(
        json.dumps(
            {
                "split": args.split,
                "seed": SEEDS[args.split],
                "digest": digest.hexdigest(),
                "counts": totals,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
