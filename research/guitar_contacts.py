"""Offline GuitarSet microphone transfer. No model installation or inference."""

import argparse
import hashlib
import io
import json
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

from real_model_validation import labels

from evaluate_onsets import metrics
from performance_analysis import _measure
from studio import audio_io


def evaluate(annotations, audio, offset):
    groups = defaultdict(list)
    inputs = hashlib.sha256()
    with annotations.open("rb") as stream:
        if (
            hashlib.file_digest(stream, "md5").hexdigest()
            != "b39b78e63d3446f2e54ddb7a54df9b10"
        ):
            raise ValueError("Expected GuitarSet 1.1.0 annotation.zip")
    with ZipFile(annotations) as ann, ZipFile(audio) as archive:
        members = archive.infolist()[offset : offset + 60]
        if len(members) != 60:
            raise ValueError("Expected 60 microphone recordings in ZIP order")
        for item in members:
            data = archive.read(item)
            inputs.update(item.filename.encode() + b"\0" + data)
            name = item.filename.removesuffix("_mic.wav")
            truth = labels(ann, name)
            style = "strum" if name.endswith("_comp") else "picked"
            rate = audio_io.info(io.BytesIO(data)).samplerate
            points, _, _ = _measure(
                io.BytesIO(data), truth["bpm"], None, "guitar", style
            )
            groups[style].append((truth["notes"], [t / rate for t in points]))
    print(inputs.hexdigest())
    for style, cases in sorted(groups.items()):
        print(style, len(cases), sum(len(t) for t, _ in cases))
        print(
            json.dumps(
                {t: metrics(cases, t) for t in (2, 5, 10, 30, 50)}, allow_nan=False
            )
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("annotations", type=Path)
    cli.add_argument("audio", type=Path)
    cli.add_argument(
        "--offset", type=int, choices=(0, 60, 120, 180, 240, 300), default=0
    )
    args = cli.parse_args()
    evaluate(args.annotations, args.audio, args.offset)
