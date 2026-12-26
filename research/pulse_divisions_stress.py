"""Challenge the dense fallback with rapid accent cycles and competing pulses."""

import argparse
import tempfile
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import numpy as np

from core import pulse
from studio import audio_io
from tempo_estimate import _BPMS, _scores


def probe(seed):
    rate = 16000
    rng = np.random.default_rng(seed)
    t = np.arange(1200) / rate
    note = np.sin(t * 2 * np.pi * 310) * np.exp(-48 * t)

    def train(speed, cycle, level):
        x = np.zeros(16 * rate)
        for j, at in enumerate(np.arange(0.12, 15.90, 60 / speed)):
            i = round((at + rng.normal(0, 0.002)) * rate)
            x[i : i + len(note)] += note * (level if j % cycle else 0.95)
        return x

    c = Counter()
    with (
        tempfile.TemporaryDirectory() as f,
        patch("core.pulse._divisions", wraps=pulse._divisions) as branch,
    ):
        p = Path(f) / "guitar.wav"
        for k in (3, 4, 5, 6, 7, 8, 0):
            for b in rng.uniform(50, 130, 140):
                level = rng.uniform(0.1, 0.8)
                x = (
                    train(b * k, k, level)
                    if k
                    else train(b * 3, 3, level) + train(rng.uniform(150, 265), 2, level)
                )
                audio_io.write(p, x, rate, subtype="FLOAT")
                branch.reset_mock()
                pair = pulse.flux_pairs(p, audio_io.info(p), [], _scores, _BPMS)
                good = any(abs(t / b - 1) <= 0.03 for t in pair)
                if pair:
                    c[
                        k,
                        "new" if branch.called else "existing",
                        ("hit" if good else "miss") if k else "mixed",
                    ] += 1
    print(seed, dict(c))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seeds", type=int, nargs="+")
    for seed in parser.parse_args().seeds:
        probe(seed)
