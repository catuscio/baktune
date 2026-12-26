"""Paired, offline bass pack check with local verified weights and public stems."""

import argparse
import hashlib
import io
import json
from collections import Counter
from importlib import import_module
from pathlib import Path
from time import process_time

import numpy as np
from bass_change import add_inputs
from bass_change_nn import inputs
from bass_refine import stream

from core.alignment import align
from evaluate_onsets import pair
from models import bass_pitch
from performance_analysis import _measure, _measurements
from studio import audio_io


def session(path):
    if (
        hashlib.sha256(path.read_bytes()).hexdigest()
        != "2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec"
    ):
        raise ValueError("Expected Spotify Basic Pitch v0.4.0 ONNX")
    ort = import_module("onnxruntime")
    ort.disable_telemetry_events()
    opt = ort.SessionOptions()
    opt.intra_op_num_threads = opt.inter_op_num_threads = 1
    return ort.InferenceSession(str(path), opt, providers=["CPUExecutionProvider"])


def evaluate(model, path, t):
    if isinstance(path, io.BytesIO):
        path.seek(0)
    start = process_time()
    data = _measure(path, 100, None, "bass", "finger")
    dsp = process_time() - start
    if isinstance(path, io.BytesIO):
        path.seek(0)
    p = data[0]
    original = list(p)
    start = process_time()
    candidates = []
    with audio_io.reader(path) as stream:
        n, r = len(stream), stream.samplerate
        for first in range(0, n, 56 * r):
            last = min(n, first + 56 * r)
            a = max(0, first - r)
            stream.seek(a)
            x = stream.read(min(n, last + r) - a, dtype="float32", always_2d=True)
            mono = x[:, int(np.argmax(np.sum(x * x, axis=0)))]
            marks = bass_pitch.analyze(model, mono, r)
            candidates.extend(a + j for j in marks if first <= a + j < last)
    report = bass_pitch.evidence(p, candidates, r)
    cpu = process_time() - start
    extra = report["review_samples"]
    assert original == p and report["review_only"]
    rows, _ = _measurements(
        data, [], "bass", r, n, 100, None, n, start=0, style="finger"
    )
    selected = align(p, candidates, round(0.035 * r))
    supported = {q for q, s in zip(p, selected, strict=True) if s is not None}
    assert len(supported) == report["corroborated"]
    assert all(0 <= i < n and all(abs(i - k) > 0.09 * r for k in p) for i in extra)
    out = {
        "labels": len(t),
        "dsp_cpu": dsp,
        "pack_cpu": cpu,
        "model": len(candidates),
        "unlisted": report["review_count"] - len(extra),
    }
    edit = [v["sample"] for v in rows if v["editable"]]
    for name, pts in [
        ("dsp", p),
        ("edit", edit),
        ("support", sorted(supported)),
        ("supported_edit", [i for i in edit if i in supported]),
        ("review", extra),
        ("union", sorted([*p, *extra])),
    ]:
        out[name] = len(pts)
        for ms in [5, 10, 20, 30, 50]:
            out[name + str(ms)] = len(pair(t, np.asarray(pts) / r, ms))
    return out


def samples(args):
    if args.fashion:
        from bass_attack import fashion

        for rr in (2, 3):
            yield from fashion(args.fashion, rr)
    elif args.synthetic:
        yield from stream(args)
    else:
        yield from inputs(args)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    add_inputs(cli)
    controls = cli.add_mutually_exclusive_group()
    controls.add_argument("--synthetic", action="store_true")
    controls.add_argument("--fashion", type=Path)
    for key in ("urmp", "cello", "model", "yr"):
        cli.add_argument("--" + key, type=Path)
    cli.add_argument("--report", type=Path, nargs="+")
    a = cli.parse_args()
    if a.report:
        groups = {}
        for path in a.report:
            for line in path.read_text().splitlines():
                g, k, result = json.loads(line)
                for name in (g, "filo48") if g in ("filo", "final") else (g,):
                    groups.setdefault(name, Counter()).update(result)
        print(json.dumps(groups, indent=2))
    else:
        if not a.model:
            cli.error("Supply verified local --model")
        model = session(a.model)
        counts = Counter()
        for g, k, path, t in samples(a):
            if a.synthetic:
                counts[k] += 1
                if counts[k] % 8 != 1:
                    continue
            print(json.dumps([g, k, evaluate(model, path, t)]), flush=True)
