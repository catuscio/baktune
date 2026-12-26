"""Offline research only. Compare Spotify Basic Pitch default notes to bass markers."""

import argparse
import contextlib
import hashlib
import io
import json
import sys
import tempfile
from collections import defaultdict
from importlib import import_module
from importlib.metadata import distribution
from pathlib import Path
from time import process_time
from typing import Any
from unittest.mock import patch

import numpy as np
from bass_change import FINAL, add_inputs, sources

from evaluate_onsets import pair
from models.basic_pitch import analyze
from performance_analysis import _measure
from studio import audio_io


def inputs(args):
    for k, wav, t in sources(args):
        group = "idmt" if k == "idmt" else "final" if k in FINAL else "filo"
        yield group, k, wav, t
    if args.urmp:
        # Tracks 38 and 39 share the same performance and onset annotations.
        for suffix in ("4_db_35_Rondeau", "5_db_38_Jerusalem"):
            notes = np.loadtxt(args.urmp / f"Notes_{suffix}.txt")
            yield (
                "urmp",
                suffix,
                args.urmp / f"AuSep_{suffix}.wav",
                notes[:, 0].tolist(),
            )

    if args.cello:
        for suffix in (
            "2_vc_01_Jupiter",
            "2_vc_11_Maria",
            "3_vc_12_Spring",
            "3_vc_19_Pavane",
            "4_vc_24_Pirates",
            "4_vc_26_King",
            "4_vc_32_Fugue",
            "5_vc_44_K515",
        ):
            notes = np.loadtxt(args.cello / f"Notes_{suffix}.txt")
            yield (
                "cello",
                suffix,
                args.cello / f"AuSep_{suffix}.wav",
                notes[:, 0].tolist(),
            )


def run(args):
    ort: Any = import_module("onnxruntime")
    ort.disable_telemetry_events()
    wheel = distribution("basic-pitch")
    model = Path(
        str(wheel.locate_file("basic_pitch/saved_models/icassp_2022/nmp.onnx"))
    )
    if (
        wheel.version != "0.4.0"
        or hashlib.sha256(model.read_bytes()).hexdigest()
        != "2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec"
    ):
        raise ValueError("Expected Spotify Basic Pitch 0.4.0")
    # This repository also has a research/basic_pitch.py. Resolve Spotify's
    # package from the verified wheel before any research modules of that name.
    with patch.object(sys, "path", [str(wheel.locate_file("")), *sys.path]):
        bp = import_module("basic_pitch.inference")
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    session = ort.InferenceSession(
        str(model), options, providers=["CPUExecutionProvider"]
    )
    with patch.object(ort, "InferenceSession", return_value=session):
        loaded = bp.Model(model)
    with tempfile.TemporaryDirectory(dir=args.temp) as root:
        for group, k, wav, truth in inputs(args):
            path = wav
            if isinstance(wav, io.BytesIO):
                path = Path(root) / "idmt.wav"
                path.write_bytes(wav.getvalue())
            times = []
            start = process_time()
            with contextlib.redirect_stdout(io.StringIO()):
                _, _, notes = bp.predict(path, loaded)
            times.append(process_time() - start)
            start = process_time()
            x, r = audio_io.read(path, always_2d=True)
            support = analyze(session, x.mean(axis=1), r)
            times.append(process_time() - start)
            start = process_time()
            pos, _, _ = _measure(path, 100, None, "bass", "finger")
            times.append(process_time() - start)
            print(
                json.dumps(
                    [
                        group,
                        k,
                        truth,
                        sorted(float(n[0]) for n in notes),
                        [p / r for p in support],
                        [p / r for p in pos],
                        times,
                    ]
                ),
                flush=True,
            )


def report(paths):
    groups = defaultdict(list)
    for path in paths:
        for line in path.read_text().splitlines():
            group, _, truth, *data = json.loads(line)
            for label, pred, cpu in zip(
                ("bp", "support", "bass"), data[:-1], data[-1], strict=True
            ):
                row = [
                    len(truth),
                    len(pred),
                    *[len(pair(truth, pred, t)) for t in (5, 10, 20, 30, 50)],
                    cpu,
                ]
                groups[group, label].append(row)
                if group in ("filo", "final"):
                    groups["filo48", label].append(row)
    for key, rows in groups.items():
        s = np.sum(rows, axis=0)
        print(
            key,
            len(rows),
            s[:-1].astype(int),
            (200 * s[2:-1] / (s[0] + s[1])).round(3),
            round(s[-1], 2),
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    add_inputs(cli)
    cli.add_argument("--urmp", type=Path)
    cli.add_argument("--cello", type=Path)
    cli.add_argument("--temp", type=Path)
    cli.add_argument("--report", type=Path, nargs="+")
    a = cli.parse_args()
    if a.report:
        report(a.report)
    else:
        run(a)
