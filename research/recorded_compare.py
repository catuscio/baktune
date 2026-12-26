"""Same-PCM mono detector comparison on verified local ENST files."""

import argparse
import hashlib
import json
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest.mock import patch

import kit_enst as enst
import mkslicer
import numpy as np
import reabeat
from scipy.io import wavfile

from analyze import onset_events
from core.onsets import select

DETECTORS = ("BakTune", "MK", "ReaBeat")
TOLERANCES = (5, 20)


def run(args, drummer):
    digest = hashlib.sha256()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "mono.wav"

        def measure(paths):
            rate, x = wavfile.read(paths[args.role])
            if rate != 2 * reabeat.RATE:
                raise ValueError("Expected 44.1 kHz")
            y = reabeat.mono(x.astype(float), rate)
            pcm = np.clip(np.rint(y), -32768, 32767).astype("<i2")
            digest.update(pcm.tobytes())
            common = pcm.astype(float) / 32768
            wavfile.write(path, reabeat.RATE, pcm)
            normal = select(onset_events(path, args.role), "normal")
            found = {"BakTune": [2 * e.sample for e in normal]}
            for name, module, src in (
                ("MK", mkslicer, args.mkslicer),
                ("ReaBeat", reabeat, args.reabeat),
            ):
                found[name] = [
                    round(t * rate) for t in module.detect(src, common, reabeat.RATE)
                ]
            return {
                name: {
                    role: [(p, False) for p in preds] if role == args.role else []
                    for role in paths
                }
                for name, preds in found.items()
            }

        with (
            patch.object(enst, "engine", measure),
            patch.object(enst, "TOLERANCES", TOLERANCES),
        ):
            data = enst.run(args.root, False, drummer)
    return digest.hexdigest(), {
        (name, ms): data["pooled"][name][ms][args.role]
        for name in DETECTORS
        for ms in TOLERANCES
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--role", choices=enst.ROLES, required=True)
    parser.add_argument("--reabeat", type=Path, required=True)
    parser.add_argument("--mkslicer", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=(1, 2, 3), default=1)
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(run, [args] * 3, enst.DIGESTS))
    print(args.role, json.dumps([digest for digest, _ in rows]))
    for name in DETECTORS:
        for ms in TOLERANCES:
            counts = [data[name, ms] for _, data in rows]
            for group, c in enumerate([sum(counts, Counter()), *counts]):
                print(
                    group,
                    name,
                    ms,
                    *(
                        c[k]
                        for k in (
                            "labels",
                            "tp",
                            "fp",
                            "quiet",
                            "quiet_tp",
                            "simultaneous",
                            "simultaneous_tp",
                        )
                    ),
                    round(200 * c["tp"] / (c["labels"] + c["tp"] + c["fp"]), 2),
                )


if __name__ == "__main__":
    main()
