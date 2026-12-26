"""Two archival CC BY 4.0 snares. Synthetic schedules, native sample dynamics."""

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

RATE = 44100
SOURCES = {
    "drs": (".", "bc17a441b0068e44290a5b609dca69f6e7e602eb618c68e531f369cd470f37ee"),
    "muldjord": (
        "mul",
        "f2fd2bf07a79b88dd8723f138031c78367df83d10b53e2c766101f5ae9e06358",
    ),
}


def load(root, kit):
    sf = import_module("soundfile")
    folder, expected = SOURCES[kit]
    files = sorted((root / folder).glob("*.flac"))
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.name.encode() + b"\0" + path.read_bytes())
    if digest.hexdigest() != expected:
        raise ValueError(f"Unexpected sample set for {kit}")
    head = []
    rim = []
    for path in files:
        if not path.name.endswith("_top.flac"):
            continue
        pair = []
        for p in (path, path.with_name(path.name.replace("_top", "_bottom"))):
            x, rate = sf.read(p)
            if rate != RATE or x.ndim != 1 or not np.max(abs(x)):
                raise ValueError("Expected native 44.1 kHz mono samples")
            pair.append(x)
        (rim if "_rim-" in path.name else head).append(pair)
    head.sort(key=lambda xy: abs(xy[0]).max())
    return head, rim


def phrases(head, rim):
    rng = np.random.default_rng(593410)
    n = len(head)
    slots = {"s": head[: n // 5], "m": head[n // 5 : -(n // 4)], "a": head[-(n // 4) :]}
    for pair in head + rim:
        yield "ring", [(0.18, pair, False)], False
        yield "gate", [(0.18, pair, False)], True
    for i in range(40):
        beat = 60 / (81 + i * 2)
        for name, pattern, times in (
            ("backbeat", "asmsas", [0, 0.25, 0.75, 1.75, 2, 2.25]),
            ("doubles", "amsama", [0, 0.09375, 0.50, 1.0, 1.09375, 2]),
            ("roll", "asmsmsma", np.arange(8) * 0.0625),
            ("crescendo", "ssmmmaa", np.arange(7) * 0.125),
        ):
            onset = 0.15 + rng.uniform(0, 0.025)
            notes = []
            for tag, t in zip(pattern, times, strict=True):
                bank = slots[tag]
                pair = bank[rng.integers(len(bank))]
                notes.append(
                    (onset + t * beat + rng.uniform(-0.003, 0.003), pair, tag == "s")
                )
            yield name, notes, False


def render(notes, mic, gate):
    labels = []
    length = round((notes[-1][0] + 2) * RATE)
    y = np.zeros(length)
    for t, pair, soft in notes:
        x = pair[mic]
        p = round(t * RATE)
        edge = int(np.argmax(abs(x) >= 0.1 * abs(x).max()))
        labels.append((p + edge, soft))
        if gate:
            x = x[: round(0.11 * RATE)].copy()
            fade = round(0.002 * RATE)
            x[-fade:] *= np.linspace(1, 0, fade)
        y[p : p + len(x)] += x
    return np.rint(y * (28000 / abs(y).max())).astype("<i2"), labels


def score(labels, pred, tol):
    margin = round(RATE * tol / 1000)
    row = Counter(
        clips=1,
        targets=len(labels),
        predicted=len(pred),
        matched=0,
        soft=0,
        soft_matched=0,
    )
    rest = sorted(pred)
    for point, soft in labels:
        row["soft"] += int(soft)
        match = next((p for p in rest if abs(p - point) <= margin), None)
        if match is None:
            continue
        row["matched"] += 1
        row["soft_matched"] += int(soft)
        rest.remove(match)
    row["fp"] += len(rest)
    row["late_fp"] += sum(p > labels[-1][0] + RATE // 100 for p in rest)
    row["fn"] += len(labels) - row["matched"]
    return row


def run(root, inputs_only):
    digest = hashlib.sha256()
    groups = defaultdict(lambda: defaultdict(Counter))
    clips = targets = soft = 0
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "snare.wav"
        for kit in SOURCES:
            head, rim = load(root, kit)
            for case, notes, gate in phrases(head, rim):
                for mic, side in enumerate(("top", "bottom")):
                    pcm, labels = render(notes, mic, gate)
                    if labels != sorted(labels) or len({p for p, _ in labels}) != len(
                        labels
                    ):
                        raise ValueError("Invalid attack order")
                    digest.update(pcm.tobytes())
                    digest.update(json.dumps([kit, case, side, labels]).encode())
                    clips += 1
                    targets += len(labels)
                    soft += sum(s for _, s in labels)
                    if inputs_only:
                        continue
                    wavfile.write(path, RATE, pcm)
                    pred = [round(t * RATE) for t, _ in events(path, "snare")]
                    for tol in (2, 5, 10):
                        row = score(labels, pred, tol)
                        for key in ("all", kit, side, case, kit + "/" + case):
                            groups[key][tol].update(row)
    for group in groups.values():
        for c in group.values():
            c["f1"] = 2 * c["matched"] / (c["targets"] + c["predicted"])
    return {
        "input_sha256": digest.hexdigest(),
        "clips": clips,
        "targets": targets,
        "soft": soft,
        "scores": groups,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--inputs-only", action="store_true")
    args = cli.parse_args()
    print(json.dumps(run(args.root, args.inputs_only), indent=2))
