"""Reassemble paired acoustic hits on genuine Groove MIDI schedules.

Pass the official MIDI-only ZIP, then kick in/out and snare top/bottom.
Data stay local. No recordings or labels are distributed with this script.
"""

import argparse
import csv
import hashlib
import io
import json
import tempfile
from collections import Counter, defaultdict
from importlib import import_module
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from recorded_kick import extract
from recorded_pairs import pool
from scipy.io import wavfile

DIGEST = "651cbc524ffb891be1a3e46d89dc82a1cecb09a57c748c7b45b844c4841dcc1e"
ROLES = ("kick", "snare")


def schedules(path):
    """Google Groove MIDI Dataset v1.0.0, CC BY 4.0. No archive extraction."""
    midi = import_module("mido")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise ValueError("Expected the official groove-v1.0.0-midionly.zip")
        with ZipFile(stream) as z:
            rows = csv.DictReader(io.StringIO(z.read("groove/info.csv").decode()))
            cases = [r for r in rows if r["session"].endswith("/eval_session")]
            if len(cases) != 40 or any(r["split"] != "test" for r in cases):
                raise ValueError("Unexpected evaluation split")
            for row in sorted(cases, key=lambda r: r["id"]):
                data = z.read("groove/" + row["midi_filename"])
                notes = []
                elapsed = 0.0
                for event in midi.MidiFile(file=io.BytesIO(data)):
                    elapsed += event.time
                    if elapsed >= 20:
                        break
                    if event.type != "note_on" or not event.velocity:
                        continue
                    if event.note in (36, 37, 38, 40):
                        notes.append((elapsed, int(event.note != 36), event.velocity))
                yield row["drummer"], int(row["bpm"]), notes


def assemble(rate, libraries, notes, rng):
    wave = np.zeros((2, 21 * rate))
    truth = [[], []]
    for seconds, role, velocity in notes:
        bank = libraries[role]
        atom, lead = bank[rng.integers(len(bank))]
        point = round((0.5 + seconds) * rate)
        lo = point - lead
        wave[role, lo : lo + len(atom)] += atom * (velocity / 127)
        truth[role].append((point, velocity))
    yield "native", wave, truth
    lag = round(0.003 * rate)
    spill = wave.copy()
    spill[:, lag:] += 0.18 * wave[::-1, :-lag]
    yield "spill", spill, truth


def screen(rate, wave, bpm):
    from analyze import analyze

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        tracks = {role: [role + ".wav"] for role in ROLES}
        gain = 30000 / max(1.0, np.max(abs(wave)))
        for role, samples in zip(ROLES, wave, strict=True):
            wavfile.write(
                root / tracks[role][0], rate, np.rint(gain * samples).astype("<i2")
            )
        cfg = {"instrument": "drums", "tracks": tracks, "bpm": bpm, "downbeat_sec": 0}
        path = root / "config.json"
        path.write_text(json.dumps(cfg))
        analyze(path, root / "out", announce=False)
        found = {"kick1": [], "snare1": []}
        with (root / "out/hits.csv").open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                found[row["source"]].append(int(row["sample"]))
        return [sorted(found[role + "1"]) for role in ROLES]


def match(truth, found, radius):
    """Earliest feasible 1:1, maximum cardinality for sorted point events."""
    i = 0
    for j, point in enumerate(truth):
        while i < len(found) and found[i] < point - radius:
            i += 1
        if i < len(found) and found[i] <= point + radius:
            yield j, i
            i += 1


def score(truth, found, rate, stats):
    times = [[p for p, _ in track] for track in truth]
    pairs = list(match(times[0], times[1], round(rate * 0.010)))
    for ms in (2, 5, 10, 30):
        hits = []
        for i, role in enumerate(ROLES):
            matched = {j for j, _ in match(times[i], found[i], round(ms * rate / 1000))}
            hits.append(matched)
            quiet = {j for j, (_, v) in enumerate(truth[i]) if v <= 45}
            counts = Counter(
                tp=len(matched),
                fp=len(found[i]) - len(matched),
                fn=len(times[i]) - len(matched),
                quiet=len(quiet),
                quiet_tp=len(quiet & matched),
            )
            stats[ms][role].update(counts)
            stats[ms]["all"].update(counts)
        stats[ms]["all"].update(
            pairs=len(pairs),
            both=sum(i in hits[0] and j in hits[1] for i, j in pairs),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("midi_zip", "kick_in", "kick_out", "snare_top", "snare_bottom"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    rate, kicks = extract([args.kick_in, args.kick_out], "test")
    sr, snares = pool(args.snare_top, args.snare_bottom, "test")
    if rate != sr:
        raise ValueError("Use matching sample rates")
    libraries = (
        [(x[0], round(0.004 * rate) + delays[0]) for x, delays in kicks],
        [(x, round(0.002 * rate)) for x in snares],
    )
    stats = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))
    rng = np.random.default_rng(26741)
    for drummer, bpm, notes in schedules(args.midi_zip):
        for case, wave, truth in assemble(rate, libraries, notes, rng):
            found = screen(rate, wave, bpm)
            score(truth, found, rate, stats[case])
            score(truth, found, rate, stats[case + "/" + drummer])
    for case in stats.values():
        for values in case.values():
            for c in values.values():
                c["f1"] = 2 * c["tp"] / max(1, 2 * c["tp"] + c["fp"] + c["fn"])
    print(json.dumps(stats, sort_keys=True))


if __name__ == "__main__":
    main()
