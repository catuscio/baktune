"""Verified local Basic Pitch transfer. No downloads or model settings. See guitar_pack.md."""

import argparse
import io
import os
import sys
import tempfile
from collections import defaultdict
from contextlib import contextmanager
from importlib import import_module
from math import gcd
from pathlib import Path

import numpy as np
from guitar_refine import cases
from scipy.signal import find_peaks, resample_poly
from strings_styles import guitar

from core.alignment import align
from evaluate_onsets import pair
from model_inference import unpack
from models import basic_pitch as bp
from models import registry
from performance_analysis import _measure
from studio import audio_io


@contextmanager
def net(packs):
    def read(key):
        spec = registry.PACKS[key]
        return registry.verified(packs / spec.filename, spec)

    with tempfile.TemporaryDirectory() as d:
        unpack(read("runtime"), Path(d))
        os.environ["ORT_DISABLE_TELEMETRY"] = "1"
        sys.path.insert(0, d)
        ort = import_module("onnxruntime")
        if not ort.__file__ or not Path(ort.__file__).resolve().is_relative_to(
            Path(d).resolve()
        ):
            raise ValueError("Wrong runtime")
        ort.disable_telemetry_events()
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 1
        opts.enable_cpu_mem_arena = opts.enable_mem_pattern = False
        yield ort.InferenceSession(
            read("guitar"), opts, providers=["CPUExecutionProvider"]
        )


def observations(args):
    yield from cases(args)
    if args.idmt:
        for i, (_, _, bpm, wav, _, truth) in enumerate(guitar(args.idmt), 1):
            yield "IDMT", "rock" + str(i), i, "picked", wav, bpm, truth


