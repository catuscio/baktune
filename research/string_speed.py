"""One fresh process per string timing trial. Only synthetic PCM is created."""

import argparse
import hashlib
import json
import resource
import sys
import wave
from pathlib import Path
from time import perf_counter, process_time

import numpy as np


def generate(path, rate, channels):
    rng = np.random.default_rng(9217)
    t = np.arange(rate // 2) / rate
    with wave.open(str(path), "wb") as out:
        out.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
        for _ in range(60):
            x = np.zeros((rate, channels))
            for p in np.rint(
                rate * np.array([0.014, 0.185, 0.431, 0.673, 0.86])
            ).astype(int):
                f = rng.integers(39, 296)
                y = np.sin(2 * np.pi * f * t) * np.exp(-15 * t) + 0.1 * rng.normal(
                    size=len(t)
                ) * np.exp(-95 * t)
                block = x[p : p + len(y)]
                block += 0.5 * y[: len(block), None] * rng.random((1, channels))
            out.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def bench(path, style):
    from performance_analysis import _measure, _measurements
    from studio import audio_io

    info = audio_io.info(path)
    instrument = "bass" if style == "finger" else "guitar"
    origins = {}
    start = perf_counter()
    cpu = process_time()
    data = _measure(path, 100, None, instrument, style, origins=origins)
    elapsed = process_time() - cpu
    wall = perf_counter() - start
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    p, env, levels = data
    rows, _ = _measurements(
        data,
        [],
        instrument,
        info.samplerate,
        info.frames,
        100,
        None,
        info.frames,
        start=0,
        style=style,
    )
    digest = hashlib.sha256(env.tobytes())
    digest.update(np.asarray(levels).tobytes())
    digest.update(json.dumps([p, origins, [v["editable"] for v in rows]]).encode())
    print(
        json.dumps(
            {
                "rate": info.samplerate,
                "channels": info.channels,
                "style": style,
                "count": len(p),
                "digest": digest.hexdigest(),
                "wall": wall,
                "cpu": elapsed,
                "rss": rss,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--generate", type=int, nargs=2, metavar=("RATE", "CHANNELS"))
    group.add_argument("--style", choices=("finger", "picked", "strum"))
    parser.add_argument("--scripts", type=Path, default=Path("scripts"))
    args = parser.parse_args()
    if args.generate:
        if args.path.exists():
            parser.error("Choose an unused WAV name")
        generate(args.path, *args.generate)
    else:
        sys.path[:0] = [str(args.scripts), "scripts"]
        bench(args.path, args.style)
