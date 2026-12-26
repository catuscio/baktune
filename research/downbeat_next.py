"""Known-pulse advice and the full model-free tempo path. No grid writes."""

import argparse
import csv
import hashlib
import io
import tempfile
from collections import Counter
from importlib import import_module
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from groove_transfer import DIGEST
from pulse_next import guitarset, idmt
from real_model_validation import labels

from analyze import events
from core.downbeat import advise
from studio import audio_io
from tempo_estimate import estimate
from track_index import TrackIndex

RATE = 24000


def schedules(path):
    midi = import_module("mido")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise ValueError("Expected Groove MIDI v1.0.0")
    with ZipFile(path) as archive:
        for row in csv.DictReader(
            io.StringIO(archive.read("groove/info.csv").decode())
        ):
            if row["beat_type"] != "beat" or row["time_signature"] not in (
                "4-4",
                "3-4",
            ):
                continue
            seq = midi.MidiFile(
                file=io.BytesIO(archive.read("groove/" + row["midi_filename"]))
            )
            t = 0
            kick = []
            snare = []
            for event in seq:
                t += event.time
                if t > 16:
                    break
                if (
                    event.type == "note_on"
                    and event.velocity
                    and event.note in (36, 37, 38, 40)
                ):
                    (kick if event.note == 36 else snare).append(
                        (t, event.velocity / 127)
                    )
            yield (
                row["split"],
                int(row["time_signature"][0]),
                int(row["bpm"]),
                kick,
                snare,
            )


def grade(c, label, cue, meter, bpm, times):
    if cue is not None:
        ok = (
            cue["period_beats"] == meter
            and min(abs(t - cue["accent_seconds"]) for t in times) <= 0.070
        )
        c[label + ("_hit" if ok else "_miss")] += 1


def instrument(hits, hz):
    wave = np.zeros(17 * RATE)
    t = np.arange(RATE // 10) / RATE
    note = np.sin(2 * np.pi * hz * t) * np.exp(-40 * t)
    for at, v in hits:
        i = round(at * RATE)
        wave[i : i + len(t)] += v * note
    return wave


def drum_audio(root, c, meter, bpm, kick, snare, times):
    parts = []
    for role, hits, hz in (("kick", kick, 100), ("snare", snare, 980)):
        path = root / (role + ".wav")
        audio_io.write(path, instrument(hits, hz), RATE, subtype="FLOAT")
        parts.append(
            events(path, role, window=(RATE // 2, 33 * RATE // 2), purpose="tempo")
        )
    k, s = parts
    grade(c, "audio_known", advise([k], (bpm,), kits=[(k, s)]), meter, bpm, times)
    result = estimate(TrackIndex(root))
    c["tempo_" + result.summary()["status"]] += 1
    if result.bpm:
        c["single_hit" if abs(result.bpm - bpm) <= 0.03 * bpm else "single_miss"] += 1
    grade(c, "audio_joint", result.downbeat, meter, bpm, times)


def groove(path):
    rng = np.random.default_rng(56197)
    groups = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        for split, meter, bpm, kick, snare in schedules(path):
            c = groups.setdefault(split, Counter())
            c["takes"] += 1
            c[f"meter_{meter}"] += 1
            shift = rng.uniform(0.12, 0.82)
            k = [(t + shift, w) for t, w in kick]
            s = [(t + shift, w) for t, w in snare]
            times = np.arange(shift, 18, meter * 60 / bpm)
            grade(c, "base", advise([k], (bpm,)), meter, bpm, times)
            grade(c, "role", advise([k], (bpm,), kits=[(k, s)]), meter, bpm, times)
            if advise([k], (bpm, bpm / 2), kits=[(k, s)]):
                raise AssertionError("Ambiguous hint")
            if split == "test":
                drum_audio(root, c, meter, bpm, k, s, times)
    for split, c in groups.items():
        print(split, dict(c))


def guitars(folder, annotations, paths, idmt_root):
    def check(c, bpm, wav, times):
        c["n"] += 1
        path = folder / "guitar.wav"
        path.write_bytes(wav)
        info = audio_io.info(path)
        width = min(16, info.duration)
        n = min(3, int(info.duration // width))
        passages = []
        for i in range(n):
            start = (i + 0.5) * info.duration / n - width / 2
            passages.append(
                events(
                    path,
                    "guitar",
                    window=(
                        round(start * info.samplerate),
                        round((start + width) * info.samplerate),
                    ),
                    purpose="tempo",
                )
            )
        result = estimate(TrackIndex(folder))
        if result.bpm:
            c[
                "single_hit" if abs(result.bpm - bpm) <= 0.03 * bpm else "single_miss"
            ] += 1
        known = advise(passages, (bpm,))
        if times is None:
            c["known_cue"] += int(bool(known))
            c["joint_cue"] += int(bool(result.downbeat))
            return
        grade(c, "known", known, 4, bpm, times)
        grade(c, "joint", result.downbeat, 4, bpm, times)

    if paths:
        c = Counter()
        with ZipFile(annotations) as ann:
            for batch, path in enumerate(paths):
                with ZipFile(path) as z:
                    names = z.namelist()
                    start = 60 * batch if len(names) > 60 else 0
                    for name, (_, bpm, wav) in zip(
                        names[start : start + 60],
                        guitarset(path, batch == 1, test=batch == 2),
                        strict=True,
                    ):
                        truth = labels(ann, name.removesuffix("_mic.wav"))
                        check(c, bpm, wav, truth["downbeats"])
        print("guitarset", dict(c))
    if idmt_root:
        c = Counter()
        for _, bpm, wav in idmt(idmt_root):
            check(c, bpm, wav, None)
        print("idmt", dict(c))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gmd", type=Path)
    parser.add_argument("--annotations", type=Path)
    parser.add_argument("--guitarset", type=Path, nargs=3)
    parser.add_argument("--idmt", type=Path)
    args = parser.parse_args()
    with (
        patch("tempo_estimate.runtime.beats", return_value=None),
        tempfile.TemporaryDirectory() as tmp,
    ):
        if args.gmd:
            groove(args.gmd)
        guitars(Path(tmp).resolve(), args.annotations, args.guitarset, args.idmt)
