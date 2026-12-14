"""Score one-to-one onsets from local IDMT annotations without copying recordings."""

import argparse
import io
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np

from core.events import detect, landmarks
from studio import audio_io


def examples(root):
    with zipfile.ZipFile(root / "bass.zip") as archive:
        for key in sorted(archive.namelist()):
            if key.startswith("annotation/") and key.endswith(".xml"):
                tree = ET.fromstring(archive.read(key))
                notes = [
                    (
                        float(e.findtext("onsetSec", "")),
                        float(e.findtext("offsetSec", "")),
                    )
                    for e in tree.findall(".//event")
                ]
                audio = archive.read("audio/" + Path(key).stem + ".wav")
                yield "bass", audio_io.read(io.BytesIO(audio), always_2d=True), notes
    for wav in sorted(root.glob("*.wav")):
        notes = [
            (float(line.split()[0]), None)
            for line in wav.with_suffix(".txt").read_text().splitlines()
            if line.strip()
        ]
        yield "guitar", audio_io.read(wav, always_2d=True), notes


def score(root):
    results = {"bass": [], "guitar": []}
    for kind, (x, rate), notes in examples(root):
        events = detect(x, rate, 100, 16, "strum" if kind == "guitar" else "finger")
        rows = landmarks(x, rate, events, [], 0)
        errors = []
        releases = []
        i = 0
        for onset, offset in sorted(notes):
            while i < len(events) and events[i] / rate < onset - 0.03:
                i += 1
            if i < len(events) and abs(events[i] / rate - onset) <= 0.03:
                errors.append(abs(events[i] / rate - onset) * 1000)
                release = rows[i]["release"]
                if offset is not None and release is not None:
                    releases.append(abs(release / rate - offset) * 1000)
                i += 1
        results[kind].append((len(notes), len(events), errors, releases))
    for kind, items in results.items():
        if items:
            truth, pred, errors, releases = zip(*items, strict=True)
            hits = [v for row in errors for v in row]
            ends = [v for row in releases for v in row]
            print(
                kind,
                len(items),
                "files",
                sum(truth),
                "annotated",
                sum(pred),
                "detected",
                len(hits),
                "matches within 30 ms",
                "median absolute ms",
                np.median(hits) if hits else None,
                "releases",
                len(ends),
                np.median(ends) if ends else None,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    score(parser.parse_args().root)
