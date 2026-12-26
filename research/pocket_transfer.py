"""Perturb isolated hits in human performances. No audio, fitting or approvals.

A change outside an injected slip is a deviation from the source, which can
itself contain mistakes. Measure recovery and collateral movement separately.
"""

import argparse
import csv
import hashlib
import io
import json
import math
from collections import Counter, defaultdict
from importlib import import_module
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from groove_transfer import DIGEST

from core.quantize import plan

RATE = 48000
MS = RATE // 1000
ROLES = {36: "kick", 37: "snare", 38: "snare", 40: "snare"}


def performances(path, split, later=False):
    midi = import_module("mido")
    with path.open("rb") as src:
        if hashlib.file_digest(src, "sha256").hexdigest() != DIGEST:
            raise ValueError("Expected Groove MIDI v1.0.0 MIDI-only archive")
        with ZipFile(src) as z:
            meta = csv.DictReader(io.StringIO(z.read("groove/info.csv").decode()))
            songs = [
                r
                for r in meta
                if r["split"] == split
                and r["beat_type"] == "beat"
                and r["time_signature"] == "4-4"
            ]
            for row in sorted(songs, key=lambda r: r["id"]):
                events = []
                elapsed = 0.0
                bar = 240 / int(row["bpm"])
                start = math.ceil(45 / bar) * bar if later else 0.0
                if later and start + 45 > float(row["duration"]):
                    continue
                data = z.read("groove/" + row["midi_filename"])
                for e in midi.MidiFile(file=io.BytesIO(data)):
                    elapsed += e.time
                    if elapsed < start:
                        continue
                    if elapsed >= start + 45:
                        break
                    if e.type == "note_on" and e.velocity and e.note in ROLES:
                        events.append(
                            (round((elapsed - start) * RATE), ROLES[e.note], e.velocity)
                        )
                yield row["id"] + ("/late" if later else ""), int(row["bpm"]), events


def observations(song, bpm, events, mode):
    """Derive bar/beat from the *perturbed* time. Never tell plan the clean slot."""
    key = hashlib.sha256(("bak-pocket-12/" + song).encode()).digest()
    rng = np.random.default_rng(int.from_bytes(key[:8], "little"))
    step = RATE * 15 / bpm
    times = [t for t, _, _ in events]
    gaps = np.diff([-RATE, *times, 46 * RATE])
    slots = Counter(round(t / step) for t in times)
    eligible = [
        i
        for i, (t, _, velocity) in enumerate(events)
        if min(gaps[i], gaps[i + 1]) >= 110 * MS
        and velocity > 45
        and slots[round(t / step)] == 1
    ]
    errors = {}
    for i in rng.permutation(eligible)[: (len(eligible) + 5) // 10]:
        errors[int(i)] = int(rng.choice([-1, 1])) * int(rng.integers(22, 35)) * MS
    rows, refs, changes = [], [], []
    for i, (source, role, velocity) in enumerate(events):
        t = source
        error = errors.get(i, 0)
        ref = t + RATE + int(rng.integers(-3, 4)) * MS
        if mode == "partner":
            # A constructed partner follows the drummer with different
            # repeatable lags per beat and small independent timing jitter.
            t = (
                ref
                + int(rng.integers(-2, 3)) * MS
                - RATE
                + ((15, -9, 12, -17)[round(t / step) // 4 % 4] * MS)
            )
            refs.append(ref)
        t += error
        slot = round(t / step)
        offset = t - slot * step
        rows.append(
            {
                "sample": t + RATE,
                "source": role,
                "bar": slot // 16 + 1,
                "beat": slot // 4 % 4 + 1,
                "sub": ("1", "e", "&", "a")[slot % 4],
                "vs_grid_ms": round(offset / MS, 1),
                "flags": "edge" if abs(offset) >= 0.4 * step else "",
                "editable": int(velocity > 45),
            }
        )
        changes.append(error)
    return rows, refs, changes


def evaluate(archive, split, later=False):
    stats = defaultdict(Counter)
    digest = hashlib.sha256()
    count = 0
    for song, bpm, events in performances(archive, split, later):
        count += 1
        for mode in ("grid", "partner"):
            rows, refs, errors = observations(song, bpm, events, mode)
            counts = Counter((r["bar"], r["beat"], r["sub"], r["source"]) for r in rows)
            for r in rows:
                if counts[r["bar"], r["beat"], r["sub"], r["source"]] > 1:
                    r["flags"] = "multiple_hits"
            digest.update(
                json.dumps([song, mode, rows, refs, errors], sort_keys=True).encode()
            )
            actions = plan(rows, refs, RATE, RATE * 47)
            for row, error, (_, _, shift) in zip(rows, errors, actions, strict=True):
                if (row["flags"] or not row["editable"]) and shift:
                    raise AssertionError("Protected event moved")
                moved = abs(shift) > 3 * MS
                stats[mode].update(
                    events=1,
                    injected=int(bool(error)),
                    collateral=int(not error and moved),
                    improved=int(moved and abs(error + shift) < abs(error)),
                    worsened=int(error != 0 and abs(error + shift) > abs(error)),
                    recovered_samples=abs(error) - abs(error + shift) if error else 0,
                    deviation_samples=abs(shift) if not error else 0,
                    original_samples=abs(error),
                )
    for group in stats.values():
        group["dry_mae_us"] = round(
            group["original_samples"] * 1000000 / (RATE * group["events"])
        )
        group.update(
            mae_us=round(
                (
                    group["original_samples"]
                    + group["deviation_samples"]
                    - group["recovered_samples"]
                )
                * 1000000
                / (RATE * group["events"])
            )
        )
    return {
        "split": split,
        "later": later,
        "songs": count,
        "sha256": digest.hexdigest(),
        "scores": stats,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("--split", choices=("train", "validation", "test"), required=True)
    cli.add_argument(
        "--later",
        action="store_true",
        help="Next complete 45 s from the first bar at or after 45 s",
    )
    args = cli.parse_args()
    print(json.dumps(evaluate(args.archive, args.split, args.later), indent=2))
