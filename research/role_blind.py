"""Unlabelled per-take role energy splits. See role_blind.md."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch

import kit_enst as enst
import numpy as np
from role_profile import collect
from scipy.io import wavfile

from analyze import onset_events
from core.onsets import select

BANDS = {"kick": slice(0, 1), "snare": slice(1, 3), "hat": slice(6, 8)}


def classify(role, features):
    """Only use per-hit power on this one mic, without fitted parameters."""
    keep = np.ones(len(features), dtype=bool)
    if len(features) < 12:
        return keep, keep
    power = features[:, :32].reshape(-1, 4, 8) * (10 / np.log(10))
    bands = BANDS[role]
    before = np.median(power[:, 0, bands], axis=1)
    body = np.median(power[:, 1:3, bands].max(axis=1), axis=1)
    lo, hi = np.percentile(body, [25, 75])
    direct = body >= hi
    for _ in range(16):
        split = body >= (lo + hi) / 2
        if split.sum() < 3 or (~split).sum() < 3:
            return keep, keep
        centers = np.median(body[~split]), np.median(body[split])
        if (lo, hi) == centers:
            break
        lo, hi = centers
    if hi - lo < 10:
        return keep, keep
    split = body >= (lo + hi) / 2
    other = np.ones(8, dtype=bool)
    other[bands] = False
    color = body - np.median(power[:, 1:3, other].max(axis=1), axis=1)
    similar = color >= np.median(color[direct]) - 6
    return split, split | similar | (body - before >= 10)


def native_kick(path):
    """Double FFT size at 44.1 kHz to preserve duration and bin frequencies."""
    rate, x = wavfile.read(path)
    if rate != 44100 or x.ndim != 1 or x.dtype != np.int16:
        raise ValueError("Expected native 44.1 kHz mono PCM16")
    events = select(onset_events(path, "kick"), "normal")
    t = np.array([e.sample for e in events], dtype=int)
    if not len(t):
        return {"base": [], "guard": [], "protected": []}
    blocks = np.pad(x.astype(float), (512, 1536))[t[:, None] + np.arange(2048)]
    power = abs(np.fft.rfft(blocks.reshape(-1, 4, 512) * np.hanning(512), axis=-1)) ** 2
    bands = np.log1p(
        np.add.reduceat(power[:, :, :129], [0, 2, 4, 8, 16, 32, 64, 96], axis=-1)
    )
    relative = bands - np.percentile(bands[:, 1:3], 90, axis=(0, 1))
    _, guard = classify("kick", relative.reshape(len(t), 32))
    return {
        "base": [(e.sample, e.editable) for e in events],
        "protected": [
            (e.sample, e.editable)
            for e, keep in zip(events, guard, strict=True)
            if keep or e.editable
        ],
        "guard": [
            (e.sample, e.editable)
            for e, keep in zip(events, guard, strict=True)
            if keep
        ],
    }


def native(root, mdb):
    from kit_external import verify

    def kick_only(paths):
        return {
            arm: {"kick": events, "snare": [], "hat": []}
            for arm, events in native_kick(paths["kick"]).items()
        }

    totals = defaultdict(Counter)
    with patch.object(enst, "engine", kick_only):
        result = enst.evaluate(root, False, None)
    for arm, by_ms in result["pooled"].items():
        for ms in (5, 20):
            totals["enst", arm, ms].update(by_ms[ms]["kick"])

    paths = sorted(mdb.glob("*_Drum.wav"))
    verify(
        [*paths, *mdb.glob("*_subclass.txt")],
        "51995d04e1449d07f60852f85c19366bf7b03694ca39a0d5bb38f85fdf82e236",
    )
    for path in paths:
        detections = native_kick(path)
        annotation = mdb / (path.stem.removesuffix("_Drum") + "_subclass.txt")
        _, x = wavfile.read(path)
        with patch.dict(enst.CODES, {"KD": "kick"}, clear=True):
            _, truth, other, quiet = next(
                enst.references({"kick": x.astype(np.float32) / 32768}, annotation)
            )
        for arm, events in detections.items():
            for ms in (5, 20):
                totals["mdb", arm, ms].update(
                    enst.measure(truth, other, quiet, events, ms)
                )
    for key, c in sorted(totals.items()):
        print(
            *key,
            *(
                c[k]
                for k in (
                    "labels",
                    "tp",
                    "fp",
                    "quiet",
                    "quiet_tp",
                    "simultaneous",
                    "simultaneous_tp",
                    "editable_tp",
                    "editable_fp",
                )
            ),
            round(200 * c["tp"] / (c["labels"] + c["tp"] + c["fp"]), 2),
        )


def run(root):
    data = defaultdict(Counter)
    for drummer in (1, 2, 3):
        audits = Counter()
        for _, role, t, x, truth, others, quiet in collect(root, drummer):
            split, guarded = classify(role, x)
            if role == "kick":
                missed = t[~guarded]
                audits["drops"] += len(missed)
                audits["clips"] += int(bool(len(missed)))
                for ms in (5, 20, 50):
                    audits[ms] += sum(
                        any(
                            abs(int(u) - v) <= round(ms * enst.RATE / 1000)
                            for v in truth
                        )
                        for u in missed
                    )
            for name, markers in (
                ("base", t),
                ("split", t[split]),
                ("guard", t[guarded]),
            ):
                events = [(int(u), False) for u in markers]
                for ms in (5, 20):
                    counts = enst.measure(truth, others, quiet, events, ms)
                    for key in ("all", role, str(drummer)):
                        data[key, name, ms].update(counts)
        print("kick guard audit", drummer, audits)
    for key, c in sorted(data.items()):
        print(
            *key,
            c["tp"],
            c["fp"],
            round(200 * c["tp"] / (c["labels"] + c["tp"] + c["fp"]), 2),
            c["quiet_tp"],
            round(100 * c["quiet_tp"] / c["quiet"], 2),
            c["simultaneous_tp"],
            round(100 * c["simultaneous_tp"] / c["simultaneous"], 2),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--native-mdb", type=Path)
    args = p.parse_args()
    if args.native_mdb:
        native(args.root, args.native_mdb)
    else:
        run(args.root)
