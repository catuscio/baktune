"""Only corroborate observations. Model failures cannot change an edit map."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from itertools import pairwise
from pathlib import Path

import numpy as np

from models import registry
from studio import audio_io


def _require_enabled(key, rate):
    if (
        key not in (*registry.BEATS, "guitar", "bass", "drums")
        or type(rate) is not int
        or not 8000 <= rate <= 384000
    ):
        raise ValueError("Invalid inference request")
    # Callers may have read the preference before decoding a long passage.
    # Recheck before creating scratch space or passing PCM to the worker.
    # The child independently verifies activation and the actual pack bytes.
    if key not in registry.active() or not registry.supported():
        raise ValueError("Analysis pack is not enabled or supported")


_WORKER = Path(__file__).resolve().parents[1] / "model_inference.py"


@contextmanager
def _string_worker(key, rate, frames):
    """Anonymous local IPC scoped to one track. Never pool workers across requests."""
    if frames <= 56 * rate:
        yield None
        return
    _require_enabled(key, rate)
    parent, child = socket.socketpair()
    with (
        parent,
        child,
        tempfile.TemporaryDirectory() as scratch,
        subprocess.Popen(
            [sys.executable, "-EsB", str(_WORKER), key, str(rate), "strings-v1"],
            stdin=child.fileno(),
            stdout=child.fileno(),
            stderr=subprocess.DEVNULL,
            env={**os.environ, "TMPDIR": scratch},
        ) as process,
    ):
        child.close()
        try:
            yield parent
            parent.shutdown(socket.SHUT_WR)
            if process.wait(timeout=5):
                raise ValueError("String worker failed")
        finally:
            if process.poll() is None:
                process.kill()


def _exchange(channel, samples):
    deadline = time.monotonic() + 60
    channel.settimeout(60)
    channel.sendall(len(samples).to_bytes(4, "little"))
    channel.settimeout(max(0, deadline - time.monotonic()))
    channel.sendall(memoryview(np.ascontiguousarray(samples, dtype="<f4")).cast("B"))
    response = bytearray()
    while not response.endswith(b"\n"):
        channel.settimeout(max(0, deadline - time.monotonic()))
        part = channel.recv(65536)
        if not part or len(response) + len(part) > 1_000_000:
            raise ValueError("Invalid string response")
        response.extend(part)
    return json.loads(response)


def infer(key, samples, rate, *, channel=None):
    _require_enabled(key, rate)
    if key == "drums":
        from models import drum_bleed

        if (
            samples.ndim != 2
            or samples.shape[1] != drum_bleed.WIDTH
            or not 0 < len(samples) <= drum_bleed.MAX_ROWS
            or not np.isfinite(samples).all()
            or np.max(np.abs(samples)) > 2
        ):
            raise ValueError("Invalid drum evidence")
    elif (
        samples.ndim != 1 or len(samples) > 60 * rate or not np.isfinite(samples).all()
    ):
        raise ValueError("Invalid inference input")
    if channel is not None:
        if key not in ("bass", "guitar"):
            raise ValueError("Invalid stream")
        value = _exchange(channel, samples)
    else:
        value = _single(key, samples, rate)
    if key == "drums":
        _check(value, len(samples), True, maximum=len(samples))
    elif key == "bass":
        _check(value, len(samples), True)
    elif key == "guitar":
        if not isinstance(value, dict) or set(value) != {"onsets", "sustained"}:
            raise ValueError("Invalid string evidence")
        for positions in value.values():
            _check(positions, len(samples), True)
        if not set(value["sustained"]).issubset(value["onsets"]):
            raise ValueError("Unexpected sustained note")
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


def _single(key, samples, rate):
    from models import beat_this

    args = [sys.executable, "-EsB", str(_WORKER), key, str(rate)]
    data = np.asarray(samples, dtype="<f4")
    if key in registry.BEATS:
        # Reuse the engine's scientific libraries. Only the child loads ORT.
        data = beat_this.logmel(data, rate)
        args.append("mel-v1")
        _require_enabled(key, rate)
    with tempfile.TemporaryDirectory() as scratch:
        result = subprocess.run(
            args,
            input=data.tobytes(),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env={**os.environ, "TMPDIR": scratch},
            timeout=60,
            check=True,
        )
    if len(result.stdout) > 1_000_000:
        raise ValueError("Unexpected model response")
    if key in registry.BEATS:
        return beat_this.decode(
            result.stdout, len(data), len(samples) / rate, key == "ensemble"
        )
    return json.loads(result.stdout)


def _check(points, limit, frames, *, maximum=5300):
    # Each 60s model window yields at most 60*22050/256 guitar frames.
    if (
        not isinstance(points, list)
        or len(points) > maximum
        or any(
            type(p) not in ((int,) if frames else (int, float)) or not 0 <= p < limit
            for p in points
        )
        or any(a >= b for a, b in pairwise(points))
    ):
        raise ValueError("Unexpected model markers")


def _channel_power(audio):
    # C-order interleaved stereo reduces down the slow axis in frame order.
    # Preserve NumPy's original reduction for other layouts (e.g. pairwise
    # sums down contiguous columns) and types with accumulator promotion.
    block = 65536
    if (
        len(audio) <= block
        or audio.shape[1] != 2
        or not audio.flags.c_contiguous
        or audio.dtype not in (np.float32, np.float64)
    ):
        return np.sum(audio**2, axis=0)
    scratch = np.empty((block + 1, 2), dtype=audio.dtype)
    total = np.zeros(2, dtype=audio.dtype)
    for start in range(0, len(audio), block):
        frames = audio[start : start + block]
        work = scratch[: len(frames) + 1]
        # Adding independent block sums can change which channel wins.
        work[0] = total
        np.square(frames, out=work[1:])
        total = np.sum(work, axis=0)
    return total


def _mono(audio):
    if audio.shape[1] == 1:
        return audio[:, 0]
    return audio[:, int(np.argmax(_channel_power(audio)))]


def drums(events, power, prior, rising, rate):
    """The optional worker receives bounded features, never the microphone files."""
    if "drums" not in registry.active():
        return None, []
    from models import drum_bleed

    if len(events) > drum_bleed.MAX_ROWS:
        return {"pack": "drums", "status": "dsp_fallback"}, []
    try:
        rows = drum_bleed.features(events, power, prior, rising)
        votes = infer("drums", rows, rate)
        return {"pack": "drums", "status": "evidence"}, votes
    except (
        OSError,
        RecursionError,
        OverflowError,
        ValueError,
        RuntimeError,
        TypeError,
        subprocess.SubprocessError,
    ):
        return {"pack": "drums", "status": "dsp_fallback"}, []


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
        if key == "ensemble" and bpm:
            from models.beat_this import steady_tempo

            refined = steady_tempo(result["beats"], bpm)
            # Refinement cannot resolve a conflict, create one, or hide an
            # octave ambiguity against any supplied or DSP tempo.
            if all(
                (abs(refined - target) <= 0.03 * target)
                == (abs(bpm - target) <= 0.03 * target)
                for t in tempos
                for target in (t / 2, t, t * 2)
            ):
                bpm = refined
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


def _strings(key, path, rate, start, end):
    """Each window owns only its core. The context cannot duplicate a note."""
    candidates, sustained = [], set()
    with (
        audio_io.reader(path) as stream,
        _string_worker(key, rate, end - start) as channel,
    ):
        for first in range(start, end, 56 * rate):
            last = min(end, first + 56 * rate)
            a = max(start, first - rate)
            stream.seek(a)
            x = _mono(
                stream.read(min(end, last + rate) - a, dtype="float32", always_2d=True)
            )
            result = infer(key, x, rate, channel=channel)
            if key == "guitar":
                sustained.update(
                    a + t for t in result["sustained"] if first <= a + t < last
                )
                result = result["onsets"]
            candidates.extend(a + t for t in result if first <= a + t < last)
    return candidates, sustained


def bass(path, rate, start, end, positions):
    """Missing notes are listening cues only and stay outside the edit map."""
    if "bass" not in registry.active():
        return None
    from models import bass_pitch

    try:
        candidates, _ = _strings("bass", path, rate, start, end)
        return bass_pitch.evidence(positions, candidates, rate)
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
        return {"pack": "bass", "status": "dsp_fallback"}


def guitar(path, rate, start, end, positions):
    if "guitar" not in registry.active():
        return None, set()
    from core.alignment import align

    try:
        candidates, sustained = _strings("guitar", path, rate, start, end)
        matches = align(positions, candidates, round(0.035 * rate))
        supported = {
            int(t) for t, u in zip(positions, matches, strict=True) if u is not None
        }
        return {
            "pack": "guitar",
            "status": "evidence",
            "corroborated": len(supported),
            "sustained": sum(t in sustained for t in matches if t is not None),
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
