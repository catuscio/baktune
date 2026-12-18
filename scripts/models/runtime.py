"""Only corroborate observations. Model failures cannot change an edit map."""

import json
import os
import subprocess
import sys
import tempfile
from itertools import pairwise
from pathlib import Path

import numpy as np

from models import registry
from studio import audio_io


def infer(key, samples, rate):
    if (
        key not in (*registry.BEATS, "guitar")
        or type(rate) is not int
        or not 8000 <= rate <= 384000
    ):
        raise ValueError("Invalid inference request")
    if samples.ndim != 1 or len(samples) > 60 * rate or not np.isfinite(samples).all():
        raise ValueError("Invalid inference input")
    child = Path(__file__).resolve().parents[1] / "model_inference.py"
    # The parent owns scratch cleanup even if native code crashes or times out.
    with tempfile.TemporaryDirectory() as scratch:
        result = subprocess.run(
            [sys.executable, "-EsB", str(child), key, str(rate)],
            input=np.asarray(samples, dtype="<f4").tobytes(),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env={**os.environ, "TMPDIR": scratch},
            timeout=60,
            check=True,
        )
    if len(result.stdout) > 1_000_000:
        raise ValueError("Unexpected model response")
    value = json.loads(result.stdout)
    if key == "guitar":
        _check(value, len(samples), True)
    else:
        if not isinstance(value, dict) or set(value) != {"bpm", "beats", "downbeats"}:
            raise ValueError("Invalid beat response")
        bpm = value["bpm"]
        if bpm is not None and (type(bpm) not in (int, float) or not 20 <= bpm <= 400):
            raise ValueError("Invalid model tempo")
        for field in ("beats", "downbeats"):
            _check(value[field], len(samples) / rate, False)
        if not set(value["downbeats"]).issubset(value["beats"]):
            raise ValueError("Unexpected downbeat")
    return value


def _check(points, limit, frames):
    # Each 60s model window yields at most 60*22050/256 guitar frames.
    if (
        not isinstance(points, list)
        or len(points) > 5300
        or any(
            type(p) not in ((int,) if frames else (int, float)) or not 0 <= p < limit
            for p in points
        )
        or any(a >= b for a, b in pairwise(points))
    ):
        raise ValueError("Unexpected model markers")


def _mono(audio):
    return audio[:, int(np.argmax(np.sum(audio**2, axis=0)))]


def beats(path, rate, start, count, tempos):
    active = registry.active()
    key = next((name for name in registry.BEATS if name in active), None)
    if not key:
        return None
    try:
        with audio_io.reader(path) as stream:
            stream.seek(start)
            samples = _mono(
                stream.read(min(count, 60 * rate), dtype="float32", always_2d=True)
            )
        result = infer(key, samples, rate)
        bpm = result["bpm"]
        agreement = "unknown"
        if bpm and tempos:
            agreement = (
                "agree"
                if any(abs(bpm - t) <= 0.03 * t for t in tempos)
                else "different"
            )
        return {
            "pack": key,
            "status": agreement,
            "bpm": bpm,
            "start_sample": start,
            "frames": len(samples),
            "sample_rate": rate,
            **{
                k: [start + round(t * rate) for t in result[k]]
                for k in ("beats", "downbeats")
            },
        }
    except (
        OSError,
        RecursionError,
        OverflowError,
        ValueError,
        RuntimeError,
        TypeError,
        KeyError,
        subprocess.SubprocessError,
    ):
        return {"pack": key, "status": "dsp_fallback"}


def guitar(path, rate, start, end, positions):
    if "guitar" not in registry.active():
        return None, set()
    from core.alignment import align

    try:
        candidates = []
        with audio_io.reader(path) as stream:
            for first in range(start, end, 56 * rate):
                last = min(end, first + 56 * rate)
                a = max(start, first - rate)
                stream.seek(a)
                x = _mono(
                    stream.read(
                        min(end, last + rate) - a, dtype="float32", always_2d=True
                    )
                )
                candidates.extend(
                    a + t for t in infer("guitar", x, rate) if first <= a + t < last
                )
        matches = align(positions, candidates, round(0.035 * rate))
        supported = {
            int(t) for t, u in zip(positions, matches, strict=True) if u is not None
        }
        return {
            "pack": "guitar",
            "status": "evidence",
            "corroborated": len(supported),
            "dsp": len(positions),
            "model": len(candidates),
        }, supported
    except (
        OSError,
        RecursionError,
        OverflowError,
        ValueError,
        RuntimeError,
        TypeError,
        KeyError,
        subprocess.SubprocessError,
    ):
        return {"pack": "guitar", "status": "dsp_fallback"}, set()
