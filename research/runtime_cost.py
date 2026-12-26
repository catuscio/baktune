"""Compare local arm64 bundles in alternating order using identical synthetic PCM.

Example: python research/runtime_cost.py old.app candidate.app --minutes 15
Each process has an empty home and an isolated bundled interpreter. Elapsed
time includes interpreter startup and Python imports for the initial call.
Use --bridge for the guided FastMCP handler. Repeat reports there are quick
enough to warrant the median of 31 calls within each process.
"""

import argparse
import hashlib
import json
import resource
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def _digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def _size(path):
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def _bundle(app):
    res = app / "Contents/Resources"
    return res / "runtime/bin/python3", res / "source/scripts"


def _validate(app):
    python, scripts = _bundle(app)
    if not python.is_file() or not (scripts / "analyze.py").is_file():
        raise ValueError(f"Expected a built BakTune.app under {app.name}")
    subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
    return {
        "app_bytes": _size(app),
        "runtime_bytes": _size(python.parents[1]),
        "native_bytes": _size(app / "Contents/MacOS"),
        "code": _digest(scripts / "analyze.py")[:12],
    }


def _child(scripts, folder, started, bridge):
    sys.path.insert(0, scripts)
    import analyze
    from models import registry

    if registry.active():
        raise RuntimeError("Unexpected model activation")
    root = Path(folder).resolve()
    config = root / "config.json"
    settings = json.loads(config.read_text())
    if bridge:
        import asyncio

        with asyncio.Runner() as runner:
            runner.run(_screen(root, settings, started))
        return
    cache = analyze.attack_cache()
    result = {}
    for stage, bpm in (("initial", 120), ("repeat", 120), ("regrid", 137)):
        config.write_text(json.dumps({**settings, "bpm": bpm}))
        report = root / stage
        wall = time.perf_counter()
        cpu = time.process_time()
        analyze.analyze(config, report, cache=cache, announce=False)
        stop, used = time.perf_counter(), time.process_time()
        result[stage] = {
            "wall_ms": 1000 * (stop - (started if stage == "initial" else wall)),
            "engine_ms": 1000 * (stop - wall),
            "cpu_ms": 1000 * (used if stage == "initial" else used - cpu),
            "peak_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20,
            "hits": _digest(report / "hits.csv"),
            "summary": _digest(report / "summary.json"),
            "events": json.loads((report / "summary.json").read_bytes())["candidates"],
        }
    for name in ("hits", "summary"):
        if result["repeat"][name] != result["initial"][name]:
            raise RuntimeError("Cached report changed")
    print(json.dumps(result))


async def _screen(root, settings, started):
    """Time the same path the agent uses, excluding external transport and UI."""
    from mcp_server import bridge
    from track_index import identity

    items = [
        (role, Path(p).resolve())
        for role, paths in settings["tracks"].items()
        for p in paths
    ]
    source = items[0][1].parent
    output = root / "jobs"
    server = bridge(source, output, session=root)
    request = {
        "instrument": "drums",
        "confirmed": True,
        "roles": [role for role, _ in items],
        "recordings": [identity(p) for _, p in items],
    }
    result = {}
    initial = None
    for stage, bpm in (("initial", 120), ("repeat", 120), ("regrid", 137)):
        calls = 31 if stage == "repeat" else 1
        durations, budgets = [], []
        report = {}
        stop = started
        for _ in range(calls):
            wall, cpu = time.perf_counter(), time.process_time()
            response = await server.call_tool(
                "screen_performance", {**request, "bpm": bpm}
            )
            stop, used = time.perf_counter(), time.process_time()
            durations.append(stop - wall)
            budgets.append(used if stage == "initial" else used - cpu)
            if not isinstance(response, tuple):
                raise RuntimeError("Expected structured screen result")
            report = response[1]
            if stage == "repeat" and report != initial:
                raise RuntimeError("Repeated agent report changed")
        if stage == "initial":
            initial = report
        if stage == "regrid" and initial and report["id"] == initial["id"]:
            raise RuntimeError("A different grid reused the same report")
        folder = output / report["id"] / "report"
        result[stage] = {
            "calls": calls,
            "wall_ms": 1000
            * (stop - started if stage == "initial" else statistics.median(durations)),
            "engine_ms": 1000 * statistics.median(durations),
            "cpu_ms": 1000 * statistics.median(budgets),
            "peak_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20,
            "hits": _digest(folder / "hits.csv"),
            "summary": _digest(folder / "summary.json"),
            "events": report["candidates"],
        }
    print(json.dumps(result))


