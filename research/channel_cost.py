"""Time one synthetic channel selection case per process. No files or models."""

import argparse
import hashlib
import json
import resource
import statistics
import sys
import time
import tracemalloc

import numpy as np

from models import runtime


def original(audio):
    return audio[:, int(np.argmax(np.sum(audio**2, axis=0)))]


def peak_mb():
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss * (1 if sys.platform == "darwin" else 1024) / 1e6


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("method", choices=("original", "candidate"))
    parser.add_argument("rate", type=int, choices=(44100, 96000, 384000))
    parser.add_argument("channels", type=int, choices=(1, 2))
    args = parser.parse_args()
    select = original if args.method == "original" else runtime._mono
    audio = np.random.default_rng(302).random(
        (60 * args.rate, args.channels), dtype=np.float32
    )
    audio -= 0.5
    audio.flags.writeable = False
    before = peak_mb()
    times = []
    for _ in range(7):
        start = time.perf_counter()
        selected = select(audio)
        times.append((time.perf_counter() - start) * 1000)
    extra = peak_mb() - before
    tracemalloc.start()
    selected = select(audio)
    _, size = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    winner = next(
        i for i in range(args.channels) if np.shares_memory(selected, audio[:, i])
    )
    digest = hashlib.sha256()
    for i in range(0, len(selected), 65536):
        digest.update(selected[i : i + 65536].tobytes())
    power = None
    if args.channels == 2:
        sums = (
            runtime._channel_power(audio)
            if args.method == "candidate"
            else np.sum(audio**2, axis=0)
        )
        power = sums.tobytes().hex()
    print(
        json.dumps(
            {
                **vars(args),
                "median_ms": round(statistics.median(times), 3),
                "extra_rss_mb": round(extra, 3),
                "peak_bytes": size,
                "channel": winner,
                "power": power,
                "sha256": digest.hexdigest(),
            }
        )
    )


if __name__ == "__main__":
    main()
