"""Compare direct and stream-block landmarks on pre-existing annotated IDMT material.

The optional extra five guitar takes use matching annotation numbers. Verify
the track 5 timestamp annotation independently before passing --more.
No downloads or writes. Pass the desired source revision via PYTHONPATH.
"""

import argparse
import io
import zipfile
from collections import defaultdict
from pathlib import Path
from time import perf_counter
from xml.etree import ElementTree as ET

from core.events import detect
from evaluate_onsets import metrics
from performance_analysis import _measure
from studio import audio_io


def tracks(root, more):
    with zipfile.ZipFile(root / "bass.zip") as archive:
        for key in sorted(archive.namelist()):
            if key.startswith("annotation/") and key.endswith(".xml"):
                tree = ET.fromstring(archive.read(key))
                truth = [
                    float(e.findtext("onsetSec", "")) for e in tree.findall(".//event")
                ]
                wav = archive.read("audio/" + Path(key).stem + ".wav")
                yield "bass", "bass", 100, wav, truth
    for directory, label in ((root, "guitar"), (more, "extra")):
        if directory is None:
            continue
        for path in sorted(directory.glob("rock_*.wav")):
            (notes,) = root.glob(path.stem.rsplit("_", 1)[0] + "_*BPM.txt")
            truth = [
                float(row.split()[0])
                for row in notes.read_text().splitlines()
                if row.strip()
            ]
            yield (
                label,
                "guitar",
                int(path.stem.rsplit("_", 1)[1][:-3]),
                path.read_bytes(),
                truth,
            )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--more", type=Path)
    args = cli.parse_args()
    groups = defaultdict(list)
    elapsed = defaultdict(float)
    for label, instrument, bpm, wav, truth in tracks(args.root, args.more):
        style = "finger" if instrument == "bass" else "strum"
        x, rate = audio_io.read(io.BytesIO(wav), always_2d=True)
        start = perf_counter()
        direct = detect(x, rate, bpm, 16, style)
        middle = perf_counter()
        stream, _, _ = _measure(io.BytesIO(wav), bpm, None, instrument, style)
        end = perf_counter()
        for key, points, dt in (
            ("direct", direct, middle - start),
            ("stream", stream, end - middle),
        ):
            assert points == sorted(set(points)) and all(
                0 <= p < len(x) for p in points
            )
            groups[label, key].append((sorted(truth), [p / rate for p in points]))
            elapsed[label, key] += dt
    for group, rows in groups.items():
        scores = [metrics(rows, tolerance) for tolerance in (5, 10, 30)]
        print(
            *group,
            len(rows),
            sum(len(t) for t, _ in rows),
            *(round(s["f1"], 5) for s in scores),
            scores[0]["matches"],
            scores[0]["false_positives"],
            round(elapsed[group], 3),
        )
        if group[1] == "stream":
            print(
                "  matches/truth by take",
                " ".join(
                    f"{metrics([row], 5)['matches']}/{len(row[0])}" for row in rows
                ),
            )


if __name__ == "__main__":
    main()
