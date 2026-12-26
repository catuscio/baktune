"""Repeat the same request then change tempo. Disposable home and synthetic WAVs."""

import argparse
import asyncio
import gc
import json
import resource
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path


async def exercise(root):
    from mcp_server import bridge
    from models import registry
    from track_index import identity

    if registry.active() or Path.home().resolve() != root:
        raise RuntimeError("Expected isolated DSP-only home")
    tracks = json.loads((root / "song/config.json").read_bytes())["tracks"]
    items = [
        (role, root / "song" / name) for role, paths in tracks.items() for name in paths
    ]
    jobs = root / "jobs"
    server = bridge(root / "song", jobs, session=root)
    args = {
        "instrument": "drums",
        "confirmed": True,
        "roles": [role for role, _ in items],
        "recordings": [identity(p) for _, p in items],
    }
    times = []
    initial = {}
    for i in range(1061):
        bpm = 120 if i <= 1000 else 120 + (i - 1000) * 0.1
        start = time.perf_counter()
        response = await server.call_tool("screen_performance", {**args, "bpm": bpm})
        times.append(1000 * (time.perf_counter() - start))
        if not isinstance(response, tuple):
            raise RuntimeError("Missing structured response")
        report = response[1]
        if not i:
            initial = report
        elif (i <= 1000 and initial != report) or (
            i > 1000 and initial["id"] == report["id"]
        ):
            raise RuntimeError("Incorrect cache reuse")
        if i in (0, 100, 500, 1000, 1010, 1030, 1060):
            gc.collect()
            wd = sum(p.stat().st_size for p in jobs.rglob("*") if p.is_file())
            print(
                i,
                round(statistics.median(times), 3),
                round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 2),
                len(list(jobs.iterdir())),
                wd,
                flush=True,
            )
            times.clear()


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        sys.path.insert(0, sys.argv[2])
        asyncio.run(exercise(Path.cwd()))
    else:
        from drum_cost import source
        from runtime_cost import _bundle, _validate

        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("app", type=Path)
        app = parser.parse_args().app.resolve()
        _validate(app)
        python, scripts = _bundle(app)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "song").mkdir()
            source(root / "song", 5, 12)
            subprocess.run(
                [python, "-EsB", Path(__file__).resolve(), "--child", scripts],
                cwd=root,
                env={"HOME": str(root), "PATH": "/usr/bin:/bin"},
                check=True,
                timeout=480,
            )
