"""Matched mono detector cores and extra-microphone repeat rescue."""

import argparse
import hashlib
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import mkslicer
import numpy as np
import reabeat
import snare_bank as bank
from scipy.io import wavfile
from snare_confirm import RATE, score

from analyze import onset_events
from core.onsets import select


def rescue(main, second, bottom):
    """Require one unambiguous bottom witness and no near-duplicate."""
    result = list(main)
    for p in second:
        if any(abs(p - t) < round(0.014 * RATE) for t in result):
            continue
        if not any(0 < p - t <= round(0.112 * RATE) for t in main):
            continue
        if sum(abs(p - t) <= round(0.002 * RATE) for t in bottom) == 1:
            result.append(p)
    return sorted(result)


def run(args):
    digest = hashlib.sha256()
    totals = defaultdict(Counter)
    library = bank.library(args.root)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "snare.wav"
        for kind, labels, x in bank.clips(library, args.drum):
            found = []
            common = None
            for i in range(3):
                raw = reabeat.mono(x[:, i].astype(float), RATE)
                pcm = np.clip(np.rint(raw), -32768, 32767).astype("<i2")
                digest.update(pcm.tobytes())
                if i == 0:
                    common = pcm.astype(float) / 32768
                wavfile.write(path, reabeat.RATE, pcm)
                obs = select(onset_events(path, "snare"), "normal")
                found.append([2 * event.sample for event in obs])
            methods = {"dsp": found[0], "rescue": rescue(*found)}
            for detector, src in ((reabeat, args.reabeat), (mkslicer, args.mkslicer)):
                if src and common is not None:
                    methods[detector.__name__] = [
                        round(t * RATE)
                        for t in detector.detect(src, common, reabeat.RATE)
                    ]
            for name, pred in methods.items():
                stats = score(labels[0], pred, 5)
                for group in ("all", kind):
                    totals[name, group].update(stats)
    print(args.drum, digest.hexdigest())
    for (name, kind), row in sorted(totals.items()):
        print(
            name,
            kind,
            *(row[k] for k in ("targets", "matched", "fp", "soft", "soft_matched")),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--drum", type=int, choices=(0, 1), required=True)
    parser.add_argument("--reabeat", type=Path)
    parser.add_argument("--mkslicer", type=Path)
    run(parser.parse_args())
