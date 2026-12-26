"""Pair-only before/after audit on verified GuitarSet ZIP members. No models."""

import argparse
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

import numpy as np
from pulse_next import guitarset, tally
from scipy.ndimage import maximum_filter1d

from core import pulse
from studio import audio_io
from tempo_estimate import estimate
from track_index import TrackIndex


def energy_first(path, options):
    """Exploratory reranking only. Re-read windows even for the early exits."""
    if len(options) != 2:
        return options[0] if options else None
    bands = []
    with audio_io.reader(path) as stream:
        sr = stream.samplerate
        duration = len(stream) / sr
        width = min(16, duration)
        count = min(3, int(duration // width))
        for i in range(count):
            start = (i + 0.5) * duration / count - width / 2
            stream.seek(round(start * sr))
            x = stream.read(round(width * sr), dtype="float32", always_2d=True)
            novelty = pulse._novelty(x, sr)
            if novelty:
                _, envelopes, dt = novelty
                bands.append(pulse._modulation(envelopes, dt))
    if not bands:
        return options[0]
    local = maximum_filter1d(np.mean(bands, axis=(0, 1)), size=5)
    return max(
        options, key=lambda v: sum(local[round(2 * v * k)] ** 2 for k in (1, 2, 3, 4))
    )


def assess(c, target, options, first):
    tally(c, target, options)
    if not options:
        return
    old = abs(options[0] / target - 1) <= 0.03000001
    new = abs(first / target - 1) <= 0.03000001
    c["first"] += int(old)
    c["harmonic_first"] += int(new)
    c["lost"] += int(old and not new)
    c["gained"] += int(new and not old)
    c["octave"] += int(
        any(abs(v / target / j - 1) <= 0.03000001 for v in options for j in (0.5, 1, 2))
    )


def run(paths, crop, before):
    branch = pulse._divisions
    elapsed = []
    extra = ()

    def timed(*args):
        nonlocal extra
        start = perf_counter_ns()
        extra = () if before else branch(*args)
        elapsed.append((perf_counter_ns() - start) * 1e-6)
        return extra

    with (
        tempfile.TemporaryDirectory() as tmp,
        patch("tempo_estimate.runtime.beats", return_value=None),
        patch("core.pulse._divisions", timed),
        patch(
            "tempo_estimate.metrical_choice",
            (lambda _w, _p, _b, tempo: (tempo,)) if before else pulse.metrical_choice,
        ),
    ):
        root = Path(tmp).resolve()
        wav = root / "guitar.wav"
        counts = defaultdict(Counter)
        for batch, path in enumerate(paths):
            for _, target, raw in guitarset(path, batch=batch):
                wav.write_bytes(raw)
                if crop:
                    x, r = audio_io.read(wav, always_2d=True, dtype="float32")
                    start = max(0, (len(x) - 16 * r) // 2)
                    audio_io.write(wav, x[start : start + 16 * r], r, subtype="PCM_16")
                extra = ()
                out = estimate(TrackIndex(root))
                if extra and (
                    out.candidates != extra
                    or len(extra) != 2
                    or out.bpm
                    or out.downbeat
                ):
                    raise AssertionError("A new reading must stay ambiguous")
                first = energy_first(wav, out.candidates)
                for key in (
                    batch,
                    "all",
                    "dev" if batch < 4 else "later",
                    "new" if extra else "outside_divisions",
                ):
                    assess(counts[key], target, out.candidates, first)
                    counts[key]["cues"] += bool(out.downbeat)
        for key, c in counts.items():
            print(key, dict(c))
        print(
            "calls, p50/p95 ms, amortized ms",
            len(elapsed),
            np.percentile(elapsed, [50, 95]),
            sum(elapsed) / counts["all"]["n"],
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs=6)
    parser.add_argument("--crop", action="store_true")
    parser.add_argument(
        "--before",
        action="store_true",
        help="Disable the subdivision and weak singleton checks",
    )
    args = parser.parse_args()
    run(args.paths, args.crop, args.before)
