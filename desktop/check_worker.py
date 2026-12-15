"""Measure RSS of an isolated worker reading two synthetic sections over stdio."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))


def measure(home: Path, reads: int):
    from test_song_review import SongReview

    case = SongReview()
    case.setUp()
    try:
        review = case.prepare()
        with subprocess.Popen(
            [sys.executable, "-EsB", "-u", str(SCRIPTS / "desktop_worker.py")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            env={**os.environ, "HOME": str(home)},
        ) as worker:
            assert worker.stdin and worker.stdout
            started = time.monotonic()
            try:
                for i in range(1, reads + 1):
                    request = {
                        "action": "song_data",
                        "project": case.project,
                        "review": review["review"],
                        "section": 1 + i % 2,
                    }
                    worker.stdin.write(json.dumps(request) + "\n")
                    worker.stdin.flush()
                    response = json.loads(worker.stdout.readline())
                    if (
                        not response.get("audio")
                        or response["saved"] != review["saved"]
                    ):
                        raise ValueError("Missing audio or unexpected decision")
                    if i % 100 == 0 or i == reads:
                        rss = subprocess.check_output(
                            ["/bin/ps", "-o", "rss=", "-p", str(worker.pid)], text=True
                        )
                        print(
                            i,
                            int(rss),
                            "KiB",
                            round(time.monotonic() - started, 2),
                            "s",
                            flush=True,
                        )
            finally:
                worker.stdin.close()
                try:
                    worker.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    worker.kill()
                    raise
            if worker.returncode:
                raise RuntimeError("Worker did not exit cleanly")
    finally:
        case.doCleanups()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reads", type=int, default=1000)
    args = parser.parse_args()
    if args.reads < 2:
        parser.error("At least two reads required")
    with tempfile.TemporaryDirectory() as folder:
        measure(Path(folder), args.reads)
