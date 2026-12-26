"""Paired native-rate microphone onset benchmark. No model use, tuning or retiming."""

import argparse
import hashlib
import io
import json
from importlib import import_module
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from bass_reference import estimate
from precise_guitar import recordings
from real_model_validation import labels

from evaluate_onsets import pair
from performance_analysis import _measure

sf = import_module("soundfile")

ISSUES = {"04_BN3-154-E_comp", "04_Jazz1-200-B_comp"}
TOLS = (2, 5, 10, 30, 50)
ARCHIVES = {
    "audio": "370aa16d0d23fbaa538ffcf131a6c54523d02901716f0c06781a987ffbc63676",
    "validation": "db03b5129bb8b4dda66c5d0e8e4d12e74d55a88b3abb20cb7603694ab00ba60c",
    "test": "0d72e307eed9025f40dbad7b2d5f2dd00684ff9d38ffb8f687ccbdb31fccc391",
    "confirm": "719086decc27f952cdf0b8c749555e889763900caa10181f3e98196939a98e07",
    "next-a": "7753617d8369dae44ffd24702af38cba392c20defaa0457f44dcef2c8b6dadab",
    "next-b": "c1f8a8c447eb6c70600d12e911f045ba052b999cd9b4f1d31ee9c452501bffc8",
}


def evaluate(name, player, style, wav, bpm, truth):
    x, rate = sf.read(io.BytesIO(wav), dtype="float32", always_2d=True)
    if x.shape[1] != 1:
        raise ValueError("Expected mono recording")
    primary = _measure(io.BytesIO(wav), bpm, None, "guitar", style)[0]
    results = {}
    for method, pred in {
        "BakTune": np.array(primary) / rate,
        **dict(estimate(x[:, 0], rate)),
    }.items():
        errors = [pair(truth, pred, t) for t in TOLS]
        results[method] = [len(truth), len(pred), *[len(e) for e in errors], errors[-1]]
    return {"name": name, "player": player, "style": style, "results": results}


def guitars(args):
    with args.annotations.open("rb") as f:
        if (
            hashlib.file_digest(f, "md5").hexdigest()
            != "b39b78e63d3446f2e54ddb7a54df9b10"
        ):
            raise ValueError("Expected GuitarSet 1.1.0 annotations")
    seen = set()
    with ZipFile(args.annotations) as ann:
        for split in ARCHIVES:
            digest = hashlib.sha256()
            with ZipFile(args.guitarset / (split + ".zip")) as z:
                if len(z.infolist()) != 60:
                    raise ValueError("Expected 60 files per ZIP")
                for f in z.infolist():
                    wav = z.read(f)
                    digest.update(f.filename.encode() + b"\0" + wav)
                    key = f.filename.removesuffix("_mic.wav")
                    if key in seen:
                        raise ValueError("Repeated performance")
                    seen.add(key)
                    truth = labels(ann, key)
                    style = "strum" if key.endswith("_comp") else "picked"
                    yield evaluate(
                        key, int(key[:2]), style, wav, truth["bpm"], truth["notes"]
                    )
            if digest.hexdigest() != ARCHIVES[split]:
                raise ValueError(f"Unexpected GuitarSet shard {split}")
            print(split, digest.hexdigest(), flush=True)
    if len(seen) != 360 or not seen >= ISSUES:
        raise ValueError("Incomplete GuitarSet")


def ag(args):
    split = "test-rest" if args.audio_zip else "test"
    for pid, _kind, body, rate, digest, truth in recordings(
        args.ag, split, args.audio_zip
    ):
        if sf.info(io.BytesIO(body)).samplerate != rate:
            raise ValueError("Sample rate mismatch")
        yield evaluate(digest, pid, "picked", body, 100, truth)


def summary(rows):
    players = sorted({r["player"] for r in rows})
    draws = np.random.default_rng(348691).integers(
        0, len(players), (4000, len(players))
    )
    report = {}
    base = None
    for method in ("BakTune", "aubio", "librosa"):
        counts = np.zeros((len(players), 2 + len(TOLS)), dtype=int)
        residual = []
        for row in rows:
            *values, errors = row["results"][method]
            counts[players.index(row["player"])] += values
            residual.extend(errors)
        n, p, *hits = counts.sum(axis=0)
        draws_sum = counts[draws].sum(axis=1)
        scores = 200 * draws_sum[:, 3] / (draws_sum[:, 0] + draws_sum[:, 1])
        if base is None:
            base = scores
        errors = np.asarray(residual, dtype=float)
        q = np.percentile(errors, [10, 50, 90]) if len(errors) else None
        report[method] = {
            "takes": len(rows),
            "players": len(players),
            "labels": int(n),
            "predicted": int(p),
            "hits": [int(v) for v in hits],
            "f1_percent": np.round(200 * np.asarray(hits) / (n + p), 3).tolist(),
            "precision_percent": np.round(100 * np.asarray(hits) / p, 3).tolist()
            if p
            else None,
            "recall_percent": np.round(100 * np.asarray(hits) / n, 3).tolist()
            if n
            else None,
            "error_ms_10_50_90": np.round(q, 3).tolist() if q is not None else None,
            "mean_ms": round(float(errors.mean()), 3) if len(errors) else None,
            "sd_ms": round(float(errors.std()), 3) if len(errors) else None,
            "delta5_pp": np.round(np.percentile(base - scores, [2.5, 97.5]), 3).tolist()
            if len(players) > 1
            else None,
        }
    return report


def summarize(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    names = {r["name"] for r in rows}
    if len(names) != len(rows) or len(rows) not in (16, 319, 360):
        raise ValueError("Expected one complete split")
    subsets = {"all": rows}
    if len(rows) == 360:
        if not names >= ISSUES:
            raise ValueError("Expected the two reported annotation cases")
        subsets.update(
            {
                style: [r for r in rows if r["style"] == style]
                for style in ("strum", "picked")
            }
        )
        subsets["without_two"] = [r for r in rows if r["name"] not in ISSUES]
        subsets["strum_without_two"] = [
            r for r in subsets["strum"] if r["name"] not in ISSUES
        ]
        for name in sorted(ISSUES):
            subsets[name] = [r for r in rows if r["name"] == name]
    print(
        json.dumps(
            {k: summary(v) for k, v in subsets.items()}, indent=2, allow_nan=False
        )
    )


def main(args):
    cases = guitars(args) if args.guitarset else ag(args)
    with args.output.open("x") as f:
        for row in cases:
            print(json.dumps(row, allow_nan=False), file=f, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--annotations", type=Path)
    cli.add_argument("--audio-zip", type=Path)
    cli.add_argument("--output", type=Path)
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--guitarset", type=Path)
    source.add_argument("--ag", type=Path)
    source.add_argument("--summarize", type=Path)
    opts = cli.parse_args()
    if opts.summarize:
        summarize(opts.summarize)
    elif not opts.output or (opts.guitarset and not opts.annotations):
        cli.error("Supply --output and, for GuitarSet, --annotations")
    else:
        main(opts)
