"""Bounded cold process and same-cache drum measurement cost, no user data."""

import argparse
import hashlib
import json
import os
import resource
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from contextlib import ExitStack
from pathlib import Path

RATE = 44100
CHANNELS = (
    "kick",
    "snare",
    "bottom",
    "hat",
    "oh",
    "oh",
    "kick",
    "tom",
    "tom",
    "ride",
    "room",
    "room",
)


def source(root, minutes, channels):
    """Generate coherent close and delayed spill tracks in two-second bars."""
    import numpy as np

    tracks = {}
    labels = {}
    with ExitStack() as stack:
        writers = []
        for i, role in enumerate(CHANNELS[:channels]):
            name = f"mic{i}.wav"
            # Both builds accept hat. Preview 11 has no separate ride role.
            tracks.setdefault("hat" if role == "ride" else role, []).append(name)
            output = stack.enter_context(wave.open(str(root / name), "wb"))
            output.setparams((1, 3, RATE, 0, "NONE", "NONE"))
            writers.append(output)
        t = np.arange(round(0.16 * RATE)) / RATE
        waves = {}
        for j, (role, hz) in enumerate(
            zip(
                ("kick", "snare", "hat", "tom", "ride"),
                (66, 190, 7900, 118, 4800),
                strict=True,
            )
        ):
            noise = np.random.default_rng(j).standard_normal(len(t))
            tone = np.sin(2 * np.pi * hz * t)
            attack = tone + (0.15 if role in ("kick", "tom") else 1) * noise
            waves[role] = attack / max(abs(attack)) * np.exp(-24 * t)
        rng = np.random.default_rng(2801)
        for bar in range(30 * minutes):
            block = np.zeros((channels, RATE * 2))
            schedule = {"kick": [0, 6, 8], "snare": [4, 12], "hat": range(0, 16, 2)}
            if bar % 4 == 3:
                schedule.update(snare=[4, 11, 12], tom=[13, 14], ride=[0])
            for role, slots in schedule.items():
                for slot in slots:
                    point = round(RATE * (0.04 + slot / 8 + rng.uniform(-0.008, 0.008)))
                    if role in CHANNELS[:channels]:
                        voice = "hat" if role == "ride" else role
                        labels.setdefault(voice, []).append(bar * RATE * 2 + point)
                    gain = rng.uniform(0.5, 0.9)
                    for i, mic in enumerate(CHANNELS[:channels]):
                        main = mic == role or (mic == "bottom" and role == "snare")
                        scale = (
                            1.0 if main else (0.35 if mic in ("oh", "room") else 0.08)
                        )
                        lo = point + i * 16 + (0 if main else 95)
                        block[i, lo : lo + len(t)] += gain * scale * waves[role]
            for output, data in zip(writers, block, strict=True):
                pcm = np.rint(data.clip(-1, 1) * 8388607).astype("<i4")
                output.writeframesraw(pcm.view("u1").reshape(-1, 4)[:, :3].tobytes())
    cfg = {"instrument": "drums", "bpm": 120, "downbeat_sec": 0, "tracks": tracks}
    (root / "config.json").write_text(json.dumps(cfg))
    return {role: sorted(points) for role, points in labels.items()}


def worker(root, started):
    from analyze import analyze, attack_cache

    cache = attack_cache()
    result = {}
    cfg = root / "config.json"
    spec = json.loads(cfg.read_bytes())
    for label in ("cold", "warm", "regrid"):
        if label == "regrid":
            cfg.write_text(json.dumps({**spec, "bpm": 137}))
        out = root / label
        begin = time.perf_counter()
        analyze(cfg, out, cache=cache, announce=False)
        stop = time.perf_counter()
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result[label] = {
            "wall_s": stop - (started if label == "cold" else begin),
            "analysis_s": stop - begin,
            "peak_mib": peak / (1024**2 if sys.platform == "darwin" else 1024),
        }

    def digest(label, name):
        with (root / label / name).open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()

    for name in ("hits.csv", "summary.json"):
        fingerprint = digest("cold", name)
        if fingerprint != digest("warm", name):
            raise ValueError(f"Cache changed {name}")
        result[name] = fingerprint
        result["regrid/" + name] = digest("regrid", name)
    result["events"] = json.loads((root / "cold/summary.json").read_bytes())[
        "candidates"
    ]
    print(json.dumps(result))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scripts", nargs="+", type=Path)
    cli.add_argument("--minutes", type=int, nargs="+", choices=(1, 5, 15), default=[1])
    cli.add_argument(
        "--channels", type=int, nargs="+", choices=(2, 6, 12), default=[2, 6, 12]
    )
    args = cli.parse_args()
    for minutes in args.minutes:
        for channels in args.channels:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                size = minutes * 60 * RATE * channels * 3
                if (
                    size > 1_450_000_000
                    or shutil.disk_usage(tmp).free < size + 2_000_000_000
                ):
                    raise ValueError("Insufficient temporary space")
                source(root, minutes, channels)
                for ix, engine in enumerate(args.scripts):
                    if not (engine / "analyze.py").is_file():
                        raise ValueError("Pass the path to a frozen scripts directory")
                    if ix:
                        cfg = root / "config.json"
                        cfg.write_text(
                            json.dumps({**json.loads(cfg.read_bytes()), "bpm": 120})
                        )
                    env = dict(os.environ, HOME=tmp, PYTHONPATH=str(engine.resolve()))
                    cmd = [
                        sys.executable,
                        "-sB",
                        __file__,
                        "--worker",
                        tmp,
                        str(time.perf_counter()),
                    ]
                    result = json.loads(
                        subprocess.check_output(cmd, env=env, timeout=300)
                    )
                    for label in ("cold", "warm", "regrid"):
                        result[label]["rtf"] = result[label]["wall_s"] / (minutes * 60)
                        shutil.rmtree(root / label)
                    print(
                        json.dumps(
                            {
                                "minutes": minutes,
                                "channels": channels,
                                "build": ix,
                                **result,
                            }
                        ),
                        flush=True,
                    )


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        worker(Path(sys.argv[2]), float(sys.argv[3]))
    else:
        main()
