"""Full TD-11 schedules for hi-hat attribution. See kit_articulations.md."""

import argparse
import csv
import hashlib
import io
import json
import tempfile
from collections import Counter, defaultdict
from importlib import import_module
from pathlib import Path
from typing import NamedTuple
from zipfile import ZipFile

import numpy as np
from groove_transfer import DIGEST
from kit_external import verify
from kit_three import DIGESTS, bank
from scipy.io import wavfile

from analyze import analyze

NOTES = {
    "kick": (36,),
    "snare": (37, 38, 40),
    "tom": (48, 50, 45, 47, 43, 58),
    "closed": (22, 42),
    "open": (26, 46),
    "pedal": (44,),
    "ride": (51, 59),
    "bell": (53,),
    "crash": (49, 55, 57, 52),
}
ART = {n: k for k, notes in NOTES.items() for n in notes}
HATS = {"closed", "open", "pedal"}
CRO = {
    "KDrumR": "kick",
    "Snare": "snare",
    "Tom1": "tom",
    "HihatClosed": "closed",
    "HihatClosedNoPedal": "closed",
    "HihatOpen": "open",
    "HihatSemiOpen": "open",
    "HihatPedal": "pedal",
    "HihatPedalHit": "pedal",
    "RideR": "ride",
    "RideRBell": "bell",
    "CrashR": "crash",
}


def schedules(path, split):
    midi = import_module("mido")
    official = {
        "validation": "validation",
        "challenge": "test",
        "later": "test",
        "fills": "test",
    }.get(split)
    start = 20 if split == "later" else 0
    fills = split == "fills"
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Expected Google Groove MIDI v1")
    with ZipFile(path) as z:
        rows = csv.DictReader(io.StringIO(z.read("groove/info.csv").decode()))
        seen = Counter()
        for row in sorted(
            rows, key=lambda r: hashlib.sha256(r["id"].encode()).hexdigest()
        ):
            if (
                row["split"] != (official or "train")
                or (not fills and float(row["duration"]) < start + 20)
                or row["beat_type"] != ("fill" if fills else "beat")
            ):
                continue
            who = row["drummer"]
            index = seen[who]
            seen[who] += 1
            if official:
                if row["time_signature"] != "4-4":
                    continue
            elif split == "reserve":
                if not 14 <= index < 22:
                    continue
            elif not 6 <= index < 14 or index % 2 != int(split == "test"):
                continue
            notes = []
            elapsed = 0.0
            for e in midi.MidiFile(
                file=io.BytesIO(z.read("groove/" + row["midi_filename"]))
            ):
                elapsed += e.time
                if elapsed >= start + 20:
                    break
                if elapsed >= start and e.type == "note_on" and e.velocity:
                    notes.append((0.5 + elapsed - start, ART[e.note], e.velocity))
            yield notes, int(row["bpm"])


def library(args):
    if args.kit == "cro":
        sf = import_module("soundfile")

        verify(
            args.samples.glob("*.wav"),
            "b1e14d07e8221a243604bfda26f683b2f97918a740e72f34d9f8471caa6c969d",
        )
        by_role = defaultdict(list)
        for path in sorted(args.samples.glob("*.wav")):
            y, sr = sf.read(path, dtype="float32")
            if sr != 48000 or y.shape[1] != 15:
                raise ValueError("Expected 48 kHz 15-mic CrocellKit 1.1")
            role = CRO[path.stem.split("-", 1)[1]]
            # Instrument XML filechannel order differs from DrumGizmo output order.
            direct = {
                "kick": 5,
                "snare": 12,
                "tom": 13,
                "ride": 10,
                "bell": 10,
                "crash": 9,
            }.get(role, 4)
            v = abs(y[:, direct])
            onset = int(np.argmax(v >= 0.10 * v.max()))
            by_role[role].append((v.max(), onset, y[:, [5, 12, 4]].T.copy()))
        if sum(map(len, by_role.values())) != 60:
            raise ValueError("Expected 60 Crocell samples")
        return 48000, {
            role: sorted(rows, key=lambda x: x[0]) for role, rows in by_role.items()
        }
    verify(args.samples.glob("*.flac"), DIGESTS[args.kit])
    verify(args.more.glob("*.flac"), DIGESTS["more"])
    samples = bank(args.kit, args.samples, args.more, args.split != "dev")
    samples["closed"] = samples.pop("hat")
    samples["pedal"] = samples.pop("foot", samples["closed"])
    return 44100, samples


def render(notes, samples, sr, rng):
    plans = []
    for stamp, role, v in notes:
        rows = samples[role]
        _, lead, y = rows[round((v - 1) * (len(rows) - 1) / 126)]
        plans.append((round(stamp * sr), role, v, lead, y))
    waves = np.zeros((3, 21 * sr), dtype=np.float32)
    truth = []
    for i, (t, role, v, lead, y) in enumerate(plans):
        start = t - lead
        if start < 0:
            raise ValueError("Unexpected pre-roll")
        n = min(y.shape[1], waves.shape[1] - start)
        if role == "open":
            choke = next(
                (j for j, r, *_ in plans[i + 1 :] if r in {"closed", "pedal"}), None
            )
            if choke is not None and choke - start < n:
                k = choke - start
                n = min(n, k + round(0.018 * sr))
                waves[:, start:choke] += y[:, :k]
                waves[:, choke : start + n] += y[:, k:n] * np.linspace(1.0, 0.0, n - k)
                truth.append((t, role, v))
                continue
        waves[:, start : start + n] += y[:, :n]
        truth.append((t, role, v))
    waves *= 10 ** (rng.uniform(-4, 4, (3, 1)) / 20)
    return np.rint(waves * 28000 / np.max(abs(waves))).astype("<i2"), truth


