"""Research-only, one pack per process, no network. See beat_decode.md."""

import argparse
import csv
import hashlib
import io
import json
import os
import tempfile
from itertools import islice
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np


def guitar(path, annotations, batch):
    from pulse_next import guitarset
    from real_model_validation import labels

    with annotations.open("rb") as stream:
        if (
            hashlib.file_digest(stream, "md5").hexdigest()
            != "b39b78e63d3446f2e54ddb7a54df9b10"
        ):
            raise ValueError("Expected official GuitarSet labels")
    with ZipFile(annotations) as ann, ZipFile(path) as z:
        start = 0 if len(z.filelist) == 60 else batch * 60
        for m, (_, _, raw) in zip(
            z.filelist[start : start + 60], guitarset(path, batch=batch), strict=True
        ):
            yield raw, labels(ann, m.filename.removesuffix("_mic.wav"))


def drums(path, annotations):
    from groove_transfer import DIGEST

    with annotations.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise ValueError("Expected GMD 1.0 MIDI ZIP")
    with ZipFile(annotations) as a, ZipFile(path) as z:
        records = csv.DictReader(a.read("groove/info.csv").decode().splitlines())
        counts = {}
        members = []
        for row in sorted(records, key=lambda r: r["split"] == "train"):
            if (
                not row["audio_filename"]
                or row["beat_type"] != "beat"
                or row["time_signature"] != "4-4"
                or "eval" in row["session"]
            ):
                continue
            if (
                not 14 <= float(row["duration"]) <= 40
                or counts.get(row["drummer"], 0) >= 5
            ):
                continue
            counts[row["drummer"]] = counts.get(row["drummer"], 0) + 1
            members.append(
                (z.getinfo("groove/" + row["audio_filename"]), int(row["bpm"]))
            )
        manifest = "".join(f"{m.filename} {m.CRC:08x}\n" for m, _ in members)
        if (
            hashlib.sha256(manifest.encode()).hexdigest()
            != "6c7bab31809475a767f061457d92531fcc9b370c1472c6f43548c11eb9eb6888"
        ):
            raise ValueError("Unexpected audio subset")
        for m, bpm in members:
            grid = np.arange(0.0, 60.0, 60 / bpm)
            yield z.read(m), {"bpm": bpm, "beats": grid, "downbeats": grid[::4]}


def loops(path, annotations):
    from pulse_genres import LOOPS, samples

    with annotations.open("rb") as stream:
        if (
            hashlib.file_digest(stream, "md5").hexdigest()
            != "3920ee437802cf047a990b2968fa066c"
        ):
            raise ValueError("Unexpected Freesound annotations")
    labels = {str(i): set() for i in LOOPS}
    with ZipFile(annotations) as archive:
        for name in archive.namelist():
            if "/sound-" not in name or not name.endswith(".json"):
                continue
            code = name.split("-")[-1][:-5]
            if code not in labels:
                continue
            row = json.loads(archive.read(name))
            if (
                row.get("defined_tempo")
                and row.get("well_cut")
                and not row.get("discard")
                and not row.get("save_for_later")
                and row.get("bpm")
                and row.get("genres")
            ):
                labels[code].add(int(row["bpm"]))
    if any(labels[str(code)] != {bpm} for code, bpm in LOOPS.items()):
        raise ValueError("Unexpected loop tempo")

    for bpm, raw in samples(path, None):
        yield raw, {"bpm": bpm, "beats": [], "downbeats": []}


def run(home, args, *, ensemble=None):
    from model_inference import run as infer
    from models import beat_this, registry, runtime
    from studio import audio_io

    key = args.enable_local_pack
    if not registry.ROOT.resolve().is_relative_to(home) or registry.active():
        raise RuntimeError("Expected fresh isolated registry")
    for k in ("runtime", key):
        spec = registry.PACKS[k]
        f = args.packs / spec.filename
        with f.open("rb") as src:
            if (
                f.stat().st_size != spec.size
                or hashlib.file_digest(src, "sha256").hexdigest() != spec.digest
            ):
                raise ValueError("Invalid pack")
        registry.manage("import", k, f)
    registry.manage("enable", key)
    if registry.active() != {key: registry.PACKS[key].digest}:
        raise ValueError("Activation failed")

    def measure(session, _samples, _rate):
        if ensemble is not None:
            clips = ensemble
        elif args.drums:
            clips = drums(args.audio, args.annotations)
        elif args.loops:
            clips = loops(args.audio, args.annotations)
        else:
            clips = guitar(args.audio, args.annotations, args.batch)
        rows = []
        for raw, truth in islice(clips, args.limit):
            audio, sr = audio_io.read(io.BytesIO(raw), dtype="float32", always_2d=True)
            width = min(len(audio), sr * args.seconds)
            start = (len(audio) - width) // 2
            mono = runtime._mono(audio[start : start + width])
            if args.average_channels:
                mono = audio[start : start + width].mean(axis=1)
            if args.soxr:
                from importlib import import_module

                converted = import_module("soxr").resample(mono, sr, beat_this.RATE)
                spect = beat_this.logmel(converted, beat_this.RATE)
            else:
                spect = beat_this.logmel(mono, sr)
            if args.reflect and len(spect) < beat_this.STEP:
                gap = beat_this.STEP - len(spect)
                extended = np.pad(
                    spect, ((gap // 2, gap - gap // 2), (0, 0)), mode="reflect"
                )
                logits = beat_this.predict(session, extended)[
                    :, gap // 2 : gap // 2 + len(spect)
                ]
            else:
                logits = beat_this.predict(session, spect)
            labels = {
                name: [
                    t - start / sr
                    for t in truth[name]
                    if start / sr <= t < (start + width) / sr
                ]
                for name in ("beats", "downbeats")
            }
            rows.append(
                dict(
                    bpm=truth["bpm"],
                    **labels,
                    rate=sr,
                    duration=width / sr,
                    values=logits.tolist(),
                )
            )
            if len(rows) % 10 == 0:
                print(key, len(rows), flush=True)
        return rows

    with patch.object(beat_this, "analyze", measure):
        return infer(key, 22050, np.zeros(1, dtype="f"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packs", type=Path)
    parser.add_argument("annotations", type=Path)
    parser.add_argument("audio", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--reflect", action="store_true")
    parser.add_argument("--soxr", action="store_true")
    parser.add_argument("--average-channels", action="store_true")
    parser.add_argument("--loops", action="store_true")
    parser.add_argument("--drums", action="store_true")
    parser.add_argument("--batch", type=int, default=2, choices=range(6))
    parser.add_argument("--seconds", type=int, default=16, choices=(5, 8, 16, 30))
    parser.add_argument("--enable-local-pack", choices=("small", "full"), required=True)
    args = parser.parse_args()
    with (
        tempfile.TemporaryDirectory() as d,
        patch.dict(os.environ, HOME=str(Path(d).resolve())),
    ):
        data = run(Path(d).resolve(), args)
        with args.output.open("x") as f:
            json.dump(data, f, allow_nan=False)
