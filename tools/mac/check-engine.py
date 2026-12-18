"""Offline engine restart and fault test. Pass a built .app or use the local venv.

Default: 100 restarts plus one forced termination and cold recovery. --hours 8
adds a long-lived worker load test with periodic RSS samples and restart checks.
"""

import argparse
import asyncio
import hashlib
import json
import math
import os
import resource
import sqlite3
import statistics
import sys
import tempfile
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Fault injection belongs only in this developer harness. Stop inside the actual
# scan request at wav_files, before the WAV inventory can finish or reply.
STOP = """
import os, runpy, signal, sys
sys.path.insert(0, os.path.dirname(sys.argv[1]))
sys.argv = sys.argv[1:]
def pause(frame, event, arg):
    if event == "call" and frame.f_code.co_name == "wav_files":
        sys.setprofile(None)
        os.write(2, b"scan-active\\n")
        os.kill(os.getpid(), signal.SIGSTOP)
sys.setprofile(pause)
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def digest(path):
    return hashlib.sha256(path.read_bytes()).digest()


def measure(values):
    return {
        "median_ms": round(statistics.median(values) * 1000, 2),
        "p95_ms": round(sorted(values)[math.ceil(len(values) * 0.95) - 1] * 1000, 2),
        "max_ms": round(max(values) * 1000, 2),
    }


async def run(args, home):
    if args.app:
        res = args.app.resolve(strict=True) / "Contents/Resources"
        python = res / "runtime/bin/python3"
        script = res / "source/scripts/desktop_worker.py"
    else:
        python = ROOT / ".venv/bin/python"
        script = ROOT / "scripts/desktop_worker.py"
    song = home / "Test Song"
    song.mkdir()
    source = song / "Snare.wav"
    with wave.open(str(source), "wb") as w:
        w.setparams((1, 3, 48000, 0, "NONE", ""))
        w.writeframes(bytes(48000 * 3))
    original = digest(source)
    env = {
        "HOME": str(home),
        "CFFIXED_USER_HOME": str(home),
        "TMPDIR": str(home),
        "LANG": "en_US.UTF-8",
        "PATH": "/usr/bin:/bin",
    }
    starts, scans, warm = [], [], []
    peak = 0
    diagnostics = sys.platform == "darwin"
    if diagnostics:
        env["BAKTUNE_HOST_PID"] = str(os.getpid())

    async def cycle(*, fault=False, seconds=0):
        nonlocal peak
        start = time.monotonic()
        child = await asyncio.create_subprocess_exec(
            python,
            "-EsB",
            "-u",
            "-X",
            "utf8",
            *(["-c", STOP] if fault else []),
            script,
            "--ipc-v1",
            *(["--diagnostics"] if diagnostics else []),
            cwd=home,
            env=env,
            process_group=0 if diagnostics else None,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            if child.stdout is None or child.stdin is None or child.stderr is None:
                raise RuntimeError("Missing worker pipe")
            ready = await asyncio.wait_for(child.stdout.readline(), 15)
            if not ready or json.loads(ready) != {"ready": 1}:
                raise RuntimeError("Engine startup failed")
            if not fault:
                starts.append(time.monotonic() - start)
            deadline = time.monotonic() + seconds
            seq = 0
            while True:
                seq += 1
                begin = time.monotonic()
                request = [seq, {"action": "scan", "folder": str(song)}]
                child.stdin.write(json.dumps(request).encode() + b"\n")
                if fault:
                    marker = await asyncio.wait_for(child.stderr.readline(), 20)
                    if marker != b"scan-active\n":
                        raise RuntimeError("Fault point not reached")
                    child.kill()
                    await asyncio.wait_for(child.wait(), 5)
                    if await child.stdout.read() or child.returncode != -9:
                        raise RuntimeError("Expected a killed request without a reply")
                    return
                reply = await asyncio.wait_for(child.stdout.readline(), 20)
                key, data = json.loads(reply)
                if key != seq or data["tracks"][0]["frames"] != 48000:
                    raise RuntimeError("Wrong response or damaged track")
                if seq == 1:
                    scans.append(time.monotonic() - start)
                else:
                    warm.append(time.monotonic() - begin)
                if time.monotonic() >= deadline:
                    break
                await asyncio.sleep(1)
            child.stdin.close()
            if await asyncio.wait_for(child.wait(), 5) != 0:
                raise RuntimeError("Engine did not close cleanly")
        finally:
            if child.returncode is None:
                child.kill()
                await asyncio.wait_for(child.wait(), 5)
            peak = max(peak, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)

    await cycle(fault=True)
    await cycle()
    for _ in range(args.restarts):
        await cycle()
    soak_until = time.monotonic() + args.hours * 3600
    while soak_until > time.monotonic():
        await cycle(seconds=min(900, soak_until - time.monotonic()))
        print(
            f"{len(scans)} clean sessions, {len(warm)} warm scans, "
            f"{max(0, soak_until - time.monotonic()):.0f}s left",
            file=sys.stderr,
            flush=True,
        )
    if digest(source) != original:
        raise RuntimeError("Source changed")
    rows = None
    if diagnostics:
        db = home / "Library/Application Support/BakTune/Diagnostics/engine.sqlite3"
        conn = sqlite3.connect(db.resolve(strict=True).as_uri() + "?mode=ro", uri=True)
        try:
            if conn.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise RuntimeError("Diagnostics store failed its integrity check")
            rows = conn.execute("SELECT count(*) FROM events").fetchone()[0]
            if rows != min(256, len(scans) + len(warm)):
                raise RuntimeError("Unexpected diagnostics retention")
        finally:
            conn.close()
    print(
        json.dumps(
            {
                "runtime": "app" if args.app else "venv",
                "restarts": args.restarts,
                "recovered_scan_ms": round(scans[0] * 1000, 2),
                "handshake": measure(starts),
                "cold_scan": measure(scans),
                "warm_scan": measure(warm) if warm else None,
                "warm_count": len(warm),
                "clean_sessions": len(scans),
                "diagnostic_rows": rows,
                "peak_child_rss_mib": round(
                    peak / (1024**2 if sys.platform == "darwin" else 1024), 2
                ),
                "source_intact": True,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path, nargs="?")
    parser.add_argument("--restarts", type=int, default=100)
    parser.add_argument("--hours", type=float, default=0)
    options = parser.parse_args()
    if not 0 <= options.hours <= 24 or not 0 <= options.restarts <= 1000:
        parser.error("Use 0–24 hours and 0–1000 restarts.")
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(run(options, Path(tmp).resolve()))
