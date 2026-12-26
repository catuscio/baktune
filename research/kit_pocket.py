"""Paired, model-free three-mic proposal audit. See kit_pocket.md."""

import argparse
import csv
import hashlib
import io
import json
import random
import tempfile
from collections import Counter, defaultdict
from importlib import import_module
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from kit_articulations import ART, DIGEST, HATS, detect, library, render, schedules

ROLES = ("kick", "snare", "hat")


def channel(role):
    return "hat" if role in HATS else role


def cases(path):
    """Extend schedules() beyond its reserve and check parity on that split."""
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Expected Groove MIDI v1")
    read = import_module("mido").MidiFile
    previous = iter(schedules(path, "reserve"))
    seen = Counter()
    with ZipFile(path) as z:
        rows = csv.DictReader(io.StringIO(z.read("groove/info.csv").decode()))
        for r in sorted(
            rows, key=lambda r: hashlib.sha256(r["id"].encode()).hexdigest()
        ):
            if (
                r["split"] != "train"
                or float(r["duration"]) < 20
                or r["beat_type"] != "beat"
            ):
                continue
            who = r["drummer"]
            i = seen[who]
            seen[who] += 1
            if not 14 <= i < 30:
                continue
            notes = []
            t = 0
            for event in read(file=io.BytesIO(z.read("groove/" + r["midi_filename"]))):
                t += event.time
                if t >= 20:
                    break
                if event.type == "note_on" and event.velocity:
                    notes.append((0.5 + t, ART[event.note], event.velocity))
            bpm = int(r["bpm"])
            if i < 22:
                if next(previous) != (notes, bpm):
                    raise ValueError("Reserve schedule mismatch")
            elif r["time_signature"] == "4-4":
                yield r["id"], notes, bpm
    if next(previous, None) is not None:
        raise ValueError("Incomplete reserve")


def inject(key, notes):
    rng = random.Random(key)
    shifted = list(notes)
    last = -1.0
    for i, (t, role, v) in enumerate(notes):
        if channel(role) not in ROLES or v < 80 or t - last < 0.4:
            continue
        if (i and t - notes[i - 1][0] < 0.095) or (
            i + 1 < len(notes) and notes[i + 1][0] - t < 0.095
        ):
            continue
        if rng.random() < 0.5:
            continue
        delta = rng.choice((-1, 1)) * rng.randint(22, 34)
        shifted[i] = (t + delta / 1000, role, v)
        last = t
    return shifted


def score(ref, events, rate, ms):
    radius = round(rate * ms / 1000)
    c = Counter(labels=len(ref), events=len(events))
    moves = {}
    i = 0
    for row in events:
        sample = int(row["sample"])
        shift = int(row["suggested_samples"])
        while i < len(ref) and ref[i][0] < sample - radius:
            i += 1
        hit = i < len(ref) and ref[i][0] <= sample + radius
        tag = "tp" if hit else "fp"
        c[tag] += 1
        c[tag + "_editable"] += int(row["editable"] == "1")
        c[tag + "_proposed"] += int(bool(shift))
        c[tag + "_class_" + (row["articulation"] or "none")] += 1
        if hit:
            delta = ref[i][1]
            moves[i] = shift
            c["ambiguous"] += int(
                sum(abs(t - sample) <= radius for t, _ in ref) > 1
                or sum(abs(int(r["sample"]) - ref[i][0]) <= radius for r in events) > 1
            )
            if delta:
                c["injected_detected"] += 1
                c["injected_editable"] += int(row["editable"] == "1")
            i += 1
    c["fn"] = len(ref) - c["tp"]
    for j, (_, delta) in enumerate(ref):
        shift = moves.get(j, 0)
        before, after = abs(delta), abs(delta + shift)
        group = "injected" if delta else "unchanged"
        c[group] += 1
        c[group + "_moved"] += int(bool(shift))
        c[group + "_before_ms"] += before * 1000 / rate
        c[group + "_after_ms"] += after * 1000 / rate
        c["better"] += int(after < before)
        c["worse"] += int(after > before and delta != 0)
    return c


