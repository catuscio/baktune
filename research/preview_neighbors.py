"""Score isolated automatic proposals with quiet neighbours on linked mics.

Use an empty HOME and point PYTHONPATH at one source tree per run.
The server calls the registered handlers directly. No browser or audio leaves
the temporary directory. Pooled counts are engineering checks on synthetic
bursts, not listener judgements.
"""

import argparse
import hashlib
import itertools
import json
import os
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np


class Local(dict):
    def tool(self):
        def register(fn):
            self[fn.__name__] = fn
            return fn

        return register


def source(seed, rate, offset, gap, strength):
    rng = np.random.default_rng(seed)
    pcm = rng.normal(0, 0.004, (2 * rate, 3))
    target = round((1 + offset / 1000) * rate)
    for frame, channel in [(target, 0), (rate, 2)]:
        pcm[frame : frame + 800, channel] += rng.uniform(-0.7, 0.7, 800) * np.exp(
            -np.arange(800) / 280
        )
    for at, n, frequency, gain in [
        (rate // 2, rate // 20, 250, 0.84),
        (target + round(gap * rate / 1000), rate // 100, 14100, strength),
    ]:
        pcm[at : at + n, 1] += (
            gain * np.sin(2 * np.pi * frequency * np.arange(n) / rate) * np.hanning(n)
        )
    return pcm.astype("f"), target, at


def case(root, rate, data, target, hat):
    from delivery import render_performance
    from performance_bridge import register_performance
    from studio import audio_io
    from track_index import TrackIndex, identity

    inputs = root / "source"
    inputs.mkdir()
    ids = []
    for i, name in enumerate(("snare", "hat", "backing")):
        path = inputs / (name + ".wav")
        audio_io.write(path, data[:, i], rate, subtype="FLOAT")
        ids.append(identity(path))
    jobs = itertools.count()

    def fresh():
        job = root / str(next(jobs))
        job.mkdir()
        return job

    wet = []

    def host(studio, verify):
        verify()
        plan = json.loads((studio.parent / "plan.json").read_bytes())
        edits = plan["sections"]["1"]["versions"]["B"]
        wet.append(render_performance(data[:, :2].astype(float), edits))
        return "local"

    server = Local()
    register_performance(
        server, TrackIndex(inputs), fresh, lambda _locale: {"locale": "en"}, host
    )
    inputs_spec = {
        "instrument": "drums",
        "bpm": 120,
        "recordings": ids[:2],
        "roles": ["snare", "hat"],
        "reference": ids[2],
        "confirmed": True,
    }
    screen = server["screen_performance"](**inputs_spec)
    page = server["performance_events"](screen["id"], 1, 1, limit=128)
    rows = [dict(zip(page["columns"], r, strict=True)) for r in page["rows"]]
    hit = next(
        (
            row
            for row in rows
            if row["source"] == "snare1" and abs(row["sample"] - target) <= rate * 0.005
        ),
        None,
    )
    marker = next(
        (
            row
            for row in rows
            if row["source"] == "hat1" and abs(row["sample"] - hat) <= rate * 0.010
        ),
        None,
    )
    counts = Counter(total=1, detected=int(marker is not None))
    if not hit or not hit["suggested_samples"]:
        return counts
    counts["proposed"] = 1
    counts["with_marker"] = int(marker is not None)
    response = server["preview_performance"](
        **inputs_spec, first=1, last=1, bar=1, beat=3, sample=hit["sample"]
    )
    if not wet:
        if response["status"] != "keep":
            raise ValueError("Missing audio without a hold")
        return counts
    if response["quality"]["B"]["status"] != "PASS":
        raise ValueError("Unverified playback")
    counts["pass"] = 1
    counts["pass_with_marker"] = int(marker is not None)
    segment = slice(hat, hat + rate // 100)
    changed = not np.array_equal(data[segment, 1], wet[0][segment, 1])
    counts["changed"] = int(changed)
    counts["changed_with_marker"] = int(changed and marker is not None)
    counts["dry_neighbour"] = int(not changed)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=233)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()
    sums = {}
    digest = hashlib.sha256()
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["HOME"] = tmp
        for rate, offset, direction, level, gap in itertools.product(
            (44100, 48000),
            (-16, 16),
            (-1, 1),
            (0.025, 0.040) if args.quiet else (0.07, 0.16),
            (56, 58, 65, 78, 90, 110, 140),
        ):
            data, t, h = source(args.seed, rate, offset, direction * gap, level)
            digest.update(memoryview(data))
            with tempfile.TemporaryDirectory(dir=tmp) as d:
                group = "close" if gap <= 90 else "separated"
                stats = case(Path(d).resolve(), rate, data, t, h)
                sums.setdefault(group, Counter()).update(stats)
    print(json.dumps({"seed": args.seed, "sha256": digest.hexdigest(), "groups": sums}))


if __name__ == "__main__":
    main()
