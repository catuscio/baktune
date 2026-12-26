"""Matched PCM24 bass onset cores on local IDMT and FiloBass audio."""

import argparse
import hashlib
import io
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import mkslicer
import reabeat
from bass_change import FINAL
from bass_next import recorded

from evaluate_onsets import pair
from performance_analysis import _measure
from studio import audio_io

TOLS = (5, 20, 50)


def inputs(root, idmt):
    with ZipFile(idmt / "bass.zip") as archive:
        for i in range(1, 18):
            events = ET.fromstring(archive.read(f"annotation/{i:03d}.xml")).findall(
                ".//event"
            )
            truth = sorted(float(a.findtext("onsetSec", "")) for a in events)
            fs = all(a.findtext("excitationStyle") == "FS" for a in events)
            yield (
                ("IDMT", "FS" if fs else "other"),
                io.BytesIO(archive.read(f"audio/{i:03d}.wav")),
                truth,
            )
    for _, path, truth in recorded(None, root / "bass-change/last", FINAL):
        yield ("FiloBass",), path, [t - 120 for t in truth if 120 <= t < 180]


def score(job):
    root, groups, path, truth = job
    with audio_io.reader(path) as stream:
        r = stream.samplerate
        n = len(stream)
        if "FiloBass" in groups:
            if n < 180 * r:
                raise ValueError("Truncated FiloBass stem")
            stream.seek(120 * r)
            n = 60 * r
        wave = stream.read(n, always_2d=True)
    buf = io.BytesIO()
    audio_io.write(
        buf, reabeat.mono(wave.mean(axis=1), r), reabeat.RATE, subtype="PCM_24"
    )
    data = buf.getvalue()
    x, rate = audio_io.read(io.BytesIO(data))
    points = _measure(io.BytesIO(data), 100, None, "bass", "finger")[0]
    found = {
        "BakTune": [p / rate for p in points],
        "MK": mkslicer.detect(root / "p13/mkslicer.lua", x, rate),
        "ReaBeatDetective": reabeat.detect(root / "p13/reabeat.lua", x, rate),
    }
    results = {}
    for name, markers in found.items():
        counts: Counter[str | int] = Counter(
            files=1, truth=len(truth), found=len(markers)
        )
        for ms in TOLS:
            counts[ms] = len(pair(truth, sorted(markers), ms))
        results[name] = counts
    return groups, hashlib.sha256(data).digest(), results


def run(root, idmt, workers):
    totals = defaultdict(Counter)
    digests = defaultdict(hashlib.sha256)
    jobs = ((root, *row) for row in inputs(root, idmt))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for groups, digest, results in pool.map(score, jobs):
            for group in groups:
                digests[group].update(digest)
                for method, counts in results.items():
                    totals[group, method].update(counts)
    for group, expected in (("FS", 7), ("IDMT", 17), ("other", 10), ("FiloBass", 14)):
        if totals[group, "BakTune"]["files"] != expected:
            raise ValueError("Incomplete group")
        print(group, digests[group].hexdigest())
        for method in ("BakTune", "MK", "ReaBeatDetective"):
            c = totals[group, method]
            print(
                method,
                c["files"],
                c["truth"],
                c["found"],
                *[c[k] for k in TOLS],
                *[round(200 * c[k] / (c["truth"] + c["found"]), 3) for k in TOLS],
            )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("idmt", type=Path)
    cli.add_argument("--workers", type=int, default=3)
    args = cli.parse_args()
    run(args.root, args.idmt, args.workers)