def run(args):
    rate, samples = library(args)
    scores = defaultdict(Counter)
    digest = hashlib.sha256()
    keys = []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for k, (key, original, bpm) in enumerate(cases(args.midi)):
            keys.append(key)
            for condition, notes in (
                ("dry", original),
                ("shifted", inject(key, original)),
            ):
                x, truth = render(
                    notes, samples, rate, np.random.default_rng(941107 + k)
                )
                digest.update(x.tobytes())
                digest.update(json.dumps([key, bpm, truth]).encode())
                take = f"{k}-{condition}"
                detect(x, rate, folder, bpm, take)
                with (folder / take / "hits.csv").open(
                    encoding="utf-8-sig", newline=""
                ) as stream:
                    rows = list(csv.DictReader(stream))
                for role in ROLES:
                    ref = [
                        (t, t - round(original[i][0] * rate))
                        for i, (t, r, v) in enumerate(truth)
                        if channel(r) == role
                    ]
                    events = [row for row in rows if row["source"] == role + "1"]
                    for ms in (5, 20):
                        counts = score(ref, events, rate, ms)
                        for label in (role, "all"):
                            scores[f"{condition}_{ms}_{label}"].update(counts)
    if len(keys) != 30 or len(set(keys)) != 30:
        raise ValueError("Expected 30 distinct 4/4 schedules")
    return {
        "kit": args.kit,
        "sha256": digest.hexdigest(),
        "ids": keys,
        "scores": scores,
    }


def pool(paths):
    scores = defaultdict(Counter)
    kits = {}
    keys = []
    for path in paths:
        row = json.loads(path.read_text())
        if keys and keys != row["ids"]:
            raise ValueError("Schedule mismatch")
        keys = row["ids"]
        kits[row["kit"]] = row["sha256"]
        for label, values in row["scores"].items():
            scores[label].update(
                {
                    field: value
                    for field, value in values.items()
                    if field != "f1" and not field.endswith(("_mae", "_coverage"))
                }
            )
    if set(kits) != {"drs", "mul", "cro"}:
        raise ValueError("Expected one result per kit")
    return {"kit": "all", "sha256": kits, "ids": keys, "scores": scores}


def summarize(scores):
    for c in scores.values():
        c["f1"] = 2 * c["tp"] / (c["labels"] + c["events"])
        for group in ("injected", "unchanged"):
            for phase in ("before", "after"):
                if c[group]:
                    c[group + "_" + phase + "_mae"] = (
                        c[group + "_" + phase + "_ms"] / c[group]
                    )
        c["overall_after_mae"] = (c["injected_after_ms"] + c["unchanged_after_ms"]) / c[
            "labels"
        ]
        c["overall_before_mae"] = c["injected_before_ms"] / c["labels"]
        if c["injected"]:
            c["move_coverage"] = c["injected_moved"] / c["injected"]
            c["improvement_coverage"] = c["better"] / c["injected"]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--kit", choices=("drs", "mul", "cro"))
    mode.add_argument("--pool", type=Path, nargs=3)
    cli.add_argument("--samples", type=Path)
    cli.add_argument("--more", type=Path)
    cli.add_argument("--midi", type=Path)
    cli.add_argument("--against", type=Path)
    cli.set_defaults(split="reserve")
    args = cli.parse_args()
    if args.pool:
        result = pool(args.pool)
    else:
        if not args.samples or not args.midi:
            cli.error("Supply --samples and --midi")
        if args.kit != "cro" and not args.more:
            cli.error("Supply --more for DRS and Muldjord")
        result = run(args)
    if (
        args.against
        and json.loads(args.against.read_text())["sha256"] != result["sha256"]
    ):
        raise ValueError("Different inputs")
    summarize(result["scores"])
    print(json.dumps(result, indent=2, sort_keys=True))
