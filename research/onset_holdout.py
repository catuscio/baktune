"""Generate independent development/test WAVs for scripts/evaluate_onsets.py.

PYTHONPATH=scripts python research/onset_holdout.py <new-directory>
python scripts/evaluate_onsets.py --method dsp --split test \
    --manifest <new-directory>/test.json --development <new-directory>/dev.json

Truth denotes synthesis starts, not perceptual centers. The two splits share
synthesis code, not seeds, waveforms, note schedules or virtual players.
"""

import argparse
import io
import json
import os
import subprocess
import sys
import tarfile
import time
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BASE = "2aedac147de01ee8a2930382b64b815307ea0b0b"


def signal(kind, technique, rate, seed):
    rng = np.random.default_rng(seed)
    drum = kind == "snare"
    steps = (
        np.array([0.23, 0.028, 0.16, 0.064, 0.063, 0.29] * 3)
        if drum
        else np.full(9, 0.38)
    )
    starts = np.rint(
        rate * (0.21 + np.cumsum(steps + rng.uniform(-0.005, 0.005, len(steps))))
    ).astype(int)
    t = np.arange(round(rate * 0.45)) / rate
    x = rng.normal(0, 0.00025, starts[-1] + len(t))
    for i, s in enumerate(starts):
        if drum:
            note = (rng.normal(size=len(t)) + np.cos(2 * np.pi * 190 * t)) * np.exp(
                -int(technique) * t
            )
            if i % 6 == 2:
                note *= 0.18
        else:
            f = (
                55
                if technique == "repeat"
                else rng.uniform(42, 115)
                if kind == "bass"
                else rng.uniform(120, 510)
            )
            if technique == "slide":
                f = f * (1 + 0.55 * np.clip((t - 0.1) / 0.13, 0, 1))
            speed = rng.uniform(0.014, 0.041) if technique == "slow" else 0.001
            phase = 2 * np.pi * np.cumsum(
                np.broadcast_to(f, t.shape)
            ) / rate + rng.uniform(0, 6)
            note = sum(np.sin(k * phase) / k**1.5 for k in range(1, 7))
            note *= np.minimum(t / speed, 1) * np.exp(-9 * t)
            if technique == "pick":
                note += 0.2 * rng.normal(size=len(t)) * np.exp(-370 * t)
        x[s : s + len(t)] += rng.uniform(0.4, 1) * note
    return x / (2 * abs(x).max()), (starts / rate).tolist()


def generate(root):
    sys.path.insert(0, str(ROOT / "scripts"))
    from studio import audio_io

    root.mkdir()
    for split, seed in (("dev", 1700), ("test", 9300)):
        rows = []
        for rate in (24000, 44100, 48000):
            for kind, styles in (
                ("snare", ("42", "20", "14")),
                ("bass", ("slow", "repeat", "slide")),
                ("guitar", ("pick", "slide")),
            ):
                for technique in styles:
                    name = f"{split}-{rate}-{kind}-{technique}"
                    x, starts = signal(kind, technique, rate, seed + len(rows))
                    audio_io.write(root / (name + ".wav"), x, rate, subtype="PCM_24")
                    rows.append(
                        {
                            "id": name,
                            "kind": kind,
                            "technique": technique,
                            "split": split,
                            "song": name,
                            "source": name,
                            "performer": split + "-synthetic",
                            "onsets": starts,
                            "wav": name + ".wav",
                            "precision_ms": 1000 / rate,
                        }
                    )
        (root / (split + ".json")).write_text(json.dumps({"tracks": rows}, indent=2))


def measure(root):
    """Run in a child with only the selected scripts on PYTHONPATH."""
    from unittest.mock import patch

    import evaluate_onsets as evaluator

    original = evaluator.baseline
    times = []

    def timed(path, kind, audio):
        begin = time.process_time()
        result = original(path, kind, audio)
        times.append(time.process_time() - begin)
        return result

    with patch.object(evaluator, "baseline", timed):
        runs = []
        for _ in range(3):
            times.clear()
            report = evaluator.evaluate(
                root / "test.json", "test", "dsp", development=root / "dev.json"
            )
            runs.append({"cpu": sum(times), "elapsed": report["local_seconds"]})
    return {
        "seconds_audio": report["audio_seconds"],
        "seconds_cpu": median(run["cpu"] for run in runs),
        "seconds_elapsed": median(run["elapsed"] for run in runs),
        "at_5ms": {
            r["kind"] + "/" + r["technique"]: r["tolerance_ms"]["5"]
            for r in report["results"]
        },
    }


def compare(root):
    """Use the pinned repository baseline without touching the working tree."""
    with TemporaryDirectory() as tmp:
        archive = subprocess.check_output(
            ["git", "archive", BASE, "scripts", "assets/player"], cwd=ROOT
        )
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(tmp, filter="data")
        for label, source in (("base", Path(tmp)), ("current", ROOT)):
            output = subprocess.check_output(
                [sys.executable, __file__, str(root), "--measure"],
                env={**os.environ, "PYTHONPATH": str(source / "scripts")},
            )
            (root / (label + ".json")).write_bytes(output)
            report = json.loads(output)
            print(
                label,
                report["seconds_audio"],
                report["seconds_cpu"],
                report["seconds_elapsed"],
            )
            for key, value in report["at_5ms"].items():
                print(
                    key,
                    round(value["f1"], 4),
                    value["misses"],
                    value["false_positives"],
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--measure", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.measure:
        print(json.dumps(measure(args.root), indent=2, allow_nan=False))
    else:
        generate(args.root)
        if args.compare:
            compare(args.root)
