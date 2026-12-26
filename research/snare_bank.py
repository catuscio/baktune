"""Controlled re-strikes from two Wilkinson Audio snares. Local inputs only."""

import argparse
import hashlib
import io
import json
import re
import tempfile
from collections import Counter, defaultdict
from importlib import import_module
from pathlib import Path

import mkslicer
import numpy as np
import reabeat
from scipy.io import wavfile
from snare_confirm import RATE, score

from analyze import onset_events
from core.fusion import fuse
from core.onsets import select

# SFZ mapping codes, ordered by close mic 1, close mic 2, bottom and overhead.
CODES = (("NDOX", "1IJA"), ("OSS0", "J658"), ("1J07", "PDJ1"), ("UD4F", "6TJD"))
MIC = ("snare1", "snare2", "bottom1", "oh")
BANK = "9b7fae245282d7d5f43b4c8e51ac31f668503a16972b215e459821e910bdc7a3"


def library(root):
    sf = import_module("soundfile")
    names = {}
    labels = [
        "one",
        "two",
        "three",
        "four",
        "five",
        "six",
        "seven",
        "eight",
        "nine",
        "ten",
    ]
    for mic, pair in zip(("top1", "top2", "bottom", "oh"), CODES, strict=True):
        for drum, code in enumerate(pair):
            text = (root / (code + ".txt")).read_text()
            tokens = dict(re.findall(r"#define \$(\w+) (\S+)", text))
            for n, rr in enumerate(labels):
                for level in range(5):
                    tag = tokens[f"CODE_{5 * n + level + 1:02d}"]
                    velocity = tokens[f"VEL{level + 1}"]
                    name = f"{tokens['MIC']}_{tokens['ART']}_{velocity}_{rr}-{tag}.flac"
                    if Path(name).name != name:
                        raise ValueError("Invalid sample name")
                    names[mic, drum, level, n] = name
    digest = hashlib.sha256()
    bank = defaultdict(dict)
    for (mic, drum, level, n), name in sorted(names.items()):
        raw = (root / name).read_bytes()
        digest.update(name.encode() + b"\0" + raw)
        x, rate = sf.read(io.BytesIO(raw), always_2d=True)
        if rate != RATE or x.shape[1] != (2 if mic == "oh" else 1):
            raise ValueError("Expected 44.1 kHz close and stereo overhead microphones")
        bank[drum, level, n][mic] = x.mean(axis=1)
    if digest.hexdigest() != BANK:
        raise ValueError("Expected the four original captures of all 100 strikes")
    for key, row in bank.items():
        length = min(map(len, row.values()))
        raw = np.column_stack(
            [row[k][:length] for k in ("top1", "top2", "bottom", "oh")]
        )
        bank[key] = raw / abs(raw[:, 0]).max()
    return bank


def phrases():
    rng = np.random.default_rng(481369)
    for take in range(10):
        for v in range(5):
            yield "one", [(0.17, v, take, 1)]
        for gap in (16, 24, 32, 48, 72, 105):
            for name, velocity, volume in (("flam", 4, 0.72), ("ghost", 0, 0.22)):
                first = 0.16 + rng.uniform(0, 0.015)
                yield (
                    name,
                    [
                        (first, 4, take, 1),
                        (first + gap / 1000, velocity, (take + 3) % 10, volume),
                    ],
                )
        for bpm in (87, 112, 137, 162):
            beat = 60 / bpm
            for name, pattern, grid in (
                ("groove", "40413040", (0, 0.25, 1, 1.75, 2, 2.25, 3, 3.75)),
                ("roll", "3412031424", np.arange(10) / 12),
            ):
                notes = []
                for v, b in zip(pattern, grid, strict=True):
                    t = 0.16 + b * beat + rng.uniform(-0.003, 0.003)
                    notes.append(
                        (
                            t,
                            int(v),
                            int(rng.integers(10)),
                            (0.25, 0.43, 0.62, 0.8, 1)[int(v)],
                        )
                    )
                yield name, notes


def clips(bank, drum):
    for kind, notes in phrases():
        n = round(notes[-1][0] * RATE) + max(
            len(bank[drum, v, i]) for _, v, i, _ in notes
        )
        x = np.zeros((n, 4))
        labels = [[] for _ in MIC]
        for t, v, i, gain in notes:
            start = round(t * RATE)
            raw = bank[drum, v, i]
            x[start : start + len(raw)] += raw * gain
            edges = np.argmax(abs(raw) >= 0.10 * abs(raw).max(axis=0), axis=0)
            for label, edge in zip(labels, edges, strict=True):
                label.append((start + int(edge), v <= 1 and len(notes) > 1))
        yield kind, labels, np.rint(x * (28000 / abs(x).max())).astype("<i2")


def methods(folder, x, options):
    groups, paths = {}, {}
    for i, tag in enumerate(MIC):
        path = folder / f"{tag}.wav"
        wavfile.write(path, RATE, x[:, i])
        obs = onset_events(path, "snare")
        if tag != "oh":
            groups[tag] = obs
            paths[tag] = path
        yield tag, i, [e.sample for e in select(obs, "normal")]
    linked = [e for tag, e in fuse(groups, paths, RATE) if tag != "bottom1"]
    for purpose in ("normal", "edit"):
        yield "linked/" + purpose, 0, [e.sample for e in select(linked, purpose)]
    if options.reabeat or options.mkslicer:
        # Compare the first top mic at identical PCM16 samples for all methods.
        matched = reabeat.mono(x[:, 0].astype(float) / 32768, RATE)
        same = np.clip(np.rint(32768 * matched), -32768, 32767).astype("<i2")
        common = same.astype(float) / 32768
        path = folder / "common.wav"
        wavfile.write(path, reabeat.RATE, same)
        found = select(onset_events(path, "snare"), "normal")
        yield "common", 0, [2 * e.sample for e in found]
        if options.reabeat:
            pts = reabeat.detect(options.reabeat, common, reabeat.RATE)
            yield "reabeat", 0, [round(t * RATE) for t in pts]
        if options.mkslicer:
            pts = mkslicer.detect(options.mkslicer, common, reabeat.RATE)
            yield "mkslicer", 0, [round(t * RATE) for t in pts]


def run(options):
    bank = library(options.root)
    dig = hashlib.sha256()
    results = defaultdict(lambda: defaultdict(Counter))
    with tempfile.TemporaryDirectory() as tmp:
        for kind, labels, x in clips(bank, options.drum):
            dig.update(x.tobytes())
            dig.update(json.dumps([kind, labels]).encode())
            for method, idx, pred in methods(Path(tmp), x, options):
                for tol in (2, 5, 10, 20):
                    values = score(labels[idx], pred, tol)
                    for group in ("all", kind):
                        results[method + "/" + group][tol].update(values)
    for rows in results.values():
        for v in rows.values():
            v["f1"] = 2 * v["matched"] / (v["predicted"] + v["targets"])
    return {"drum": options.drum, "sha256": dig.hexdigest(), "scores": results}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--drum", choices=(0, 1), type=int, required=True)
    cli.add_argument("--reabeat", type=Path)
    cli.add_argument("--mkslicer", type=Path)
    print(json.dumps(run(cli.parse_args()), indent=2))
