"""Paired timing study on AG-PT-set. User-supplied local data only, never download."""

import argparse
import csv
import hashlib
import io
import json
from collections import defaultdict
from pathlib import Path

import mkslicer
import reabeat

from evaluate_onsets import metrics
from performance_analysis import _measure
from studio import audio_io

TECHNIQUES = {4: "harmonic", 5: "muted", 6: "bridge", 7: "soundhole"}
DEV = {0, 2, 4}
TEST = {1, 3, 8, 10}


def sample(root):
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
        name = min(
            names, key=lambda n: hashlib.sha256(("bak20261219-" + n).encode()).digest()
        )
        f = files[name]
        rate = int(f["sample_rate"])
        truth = sorted(int(e["onset_label_samples"]) / rate for e in rows[name])
        yield pid, TECHNIQUES[technique], name, rate, f["sha256"], truth


def measured(wav, rate):
    # The collection has no common reference tempo. Fix this before scoring.
    points, _, _ = _measure(io.BytesIO(wav), 100, None, "guitar", "picked")
    return [p / rate for p in points]


def run(args):
    results = defaultdict(list)
    pairs = []
    for pid, kind, name, rate, digest, truth in sample(args.root):
        if pid not in (DEV if args.split == "dev" else TEST):
            continue
        body = (args.root / "stems" / name).read_bytes()
        if hashlib.sha256(body).hexdigest() != digest:
            raise ValueError("AG-PT-set hash mismatch")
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
            for group in ["all", kind, f"player{pid}"]:
                results[method, group].append((truth, sorted(times)))
        pairs.append((digest, hashlib.sha256(common).hexdigest()))
    return {
        "split": args.split,
        "files": pairs,
        "scores": {
            f"{method}/{group}": {ms: metrics(rows, ms) for ms in (2, 5, 10, 30)}
            for (method, group), rows in results.items()
        },
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--split", choices=("dev", "test"), required=True)
    cli.add_argument("--reabeat", type=Path)
    cli.add_argument("--mkslicer", type=Path)
    print(json.dumps(run(cli.parse_args()), indent=2, allow_nan=False))
