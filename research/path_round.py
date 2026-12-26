"""Pair a trusted previous quantize module with the current planner."""

import argparse
import tracemalloc
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from random import Random
from statistics import median
from time import perf_counter_ns

from core.quantize import optimize


def main(path):
    spec = spec_from_file_location("base", path)
    assert spec and spec.loader
    base = module_from_spec(spec)
    spec.loader.exec_module(base)
    rng = Random(281)
    for _ in range(1000):
        size = rng.randrange(1, 60)
        samples = sorted(rng.sample(range(size * 30), size))
        options = [
            {
                0: 0,
                **{
                    rng.randrange(-40, 41): rng.choice([0, 1, -1, float("inf")])
                    for _ in range(rng.randrange(6))
                },
            }
            for _ in samples
        ]
        for layer in options:
            layer[0] = 0
        assert base.optimize(samples, options, 48000) == optimize(
            samples, options, 48000
        )
    for step in (20, 4, 1):
        samples = list(range(0, 7200 * 6000, 6000))
        options = [
            {d: rng.random() * 300 for d in (0, 240, 480, 720, 960)}
            if i % step == 0
            else {0: 0.0}
            for i in range(len(samples))
        ]
        times = [[], []]
        runs = (base.optimize, optimize)
        expected = base.optimize(samples, options, 48000)
        for i in range(11):
            for k in (0, 1) if i % 2 else (1, 0):
                t = perf_counter_ns()
                result = runs[k](samples, options, 48000)
                times[k].append((perf_counter_ns() - t) / 1e6)
                assert result == expected
        for k, run in enumerate(runs):
            tracemalloc.start()
            run(samples, options, 48000)
            print(
                step, k, round(median(times[k]), 3), tracemalloc.get_traced_memory()[1]
            )
            tracemalloc.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    main(parser.parse_args().path)
