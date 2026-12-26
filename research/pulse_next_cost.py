"""Time only the incremental spectral comb on existing microphone windows."""

import argparse
import tempfile
from collections import Counter
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

import numpy as np
from pulse_next import guitarset

from core import pulse
from tempo_estimate import estimate
from track_index import TrackIndex


def measure(paths):
    original = pulse._comb
    elapsed = []
    counts = Counter()

    def timed(*args):
        start = perf_counter_ns()
        answer = original(*args)
        elapsed.append((perf_counter_ns() - start) * 1e-6)
        if answer:
            if len(answer) != 2:
                raise AssertionError("Unexpected new singleton")
            counts["extra"] += 1
        return answer

    with (
        tempfile.TemporaryDirectory() as folder,
        patch("core.pulse._comb", timed),
        patch("tempo_estimate.runtime.beats", return_value=None),
    ):
        root = Path(folder).resolve()
        for batch, path in enumerate(paths):
            for group, bpm, wav in guitarset(
                path, batch == 1, test=batch == 2, confirm=batch == 3
            ):
                (root / "guitar.wav").write_bytes(wav)
                start = perf_counter_ns()
                result = estimate(TrackIndex(root))
                counts["total_ns"] += perf_counter_ns() - start
                counts["n"] += 1
                if result.candidates:
                    counts[group] += any(
                        abs(v / bpm - 1) <= 0.03 for v in result.candidates
                    )
    print(dict(counts))
    print(
        "calls, total ms, p50/p95 ms, amortized ms",
        len(elapsed),
        sum(elapsed),
        np.percentile(elapsed, [50, 95]),
        sum(elapsed) / counts["n"],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs=4)
    measure(parser.parse_args().paths)
