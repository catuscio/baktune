"""Paired timing study on AG-PT-set. User-supplied local data only, never download."""

import argparse
import csv
import hashlib
import io
import json
from collections import defaultdict
from contextlib import nullcontext
from pathlib import Path
from zipfile import ZipFile

import mkslicer
import reabeat

from evaluate_onsets import metrics, pair
from performance_analysis import _measure
from studio import audio_io

TECHNIQUES = {4: "harmonic", 5: "muted", 6: "bridge", 7: "soundhole"}
DEV = {0, 2, 4}
TEST = {1, 3, 8, 10}
# This release's ZIP member has a valid CRC but 8,148,702 bytes. The
# manifest specifies 7,603,110 bytes and a different SHA-256. Quarantine
# this recording before measuring any method, regardless of local layout.
MISMATCH = "acoustic_guitar_pitched_allstring1_soundholepick_mf_MicRos_20230202.wav"


def sample(root, *, remaining=False):
    with (root / "files.csv").open() as f:
        files = {r["filename"]: r for r in csv.DictReader(f)}
    rows = defaultdict(list)
    with (root / "note_labels.csv").open() as f:
        for row in csv.DictReader(f):
            tid = int(row["expressive_technique_id"])
            if tid in TECHNIQUES:
                rows[row["audio_file_path"]].append(row)
    eligible = defaultdict(list)
    guitars = defaultdict(set)
    for name, events in rows.items():
        pid = int(files[name]["player_id"])
        if pid not in DEV | TEST:
            raise ValueError("Unexpected AG-PT-set metadata version")
        guitars[pid in DEV].add(files[name]["guitar_id"])
        (technique,) = {int(e["expressive_technique_id"]) for e in events}
        eligible[pid, technique].append(name)
    assert len(eligible) == 28 and guitars[True].isdisjoint(guitars[False])
    for (pid, technique), names in sorted(eligible.items()):
        ordered = sorted(
            names, key=lambda n: hashlib.sha256(("bak20261219-" + n).encode()).digest()
        )
        for name in ordered[1:] if remaining else ordered[:1]:
            f = files[name]
            rate = int(f["sample_rate"])
            truth = sorted(int(e["onset_label_samples"]) / rate for e in rows[name])
            yield pid, TECHNIQUES[technique], name, rate, f["sha256"], truth


def measured(wav, rate):
    # The collection has no common reference tempo. Fix this before scoring.
    points, _, _ = _measure(io.BytesIO(wav), 100, None, "guitar", "picked")
    return [p / rate for p in points]


def recordings(root, split, audio_zip=None):
    players = DEV if split.startswith("dev") else TEST
    remaining = split.endswith("-rest")
    with ZipFile(audio_zip) if audio_zip else nullcontext() as archive:
        for pid, kind, name, rate, digest, truth in sample(root, remaining=remaining):
            if pid not in players:
                continue
            if name == MISMATCH and split == "test-rest":
                continue
            if Path(name).name != name:
                raise ValueError("Expected a recording basename")
            body = (
                archive.read("audio/" + name)
                if archive is not None
                else (root / "stems" / name).read_bytes()
            )
            if hashlib.sha256(body).hexdigest() != digest:
                raise ValueError("AG-PT-set hash mismatch")
            yield pid, kind, body, rate, digest, truth


def run(args):
    results = defaultdict(list)
    pairs = []
    counts = defaultdict(list)
    for pid, kind, body, rate, digest, truth in recordings(
        args.root, args.split, args.audio_zip
    ):
        x, sr = audio_io.read(io.BytesIO(body), always_2d=True)
        assert (
            rate == sr and x.shape[1] == 1 and 0 <= truth[0] <= truth[-1] < len(x) / sr
        )
        buf = io.BytesIO()
        audio_io.write(buf, reabeat.mono(x[:, 0], rate), reabeat.RATE, subtype="PCM_24")
        common = buf.getvalue()
        predictions = {
            "native": measured(body, rate),
            "common": measured(common, reabeat.RATE),
        }
        if args.reabeat or args.mkslicer:
            matched, sr = audio_io.read(io.BytesIO(common), always_2d=True)
            if args.reabeat:
                predictions["reabeat"] = reabeat.detect(args.reabeat, matched[:, 0], sr)
            if args.mkslicer:
                predictions["mkslicer"] = mkslicer.detect(
                    args.mkslicer, matched[:, 0], sr
                )
                predictions["mk-fixed"] = mkslicer.detect(
                    args.mkslicer, matched[:, 0], sr, fixed=True
                )
                predictions["mk-native"] = mkslicer.detect(args.mkslicer, x[:, 0], rate)
                predictions["mk-fixed-native"] = mkslicer.detect(
                    args.mkslicer, x[:, 0], rate, fixed=True
                )
        for method, times in predictions.items():
            if args.split.endswith("-rest"):
                counts[method].append(
                    [
                        pid,
                        kind,
                        len(truth),
                        len(times),
                        len(pair(truth, sorted(times), 5)),
                    ]
                )
            for group in ["all", kind, f"player{pid}"]:
                results[method, group].append((truth, sorted(times)))
        pairs.append((digest, hashlib.sha256(common).hexdigest()))
    expected = {"dev": 12, "test": 16, "dev-rest": 197, "test-rest": 319}
    if len(pairs) != expected[args.split]:
        raise ValueError("Incomplete AG-PT-set split")
    return {
        "split": args.split,
        **({"excluded": [MISMATCH]} if args.split == "test-rest" else {}),
        "files": pairs,
        **({"counts_5ms": counts} if counts else {}),
        "scores": {
            f"{method}/{group}": {ms: metrics(rows, ms) for ms in (2, 5, 10, 30)}
            for (method, group), rows in results.items()
        },
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument(
        "--split", choices=("dev", "test", "dev-rest", "test-rest"), required=True
    )
    cli.add_argument(
        "--audio-zip", type=Path, help="Optional inner ZIP containing audio/*.wav"
    )
    cli.add_argument("--reabeat", type=Path)
    cli.add_argument("--mkslicer", type=Path)
    print(json.dumps(run(cli.parse_args()), indent=2, allow_nan=False))