class Marker(NamedTuple):
    sample: int
    editable: bool
    proposed: bool


def markers(x, sr, folder, bpm, take, roles):
    tracks = {}
    for role, y in zip(roles, x, strict=True):
        path = folder / (role + ".wav")
        wavfile.write(path, sr, y)
        tracks[role] = [path.name]
    config = folder / "config.json"
    config.write_text(
        json.dumps(
            {"instrument": "drums", "tracks": tracks, "bpm": bpm, "downbeat_sec": 0.5}
        )
    )
    out = folder / str(take)
    analyze(config, out, announce=False)
    with (out / "hits.csv").open(encoding="utf-8-sig", newline="") as stream:
        result = defaultdict(list)
        for r in csv.DictReader(stream):
            result[r["source"]].append(
                Marker(
                    int(r["sample"]),
                    r["editable"] == "1",
                    int(r["suggested_samples"]) != 0,
                )
            )
        return result


def detect(x, sr, folder, bpm, take):
    return markers(x, sr, folder, bpm, take, ("kick", "snare", "hat"))["hat1"]


def match(notes, events, sr, ms, ids, take, *, wanted=HATS):
    ref = [(t, r, v) for t, r, v in notes if r in wanted]
    others = [(t, r) for t, r, v in notes if r not in wanted]
    limit = round(ms * sr / 1000)
    counts = Counter(labels=len(ref))
    i = 0
    for t, r, v in ref:
        counts[r] += 1
        counts["soft"] += int(v <= 45)
        counts["joint"] += int(any(abs(u - t) <= round(0.010 * sr) for u, _ in others))
    for e in events:
        while i < len(ref) and ref[i][0] < e.sample - limit:
            i += 1
        if i < len(ref) and ref[i][0] <= e.sample + limit:
            ids[f"{ms}_matched"].append((take, i))
            if e.editable:
                ids[f"{ms}_editable"].append((take, i))
            if e.proposed:
                ids[f"{ms}_proposed"].append((take, i))
            t, r, v = ref[i]
            joint = any(abs(u - t) <= round(0.010 * sr) for u, _ in others)
            for k in (
                "tp",
                r + "_tp",
                "soft_tp" if v <= 45 else "strong_tp",
                "joint_tp" if joint else "solo_tp",
            ):
                counts[k] += 1
                counts["editable_" + k] += int(e.editable)
                counts["proposed_" + k] += int(e.proposed)
            i += 1
        else:
            dist, role = min(
                ((abs(u - e.sample), role) for u, role in others), default=(sr, "none")
            )
            for k in ("fp", (role if dist <= round(0.020 * sr) else "other") + "_fp"):
                counts[k] += 1
                counts["editable_" + k] += int(e.editable)
                counts["proposed_" + k] += int(e.proposed)
    counts["fn"] = len(ref) - counts["tp"]
    return counts


def run(args):
    rate, samples = library(args)
    scores = defaultdict(Counter)
    ids = defaultdict(list)
    digest = hashlib.sha256()
    rng = np.random.default_rng(803341)
    takes = 0
    with tempfile.TemporaryDirectory() as tmp:
        for notes, bpm in schedules(args.midi, args.split):
            x, truth = render(notes, samples, rate, rng)
            digest.update(x.tobytes() + json.dumps(truth).encode())
            digest.update(str(bpm).encode())
            events = detect(x, rate, Path(tmp), bpm, takes)
            for ms in [5, 10, 20]:
                scores[ms].update(match(truth, events, rate, ms, ids, takes))
            takes += 1
    return {
        "kit": args.kit,
        "split": args.split,
        "takes": takes,
        "sha256": digest.hexdigest(),
        "scores": scores,
        "matched_ids": ids,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kit", choices=("drs", "mul", "cro"), required=True)
    p.add_argument("--samples", type=Path, required=True)
    p.add_argument("--more", type=Path)
    p.add_argument("--midi", type=Path, required=True)
    p.add_argument("--split", choices=["dev", "test", "reserve"], required=True)
    p.add_argument("--against", type=Path)
    a = p.parse_args()
    if a.kit != "cro" and not a.more:
        p.error("Need --more for DRS and Muldjord.")
    result = run(a)
    if a.against:
        prev = json.loads(a.against.read_text())
        if result["sha256"] != prev["sha256"]:
            raise ValueError("Input mismatch")
        changes = {}
        for key in sorted(set(prev["matched_ids"]) | set(result["matched_ids"])):
            old = set(map(tuple, prev["matched_ids"].get(key, [])))
            new = set(result["matched_ids"].get(key, []))
            changes[key] = {"lost": len(old - new), "added": len(new - old)}
        result["changes"] = changes
    print(json.dumps(result, indent=2, sort_keys=True))