def peaks(model, x, rate, phase):
    """Alternate lattice for sensitivity only. Subtract the padding in model samples."""
    d = gcd(rate, bp.RATE)
    y = resample_poly(x, bp.RATE // d, rate // d)
    times, on, note = bp.matrices(model, np.pad(y, (phase, 0)), bp.RATE)
    scores = on.max(1)
    result = []
    for i in find_peaks(scores, height=0.3, distance=3)[0]:
        t = round((int(times[i]) - phase) * rate / bp.RATE)
        if not 0 <= t < len(x):
            continue
        pitch = int(on[i].argmax())
        sustain = False
        if 6 <= i < len(times) - 5:
            post = note[i + 1 : i + 6, pitch].mean()
            pre = note[i - 6 : i - 1, pitch].mean()
            sustain = bool(post >= 0.5 and post >= pre + 0.2)
        result.append([t, pitch, sustain, bool(scores[i] >= 0.5)])
    return result


def verify(model, x, rate, augment):
    """Same 56-second cores and one-second context as models.runtime."""
    obs = [[], []]
    for first in range(0, len(x), 56 * rate):
        a = max(0, first - rate)
        last = min(len(x), first + 56 * rate)
        z = x[a : last + rate]
        old = bp.analyze(model, z, rate)
        new = bp.evidence(model, z, rate)
        if old != new["onsets"] or not set(new["sustained"]) <= set(old):
            raise ValueError("Onsets changed")
        if augment:
            results = [peaks(model, z, rate, p) for p in (0, bp.HOP // 2)]
            if old != [r[0] for r in results[0] if r[3]]:
                raise ValueError("Mismatched control peaks")
        else:
            results = [[[t, 0, False, True] for t in old], []]
        for k, records in enumerate(results):
            for t, pitch, held, strong in records:
                if not first <= a + t < last:
                    continue
                cue = t in new["sustained"] if not k and strong else held
                obs[k].append([a + t, pitch, cue, strong])
    return obs


def study(points, obs, sr, augment):
    a, b = obs
    radius = round(0.035 * sr)
    peaks = [r for r in a if r[3]]
    reference = align(points, [r[0] for r in peaks], radius)
    fixed = np.array([t is not None for t in reference], bool)
    confirmed = {r[0] for r in a if r[2]}
    strict = np.array([t in confirmed for t in reference], bool)
    result = {"all": np.ones(len(points), bool), "standard": fixed, "sustain": strict}
    if not augment:
        return result, {}
    shifted = np.array(
        [t is not None for t in align(points, [r[0] for r in b if r[3]], radius)], bool
    )
    shifted_by_time = {r[0]: r for r in b}
    assignment = align(
        [r[0] for r in a], [r[0] for r in b], round(1.5 * sr * bp.HOP / bp.RATE)
    )
    common = [
        (r, shifted_by_time[t])
        for r, t in zip(a, assignment, strict=True)
        if t is not None and abs(r[1] - shifted_by_time[t][1]) <= 1
    ]
    stable = {r[0] for r, s in common if r[3] and s[3]}
    consensus = np.array([t in stable for t in reference], bool)
    weak = [r[0] for r, s in common if r[2] and s[2] and not r[3]]
    candidates = align(
        [p for p, yes in zip(points, fixed, strict=True) if not yes], weak, radius
    )
    extended = fixed.copy()
    extended[~fixed] = [t is not None for t in candidates]
    # Exploratory count of extra matches from unmatched model times.
    # Evaluate counterfactual lists only, with the original DSP always kept.
    dual = [r[0] for r, s in common if r[2] and r[3] and s[2] and s[3]]
    additional = {}
    for method, candidates in (("one", [r[0] for r in peaks if r[2]]), ("two", dual)):
        extra = [t for t in candidates if all(abs(t - p) > radius for p in points)]
        additional[method] = np.array(sorted([*points, *extra])) / sr
    return {
        **result,
        "either": fixed | shifted,
        "consensus": consensus,
        "extended": extended,
        "combined": consensus & strict,
    }, additional


def correct(labels, positions, sr, ms):
    hit = np.zeros(len(positions), dtype=bool)
    i = 0
    for t in labels:
        while i < len(positions) and 1000 * (t - positions[i] / sr) > ms + 1e-8:
            i += 1
        if i < len(positions) and 1000 * abs(t - positions[i] / sr) <= ms + 1e-8:
            hit[i] = True
            i += 1
    if hit.sum() != len(pair(labels, np.array(positions) / sr, ms)):
        raise ValueError("Mismatched score")
    return hit


def score(args):
    totals = defaultdict(lambda: np.zeros((3, 2), int))
    incremental = defaultdict(lambda: np.zeros((3, 2), int))
    players = defaultdict(lambda: np.zeros((3, 2, 2), int))
    with net(args.packs) as model:
        for group, _name, player, style, wav, bpm, truth in observations(args):
            x, sr = audio_io.read(io.BytesIO(wav), dtype="float32", always_2d=True)
            y = x[:, int(np.argmax(np.sum(x * x, axis=0)))]
            points = _measure(io.BytesIO(wav), bpm, None, "guitar", style)[0]
            data = verify(model, y, sr, args.augment)
            masks, additional = study(points, data, sr, args.augment)
            for i, ms in enumerate((5, 10, 30)):
                hit = correct(truth, points, sr, ms)
                for method, mask in masks.items():
                    totals[group, method][i] += mask.sum(), np.sum(mask & hit)
                for j, method in enumerate(("standard", "sustain")):
                    mask = masks[method]
                    players[group, player][i, j] += mask.sum(), np.sum(mask & hit)
                for method, union in additional.items():
                    incremental[group, method][i] += (
                        len(union) - len(points),
                        len(pair(truth, union, ms)) - hit.sum(),
                    )
    for (group, method), values in sorted(totals.items()):
        count, matched = values.T
        print(
            group,
            method,
            int(count[0]),
            matched.tolist(),
            np.round(100 * matched / np.maximum(count, 1), 2).tolist(),
        )
    for (group, method), values in sorted(incremental.items()):
        print(group, "added", method, int(values[0, 0]), values[:, 1].tolist())
    for group in sorted({g for g, _ in players}):
        counts = np.stack([v for (g, _), v in players.items() if g == group])
        base, held = counts[:, :, 0], counts[:, :, 1]
        valid = (base[:, :, 0] > 0) & (held[:, :, 0] > 0)
        delta = held[:, :, 1] * base[:, :, 0] - base[:, :, 1] * held[:, :, 0]
        for label, flag in (
            ("higher", delta > 0),
            ("same", delta == 0),
            ("lower", delta < 0),
        ):
            print(group, label, (flag & valid).sum(axis=0).tolist())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("guitarset", "annotations", "ag", "packs"):
        cli.add_argument(key, type=Path)
    cli.add_argument("--augment", action="store_true")
    cli.add_argument("--idmt", type=Path)
    score(cli.parse_args())
