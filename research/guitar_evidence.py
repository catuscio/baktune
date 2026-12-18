"""Evaluate optional model corroboration without changing guitar landmarks."""

import argparse
import os
import sys
import tempfile
from collections import defaultdict
from importlib import import_module
from pathlib import Path

import numpy as np
from guitar_holdout import STYLES, cases, labelled
from scipy.stats import binomtest
from string_candidates import corroborate

from core.alignment import align
from core.events import detect_interval
from evaluate_onsets import metrics
from model_inference import unpack
from models import basic_pitch, registry


def observations(root):
    if root:
        for index, row in enumerate(labelled(root)):
            yield index, row
    # Group all variants and sample rates with the same generator seed.
    for i, row in enumerate(cases()):
        if row[1].endswith("+noise"):
            yield (i // (4 * len(STYLES))) % 4, row


def correct(truth, found, ms):
    """Match DSP candidates once before splitting by evidence."""
    hits = np.zeros(len(found), dtype=bool)
    i = 0
    for onset in truth:
        while i < len(found) and (onset - found[i]) * 1000 > ms + 1e-8:
            i += 1
        if i < len(found) and abs(onset - found[i]) * 1000 <= ms + 1e-8:
            hits[i] = True
            i += 1
    assert hits.sum() == metrics([(truth, found)], ms)["matches"]
    return hits


def ratio(n, d):
    return f"{n / d:.3f}" if d else "N/A"


def score(session, root):
    groups = defaultdict(lambda: defaultdict(lambda: np.zeros(5, dtype=int)))
    for idx, (_kind, label, _style, sr, truth, x) in observations(root):
        points = detect_interval(x, sr, 0.15, "strum", instrument="guitar")
        z = x[:, np.argmax(np.sum(x**2, axis=0))]
        model = basic_pitch.analyze(session, z.astype(np.float32), sr)
        dp = align(points, model, round(sr * 0.035))
        sets = {
            "dp35": {t for t, m in zip(points, dp, strict=True) if m is not None},
            "unique25": set(corroborate(points, model, sr)),
        }
        for ms in (5, 10, 30):
            tp = correct(truth, [p / sr for p in points], ms)
            for method, subset in sets.items():
                yes = np.array([t in subset for t in points], dtype=bool)
                groups[label, method, ms][idx] += [
                    len(truth),
                    len(points),
                    tp.sum(),
                    yes.sum(),
                    (tp & yes).sum(),
                ]
    for key, counts in groups.items():
        n, p, t, q, u = np.sum(list(counts.values()), axis=0)
        changes = [
            b / a - (y - b) / (x - a) for _, x, y, a, b in counts.values() if 0 < a < x
        ]
        signs = [v > 0 for v in changes if v != 0]
        prob = binomtest(sum(signs), len(signs)).pvalue if signs else None
        print(
            *key,
            f"truth {n} DSP={t}/{p} supported={u}/{q} unsupported={t - u}/{p - q}",
            f"coverage {ratio(q, p)} precision {ratio(t, p)} {ratio(u, q)} {ratio(t - u, p - q)}",
            f"F1 {2 * t / (p + n):.3f} {2 * u / (q + n):.3f}",
            "positive",
            sum(signs),
            len(signs),
            "p",
            prob,
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("packs", type=Path)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()

    def read(key):
        spec = registry.PACKS[key]
        return registry.verified(args.packs / spec.filename, spec)

    with tempfile.TemporaryDirectory() as d:
        unpack(read("runtime"), Path(d))
        os.environ["ORT_DISABLE_TELEMETRY"] = "1"
        sys.path.insert(0, d)
        ort = import_module("onnxruntime")
        assert ort.__file__ and Path(ort.__file__).resolve().is_relative_to(
            Path(d).resolve()
        )
        ort.disable_telemetry_events()
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 1
        opts.enable_cpu_mem_arena = opts.enable_mem_pattern = False
        session = ort.InferenceSession(
            read("guitar"), opts, providers=["CPUExecutionProvider"]
        )
        score(session, args.root)


if __name__ == "__main__":
    main()
