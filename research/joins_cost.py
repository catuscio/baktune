"""Synthetic placement memory or complete join timing. See joins_cost.md."""

import argparse
import hashlib
import json
import time
import tracemalloc
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

import numpy as np
from joins_transfer import schedules

import adaptive_joins as joins


def probe(split, placement):
    digest = hashlib.sha256()
    metrics = defaultdict(list)
    options = 0
    candidates = joins._candidates
    shortlists = []

    def observe(*args):
        values = candidates(*args)
        shortlists.append(values)
        return values

    for instrument, rate, hits, x, edits in schedules(split):
        x.flags.writeable = False
        args = x, edits, rate, hits, instrument, int(hits[1])
        if placement:
            # Measure temporary allocations after the filter and fade grids
            # are warm. Keep tracing entirely outside the CPU and wall runs.
            selected = joins._placement(*args, [])
            tracemalloc.start()
            try:
                again = joins._placement(*args, [])
                peak = tracemalloc.get_traced_memory()[1]
            finally:
                tracemalloc.stop()
            if selected != again:
                raise ValueError("Non-repeatable placement")
            digest.update(repr(selected).encode())
            metrics[instrument].append([peak])
        else:
            shortlists.clear()
            with patch.object(joins, "_candidates", observe):
                t, cpu = time.perf_counter_ns(), time.process_time_ns()
                selected, audio, report = joins.refine(*args, with_audio=True)
                elapsed = time.process_time_ns() - cpu, time.perf_counter_ns() - t
            metrics[instrument].append(elapsed)
            options += sum(map(len, shortlists))
            digest.update(repr((shortlists, selected, report)).encode())
            digest.update(audio.tobytes())
    return {
        "sha256": digest.hexdigest(),
        "options": options,
        "split": split,
        "mean_peak_MB" if placement else "mean_cpu_wall_ms": {
            key: (np.mean(values, axis=0) / 1e6).round(3).tolist()
            for key, values in metrics.items()
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--split", choices=("dev", "confirm"), default="dev")
    p.add_argument("--placement", action="store_true")
    p.add_argument("--against", type=Path)
    args = p.parse_args()
    result = probe(args.split, args.placement)
    if (
        args.against
        and json.loads(args.against.read_text())["sha256"] != result["sha256"]
    ):
        raise ValueError("Output mismatch")
    print(json.dumps(result, sort_keys=True))