def _quality(report, labels):
    """Score outside the timed child. Count each scheduled close voice once."""
    import csv
    from collections import defaultdict

    from drum_cost import RATE

    voices = defaultdict(list)
    with report.open(encoding="utf-8-sig", newline="") as data:
        for row in csv.DictReader(data):
            voices[row["source"].rstrip("0123456789")].append(int(row["sample"]))
    scores = {}
    for role in sorted(set(labels) | set(voices)):
        points = sorted(voices[role])
        truth = labels.get(role, [])
        row = {"targets": len(truth), "markers": len(points)}
        for ms in (5, 20):
            radius = int(ms * RATE / 1000)
            i = matches = 0
            for t in truth:
                while i < len(points) and points[i] < t - radius:
                    i += 1
                if i < len(points) and points[i] <= t + radius:
                    i += 1
                    matches += 1
            row[f"matched_{ms}ms"] = matches
        scores[role] = row
    return scores


def compare(apps, minutes, channels, repetitions, bridge=False):
    from drum_cost import source

    output = [_validate(app) for app in apps]
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        labels = source(root, minutes, channels)
        spec = json.loads((root / "config.json").read_bytes())
        files = sorted(root.glob("mic*.wav"))
        inputs = [_digest(p) for p in files]
        for repeat in range(repetitions):
            order = list(range(len(apps)))
            if repeat % 2:
                order.reverse()
            for i in order:
                python, scripts = _bundle(apps[i])
                with tempfile.TemporaryDirectory(dir=root) as run:
                    config = Path(run) / "config.json"
                    # Absolute paths keep the two output digests comparable.
                    config.write_text(
                        json.dumps(
                            {
                                **spec,
                                "tracks": {
                                    role: [str(root / name) for name in names]
                                    for role, names in spec["tracks"].items()
                                },
                            }
                        )
                    )
                    env = {"HOME": run, "PATH": "/usr/bin:/bin"}
                    cmd = [
                        python,
                        "-EsB",
                        Path(__file__).resolve(),
                        "--child",
                        scripts,
                        run,
                    ]
                    stats = json.loads(
                        subprocess.check_output(
                            [
                                *cmd,
                                str(time.perf_counter()),
                                "bridge" if bridge else "engine",
                            ],
                            cwd=run,
                            env=env,
                            timeout=600,
                        )
                    )
                    trials = output[i].setdefault("trials", [])
                    if not trials and not bridge:
                        output[i]["quality"] = _quality(
                            Path(run) / "initial/hits.csv", labels
                        )
                    for stage, row in stats.items():
                        if trials and any(
                            row[k] != trials[0][stage][k] for k in ("hits", "summary")
                        ):
                            raise RuntimeError(f"Non-reproducible output in {stage}")
                    trials.append(stats)
        if inputs != [_digest(p) for p in files]:
            raise RuntimeError("Changed synthetic recording")
    for bundle in output:
        bundle["median"] = {
            stage: {
                metric: round(
                    statistics.median(t[stage][metric] for t in bundle["trials"]), 3
                )
                for metric in ("wall_ms", "engine_ms", "cpu_ms", "peak_mib", "events")
            }
            for stage in ("initial", "repeat", "regrid")
        }
    return {
        "path": "screen_performance" if bridge else "analyze",
        "minutes": minutes,
        "channels": channels,
        "inputs": inputs,
        "builds": output,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("app", nargs="+", type=Path)
    cli.add_argument("--minutes", type=int, choices=(1, 5, 15), default=1)
    cli.add_argument("--channels", type=int, choices=(2, 6, 12), default=12)
    cli.add_argument("--repetitions", type=int, choices=range(1, 10), default=3)
    cli.add_argument("--bridge", action="store_true")
    args = cli.parse_args()
    print(
        json.dumps(
            compare(
                [p.resolve(strict=True) for p in args.app],
                args.minutes,
                args.channels,
                args.repetitions,
                args.bridge,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        _child(sys.argv[2], sys.argv[3], float(sys.argv[4]), sys.argv[5] == "bridge")
    else:
        main()
