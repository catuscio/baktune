"""Synthetic WAV reads. Run with PYTHONPATH=assets/player (macOS or Linux)."""

import hashlib
import io
import json
import resource
import statistics
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

import audio_io

# Hz, seconds, channels, format, bytes per code, output type, repetitions
CASES = (
    (44100, 14, 1, 1, 3, "float32", 51),
    (48000, 14, 2, 1, 3, "float32", 41),
    (44100, 60, 2, 1, 3, "float32", 13),
    (384000, 60, 2, 1, 3, "float32", 5),
    (96000, 58, 2, 1, 3, "float64", 5),
    (48000, 14, 2, 3, 4, "float32", 41),
    (384000, 60, 2, 3, 4, "float32", 5),
    (44100, 14, 2, 1, 2, "float32", 51),
    (48000, 14, 2, 1, 3, "int32", 41),
    (44100, 14, 2, 1, 4, "float32", 41),
    (48000, 14, 2, 3, 4, "float64", 41),
)


def reference(stream, dtype):
    """Prior full-buffer path for the non-empty full reads below."""
    width = stream.stride // stream.channels
    raw = audio_io._read_exact(stream.stream, stream.frames * stream.stride)
    if stream.subtype in ("FLOAT", "DOUBLE"):
        samples = np.frombuffer(raw, dtype=f"<f{width}").astype(dtype)
    else:
        if width == 3:
            n = len(raw) // 3
            codes = np.empty(n, dtype=np.int32)
            codes[0] = int.from_bytes(raw[:3], "little", signed=True) << 8
            words = np.ndarray(n - 1, dtype="<i4", buffer=raw, offset=2, strides=(3,))
            np.bitwise_and(words, -256, out=codes[1:])
        elif width == 1:
            codes = (np.frombuffer(raw, dtype=np.uint8).astype(np.int32) - 128) << 24
        else:
            codes = np.frombuffer(raw, dtype=f"<i{width}").astype(np.int32)
            if width == 2:
                codes <<= 16
        samples = codes.astype(dtype, copy=False)
        if dtype != "int32":
            samples *= 2.0**-31
    return samples.reshape(-1, stream.channels)


def header(rate, channels, tag, width, size):
    stride = channels * width
    return struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        size + 36 + (size & 1),
        b"WAVE",
        b"fmt ",
        16,
        tag,
        channels,
        rate,
        rate * stride,
        stride,
        width * 8,
        b"data",
        size,
    )


def exhaustive():
    # An odd chunk length puts the last code beyond an internal block.
    width = 2**18 + 1
    for start in range(-(2**23), 2**23, width):
        codes = np.arange(start, min(start + width, 2**23), dtype="<i4")
        raw = codes.view("u1").reshape(-1, 4)[:, :3].tobytes()
        data = header(48000, 1, 1, 3, len(raw)) + raw + bytes(len(raw) & 1)
        stream = audio_io.WaveReader(io.BytesIO(data))
        for dtype in ("float32", "float64", "int32"):
            stream.seek(0)
            found = stream.read(dtype=dtype)
            expected = (codes << 8).astype(dtype)
            if dtype != "int32":
                expected *= 2.0**-31
            if found.tobytes() != expected.tobytes():
                raise AssertionError((dtype, start))


def ranges():
    """Compare reads around a real block boundary to slices of the old full read."""
    from test_audio_io import fixture

    rng = np.random.default_rng(1092)
    for channels in (1, 2, 3, 12):
        frames = audio_io._BLOCK_SAMPLES // channels + 11
        n = frames * channels
        for extended in (True, False):
            for tag, bits in ((1, 8), (1, 16), (1, 24), (1, 32), (3, 32), (3, 64)):
                if tag == 3:
                    values = rng.uniform(-5, 5, n).astype(f"<f{bits // 8}")
                    tiny = np.finfo(values.dtype).tiny
                    values[:4] = [0.0, -0.0, tiny, -tiny]
                    raw = values.tobytes()
                else:
                    raw = rng.bytes(n * (bits // 8))
                buf = fixture(raw, tag, bits, extended=extended, channels=channels)
                for dtype in ("float32", "float64", "int32"):
                    expected = reference(audio_io.WaveReader(buf), dtype)
                    for a, count in ((0, -1), (1, 0), (7, -1), (11, frames), (12, 1)):
                        part, _ = audio_io.read(
                            buf, start=a, frames=count, dtype=dtype, always_2d=True
                        )
                        target = expected[a : None if count < 0 else a + count]
                        if (
                            part.shape != target.shape
                            or part.tobytes() != target.tobytes()
                        ):
                            raise AssertionError(
                                (channels, extended, bits, tag, dtype, a)
                            )


def worker(path, mode, index):
    *_, dtype, reps = CASES[index]
    times = []
    digests = set()
    with Path(path).open("rb") as src:
        stream = audio_io.WaveReader(src)
        for _ in range(reps):
            stream.seek(0)
            start = time.perf_counter()
            y = (
                reference(stream, dtype)
                if mode == "old"
                else stream.read(dtype=dtype, always_2d=True)
            )
            times.append(time.perf_counter() - start)
            digests.add(hashlib.sha256(memoryview(y)).hexdigest())
            del y
    if len(digests) != 1:
        raise AssertionError("Inconsistent repeated reads")
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(
        json.dumps(
            [
                round(1000 * statistics.median(times), 3),
                round(rss / (2**20 if sys.platform == "darwin" else 1024), 2),
                digests.pop(),
            ]
        )
    )


def benchmark():
    with tempfile.TemporaryDirectory() as root:
        path = Path(root) / "test.wav"
        for i, (rate, seconds, channels, tag, width, _, _) in enumerate(CASES):
            rng = np.random.default_rng(855)
            n = rate * channels
            raw = (
                rng.bytes(n * width)
                if tag == 1
                else rng.standard_normal(n).astype("<f4").tobytes()
            )
            with path.open("wb") as f:
                f.write(header(rate, channels, tag, width, len(raw) * seconds))
                for _ in range(seconds):
                    f.write(raw)
            out = {}
            for mode in ("new", "old") if i % 2 else ("old", "new"):
                out[mode] = json.loads(
                    subprocess.check_output(
                        [sys.executable, "-B", __file__, path, mode, str(i)]
                    )
                )
            if out["old"][2] != out["new"][2]:
                raise AssertionError(i)
            print(i, CASES[i], out["old"][:2], out["new"][:2], flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        exhaustive()
        ranges()
        benchmark()
    else:
        worker(sys.argv[1], sys.argv[2], int(sys.argv[3]))
