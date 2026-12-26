"""Group paired guitar comparisons using verified recordings and local Lua cores."""

import argparse
import hashlib
import io
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import batched
from pathlib import Path

import mkslicer
import reabeat
from precise_guitar import measured, recordings

from evaluate_onsets import pair
from studio import audio_io


def score(item):
    player, kind, body, rate, _, truth, mk, rb = item
    x, sr = audio_io.read(io.BytesIO(body), always_2d=True)
    if x.shape[1] != 1 or rate != sr or not 0 <= truth[0] <= truth[-1] < len(x) / sr:
        raise ValueError("Unexpected source layout or annotation")
    buf = io.BytesIO()
    audio_io.write(buf, reabeat.mono(x[:, 0], rate), reabeat.RATE, subtype="PCM_24")
    common = buf.getvalue()
    y, r = audio_io.read(io.BytesIO(common))
    if y.ndim != 1 or r != reabeat.RATE:
        raise ValueError("Expected mono comparison clock")
    points = {
        "BakTune": measured(common, r),
        "MK": mkslicer.detect(mk, y, r),
        "MK-fixed": mkslicer.detect(mk, y, r, fixed=True),
        "ReaBeatDetective": reabeat.detect(rb, y, r),
    }
    counts = {}
    for name, found in points.items():
        counts[name] = Counter(
            files=1,
            truth=len(truth),
            markers=len(found),
            tp5=len(pair(truth, sorted(found), 5)),
            tp20=len(pair(truth, sorted(found), 20)),
        )
    return player, kind, hashlib.sha256(common).digest(), counts


def run(args):
    jobs = (
        (*record, args.mkslicer, args.reabeat)
        for split in ("test", "test-rest")
        for record in recordings(args.root, split, args.root / "audio.zip")
    )
    groups = defaultdict(Counter)
    digest = hashlib.sha256()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        # Avoid queueing the entire PCM archive on Python 3.12.
        results = (
            entry
            for batch in batched(jobs, 2 * args.workers)
            for entry in pool.map(score, batch)
        )
        for player, kind, key, counts in results:
            digest.update(key)
            for group in ("all", f"player{player}", kind):
                for name, c in counts.items():
                    groups[group, name].update(c)
    if groups["all", "BakTune"]["files"] != 335:
        raise ValueError("Expected both held-out splits")
    print(digest.hexdigest())
    for (group, name), c in sorted(groups.items()):
        den = c["truth"] + c["markers"]
        print(
            group,
            name,
            c["files"],
            c["truth"],
            c["markers"],
            c["tp5"],
            c["tp20"],
            *[round(200 * c[k] / den, 3) for k in ("tp5", "tp20")],
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--mkslicer", type=Path, required=True)
    p.add_argument("--reabeat", type=Path, required=True)
    p.add_argument("--workers", type=int, default=3)
    run(p.parse_args())
