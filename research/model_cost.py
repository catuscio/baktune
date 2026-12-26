"""One local, verified inference case per process. No download or user state."""

import argparse
import hashlib
import json
import os
import resource
import tempfile
import time
from pathlib import Path

import numpy as np


def signal(key, rate, seconds):
    """Repeated synthetic four-second phrase. Real windows cross chunk boundaries."""
    t = np.arange(4 * rate) / rate
    phrase = np.zeros_like(t)
    for i, note in enumerate([0, 4, 7, 12, 5, 7, 4, 0]):
        age = (t - i * 0.5 - 0.013) % 4
        phase = 2 * np.pi * (55 if key == "bass" else 220) * 2 ** (note / 12) * age
        phrase += np.exp(-9 * age) * (0.52 * np.sin(phase) + 0.23 * np.cos(3 * phase))
    return np.resize(phrase.astype("f"), rate * seconds)


def measure(args, root):
    from models import registry, runtime
    from studio import audio_io

    if not registry.ROOT.resolve().is_relative_to(root) or registry.active():
        raise RuntimeError("Expected fresh temporary HOME")
    key = args.mode
    for name in ("runtime", *registry.dependencies(key)):
        registry.manage("import", name, args.packs / registry.PACKS[name].filename)
    if registry.active():
        raise RuntimeError("Unexpected activation")
    registry.manage("enable", key)
    if set(registry.active()) != {key}:
        raise RuntimeError("Activation mismatch")
    rate = 44100
    if key == "drums":
        from models import drum_bleed

        x = (
            np.random.default_rng(286)
            .uniform(-1, 1, (2048, drum_bleed.WIDTH))
            .astype("f")
        )
    else:
        x = signal(key, rate, args.seconds)
    strings = key in ("bass", "guitar")
    path = root / "phrase.wav"
    if strings:
        audio_io.write(path, x, rate, subtype="FLOAT")
    for i in range(args.repeat):
        start = time.perf_counter()
        user, system, child_user, child_system, _ = os.times()
        if strings:
            hits, sustain = runtime._strings(key, path, rate, 0, len(x))
            result = (hits, sorted(sustain))
        else:
            result = runtime.infer(key, x, rate)
        now = os.times()
        elapsed = time.perf_counter() - start
        rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        print(
            json.dumps(
                {
                    "mode": key,
                    "seconds": args.seconds if key != "drums" else None,
                    "trial": i,
                    "wall": round(elapsed, 4),
                    "cpu": round(
                        sum(now[:4]) - user - system - child_user - child_system, 4
                    ),
                    "worker_rss_mb": round(rss / 1e6, 1),
                    "sha256": hashlib.sha256(
                        json.dumps(result, sort_keys=True, allow_nan=False).encode()
                    ).hexdigest(),
                }
            ),
            flush=True,
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("packs", type=Path)
    p.add_argument(
        "mode", choices=["small", "full", "ensemble", "bass", "guitar", "drums"]
    )
    p.add_argument("seconds", type=int, choices=[16, 56, 60, 168])
    p.add_argument("--repeat", type=int, default=3)
    args = p.parse_args()
    if args.seconds > 60 and args.mode not in ("bass", "guitar"):
        p.error("Only strings can span multiple windows")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        os.environ["HOME"] = str(root)
        measure(args, root)


if __name__ == "__main__":
    main()
