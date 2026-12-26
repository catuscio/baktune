"""Compare memory and execution cost of the optional beat log-mel front end."""

import argparse
import hashlib
import io
import tracemalloc
from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
from math import gcd
from pathlib import Path
from statistics import median
from time import perf_counter_ns, process_time_ns

import numpy as np
from beat_decode import guitar
from pulse_refine import clips
from scipy import fft, signal

from models import beat_this as bt
from models.runtime import _mono
from studio import audio_io

SLAB = 128


@lru_cache(maxsize=1)
def window():
    weights = signal.windows.hann(1024, sym=False).astype("f")
    weights.flags.writeable = False
    return weights


def bounded(samples, rate, *, preserve=False):
    x = np.asarray(samples, dtype="f")
    if (
        x.ndim != 1
        or not np.isfinite(x).all()
        or len(x) < 1
        or not 8000 <= rate <= 384000
    ):
        raise ValueError("Expected finite mono audio")
    if rate != bt.RATE:
        factor = gcd(rate, bt.RATE)
        x = signal.resample_poly(x, bt.RATE // factor, rate // factor)
    frames = np.lib.stride_tricks.sliding_window_view(
        np.pad(x, 512, mode="reflect"), 1024
    )[::441]
    weights = window()
    result = np.empty((len(frames), 128), dtype="f")
    width = bt.WIDTH if preserve else SLAB
    scratch = np.empty((min(width, len(frames)), 513), dtype="f") if preserve else None
    for i in range(0, len(frames), width):
        block = result[i : i + width]
        if scratch is None:
            magnitude = abs(fft.rfft(frames[i : i + width] * weights, norm="ortho"))
        else:
            # Preserve the original projection shapes and boundaries, including
            # a final single-row call. Only partition the independent FFTs.
            magnitude = scratch[: len(block)]
            for j in range(0, len(block), SLAB):
                end = min(j + SLAB, len(block))
                np.abs(
                    fft.rfft(frames[i + j : i + end] * weights, norm="ortho"),
                    out=magnitude[j:end],
                )
        with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
            np.matmul(magnitude, bt._filters(), out=block)
            block *= 1000
            np.log1p(block, out=block)
    if not np.isfinite(result).all() or (result < 0).any():
        raise ValueError("Invalid mel features")
    return result


def preserved(samples, rate):
    return bounded(samples, rate, preserve=True)


def load_logmel(path):
    """Trusted local reference from the baseline source checkout."""
    spec = spec_from_file_location("frozen_beat_this", path)
    if spec is None or spec.loader is None:
        raise ValueError("Expected a local Python reference file")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.logmel


def edges(arms):
    rng = np.random.default_rng(492)
    for rate in (8000, 22050, 44100, 48000, 96000, 384000):
        for n in (1, 127, 128, 129, 255, 256, 257, 1499, 1500, 1501):
            x = rng.standard_normal(max(1, round((n - 1) * rate / 50) + 1), dtype="f")
            a, b = (arm(x, rate) for arm in arms)
            if a.shape != b.shape or a.dtype != b.dtype or a.tobytes() != b.tobytes():
                raise ValueError(f"Edge mismatch at rate {rate} over {n} frames")
    print("PASS 60 synthetic edges")


def measure(name, rows, seconds, arms):
    elapsed = [[], []]
    cpu = [[], []]
    peak = [[], []]
    digests = [hashlib.sha256(), hashlib.sha256()]
    largest = 0.0
    mismatch = 0
    for idx, (raw, _) in enumerate(rows):
        audio, rate = audio_io.read(io.BytesIO(raw), dtype="float32", always_2d=True)
        length = min(len(audio), seconds * rate)
        start = (len(audio) - length) // 2
        x = _mono(audio[start : start + length])
        if idx == 0:
            for arm in arms:
                arm(x, rate)
        for rep in range(4):
            for k in (0, 1) if (rep + idx) % 2 == 0 else (1, 0):
                begin_cpu = process_time_ns()
                begin = perf_counter_ns()
                val = arms[k](x, rate)
                elapsed[k].append((perf_counter_ns() - begin) / 1e6)
                cpu[k].append((process_time_ns() - begin_cpu) / 1e6)
                del val
        features = []
        for k, arm in enumerate(arms):
            tracemalloc.start()
            try:
                values = arm(x, rate)
                peak[k].append(tracemalloc.get_traced_memory()[1])
            finally:
                tracemalloc.stop()
            digests[k].update(values.tobytes())
            features.append(values)
        if (
            features[0].shape != features[1].shape
            or features[0].dtype != features[1].dtype
        ):
            raise ValueError("Feature shape or dtype mismatch")
        if features[0].tobytes() != features[1].tobytes():
            mismatch += 1
            largest = max(largest, float(abs(features[0] - features[1]).max()))
    print(name, len(peak[0]), "different", mismatch, "max error", largest, flush=True)
    for k, arm in enumerate(arms):
        print(
            ("baseline" if k == 0 else "candidate"),
            arm.__name__,
            median(elapsed[k]),
            median(cpu[k]),
            median(peak[k]),
            max(peak[k]),
            digests[k].hexdigest()[:16],
            flush=True,
        )

    if arms[1] is not bounded and mismatch:
        raise ValueError("Real clip feature mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("guitarset", "jams", "gmd", "midi"):
        parser.add_argument(key, type=Path)
    parser.add_argument(
        "--baseline", required=True, type=Path, help="Trusted beat_this.py from 582caa6"
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--first", action="store_true")
    modes.add_argument("--production", action="store_true")
    args = parser.parse_args()
    candidate = bt.logmel if args.production else (bounded if args.first else preserved)
    trial = (load_logmel(args.baseline), candidate)
    measure("GuitarSet", guitar(args.guitarset, args.jams, 3), 16, trial)
    measure("GMD", clips(args.gmd, args.midi, "long"), 60, trial)
    if not args.first:
        edges(trial)
