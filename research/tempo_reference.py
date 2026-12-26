"""Paired BPM and beat scoring on verified public GuitarSet ZIP batches."""

import argparse
import hashlib
import io
import json
import os
import tempfile
import wave
from collections import Counter, defaultdict
from importlib import import_module
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from real_model_validation import labels


def aubio_estimate(x, rate):
    aubio = import_module("aubio")
    detector = aubio.tempo("specdiff", 1024, 512, rate)
    padded = np.pad(x, (0, 512 - len(x) % 512))
    beats = [
        float(detector.get_last_s())
        for block in padded.reshape(-1, 512)
        if detector(block)[0]
    ]
    bpm = float(np.median(60 / np.diff(beats))) if len(beats) >= 2 else None
    return bpm, beats


def librosa_estimate(x, rate):
    librosa = import_module("librosa")
    bpm, times = librosa.beat.beat_track(y=x, sr=rate, units="time")
    return float(np.asarray(bpm).item()) or None, times.tolist()


def tally(row, tempos, target):
    row["n"] += 1
    row[f"size{len(tempos)}"] += 1
    for name, scales in [
        ("strict", (1,)),
        ("octave", (0.5, 1, 2)),
        ("ternary", (2 / 3, 1.5)),
    ]:
        if any(
            abs(t / (scale * target) - 1) <= 0.03000001
            for t in tempos
            for scale in scales
        ):
            row[name] += 1
            if name == "strict":
                row[f"hit{len(tempos)}"] += 1


def analyze(home, batch, path, annotations, engine):
    from pulse_next import guitarset

    from evaluate_onsets import pair
    from tempo_estimate import estimate
    from track_index import TrackIndex

    rows = defaultdict(Counter)
    choices = defaultdict(list)
    signatures = defaultdict(hashlib.sha256)
    with ZipFile(path) as audio:
        names = audio.namelist()
    start = 60 * batch if len(names) > 60 else 0
    clips = guitarset(path, batch == 1, test=batch == 2)
    scratch = home / "recording"
    scratch.mkdir(exist_ok=True)
    temp = scratch / "guitar.wav"
    for name, (_, _, wav) in zip(names[start : start + 60], clips, strict=True):
        truth = labels(annotations, name.removesuffix("_mic.wav"))
        with wave.open(io.BytesIO(wav)) as reader:
            rate = reader.getframerate()
            if (reader.getnchannels(), reader.getsampwidth(), rate) != (1, 2, 44100):
                raise ValueError("Expected signed 16-bit GuitarSet mono WAV")
            x = (
                np.frombuffer(
                    reader.readframes(reader.getnframes()), dtype="<i2"
                ).astype("float32")
                / 32768
            )
        length = min(len(x), 16 * rate)
        begin = (len(x) - length) // 2
        for span, a, b in [("center", begin, begin + length), ("whole", 0, len(x))]:
            if engine:
                if span == "whole":
                    temp.write_bytes(wav)
                else:
                    with wave.open(str(temp), "wb") as dst:
                        dst.setparams((1, 2, rate, 0, "NONE", "not compressed"))
                        dst.writeframes((x[a:b] * 32768).astype("<i2").tobytes())
                key = "dsp_" + span
                result = estimate(TrackIndex(scratch))
                choices[key].append((result.candidates, truth["bpm"]))
                tally(rows[key], result.candidates, truth["bpm"])
                signatures[key].update(repr(result.candidates).encode())
                continue
            targets = [t - a / rate for t in truth["beats"] if a / rate <= t < b / rate]
            for method, tracker in (
                ("aubio", aubio_estimate),
                ("librosa", librosa_estimate),
            ):
                bpm, times = tracker(x[a:b], rate)
                key = method + "_" + span
                choices[key].append(([] if bpm is None else [bpm], truth["bpm"]))
                tally(rows[key], [] if bpm is None else [bpm], truth["bpm"])
                signatures[key].update(repr((bpm, times)).encode())
                rows[key]["tp"] += len(pair(targets, times, 70))
                rows[key]["predicted"] += len(times)
                rows[key]["beats"] += len(targets)
    for span in ("center", "whole"):
        if engine:
            continue
        for (a, target), (b, _) in zip(
            choices["aubio_" + span], choices["librosa_" + span], strict=True
        ):
            consensus = a if a and b and abs(a[0] / b[0] - 1) <= 0.03 else []
            key = "agreement_" + span
            tally(rows[key], consensus, target)
            signatures[key].update(repr(consensus).encode())
    for key, row in rows.items():
        print(
            batch,
            key,
            signatures[key].hexdigest()[:12],
            json.dumps(row, sort_keys=True),
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("annotations", type=Path)
    parser.add_argument("microphones", nargs=3, type=Path)
    parser.add_argument("--engine", action="store_true")
    args = parser.parse_args()
    with args.annotations.open("rb") as stream:
        if (
            hashlib.file_digest(stream, "md5").hexdigest()
            != "b39b78e63d3446f2e54ddb7a54df9b10"
        ):
            raise ValueError("Expected GuitarSet annotations 1.1.0")
    with (
        tempfile.TemporaryDirectory() as tmp,
        patch.dict(os.environ, HOME=str(Path(tmp).resolve())),
        patch("tempo_estimate.runtime.beats", return_value=None),
        ZipFile(args.annotations) as ann,
    ):
        for i in (2, 0, 1):
            analyze(Path(tmp), i, args.microphones[i], ann, args.engine)
