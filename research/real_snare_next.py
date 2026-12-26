"""CC0 Virtuosity Drums. Local files only, one independent detector run per clip."""

import argparse
import hashlib
import json
import tempfile
from collections import Counter, defaultdict
from importlib import import_module
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from analyze import events

RATE = 48000
DIGEST = "3dbe7b43672114ec294dea662ce6a7320826b978364776e805d6b9d569846223"
TOLS = (2, 5, 10)


def library(root):
    sf = import_module("soundfile")
    paths = sorted(root.glob("*.flac"))
    digest = hashlib.sha256()
    for p in paths:
        digest.update(p.name.encode() + b"\0" + p.read_bytes())
    if len(paths) != 296 or digest.hexdigest() != DIGEST:
        raise ValueError("Expected the 296 original Virtuosity Drums FLACs")
    drums = []
    spill = []
    for path in paths:
        if not path.name.startswith("snaremic_"):
            continue
        near, r = sf.read(path)
        room, rr = sf.read(path.with_name(path.name.replace("snaremic_", "room_")))
        if r != RATE or rr != RATE or near.ndim != 1 or room.shape != (len(near), 2):
            raise ValueError("Invalid paired microphones")
        gain = abs(near).max()
        direct = near / gain
        edge = int(np.argmax(abs(direct) >= 0.10))
        kind = path.name.split("_")[1]
        pool = drums if kind == "snare" else spill
        pool.append((kind, edge, direct, room.mean(axis=1) / gain))
    return drums, spill


def schedule(drums, spill):
    rng = np.random.default_rng(603947)
    order = rng.permutation(len(drums))
    for i, index in enumerate(order):
        hit = drums[index]
        other = drums[order[(i + 1) % len(order)]]
        at = RATE // 5 + int(rng.integers(96))
        yield "single", [(at, hit, 1)]
        for kind, gap, gain, lead in (
            ("close", (14, 20, 26, 32, 38)[i % 5], 0.7, 1),
            ("grace", (18, 24, 30, 36)[i % 4], 1, 0.20),
            ("quiet", (26, 42, 58, 74, 90)[i % 5], (0.10, 0.18, 0.30)[i % 3], 1),
        ):
            yield kind, [(at, hit, lead), (at + gap * 48, other, gain)]
        if i < len(spill):
            bleed = (
                at + 48 * (36, 60, 84, 108)[i % 4],
                spill[i],
                (0.06, 0.16, 0.28)[i % 3],
            )
            yield "spill", [(at, hit, 1), bleed]
            yield "spill_quiet", [(at, hit, 1), bleed, (at + 48 * 147, other, 0.20)]


def render(notes, wet):
    n = max(t - s[1] + len(s[2]) for t, s, _ in notes)
    y = np.zeros(n + RATE // 10)
    for t, (_, edge, direct, room), gain in notes:
        start = t - edge
        y[start : start + len(direct)] += gain * (direct + wet * room)
    return np.rint(y * (28000 / abs(y).max())).astype("<i2")


def count(notes, found, tolerance):
    # All target windows are disjoint at ±5 ms. Above that, pair the earliest
    # feasible target first and never reuse a detection.
    margin = round(RATE * tolerance / 1000)
    remaining = list(found)
    result = Counter(clips=1, predicted=len(found))
    for t, (kind, *_), gain in notes:
        if kind != "snare":
            continue
        tag = "quiet" if gain <= 0.3 else "strong"
        result[tag] += 1
        hit = next((p for p in remaining if abs(p - t) <= margin), None)
        if hit is not None:
            remaining.remove(hit)
            result[tag + "_matched"] += 1
    result["fp"] += len(remaining)
    result["late_fp"] += sum(p > notes[-1][0] + RATE // 100 for p in remaining)
    result["spill_fp"] += sum(
        any(k != "snare" and abs(p - t) <= margin for t, (k, *_), _ in notes)
        for p in remaining
    )
    return result


def score(c):
    tp = c["strong_matched"] + c["quiet_matched"]
    n = c["strong"] + c["quiet"]
    return {**c, "tp": tp, "fn": n - tp, "f1": 2 * tp / (n + c["predicted"])}


def run(root):
    drums, spill = library(root)
    results = defaultdict(lambda: defaultdict(Counter))
    digest = hashlib.sha256()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "snare.wav"
        for mix, wet in (("close", 0), ("room", 0.5)):
            for case, notes in schedule(drums, spill):
                pcm = render(notes, wet)
                digest.update(pcm.tobytes())
                wavfile.write(path, RATE, pcm)
                found = sorted(round(t * RATE) for t, _ in events(path, "snare"))
                for tol in TOLS:
                    row = count(notes, found, tol)
                    keys = [f"{mix}/{case}", mix, "all"]
                    if case in {"quiet", "close", "grace"}:
                        gap = (notes[1][0] - notes[0][0]) // 48
                        keys.append(f"gap/{case}/{gap}ms")
                    if case == "quiet":
                        keys.append(f"gain/quiet/{notes[1][2]}")
                    for key in keys:
                        results[key][tol].update(row)
    return {
        "input_sha256": digest.hexdigest(),
        "scores": {
            k: {t: score(v) for t, v in item.items()} for k, item in results.items()
        },
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    print(json.dumps(run(cli.parse_args().root), indent=2))
