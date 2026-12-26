"""Multi-passage drum audit. Explicit local GMD archives only. No downloads."""

import argparse
import csv
import hashlib
import tempfile
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from groove_transfer import DIGEST

from core.pulse import _modulation, competing

MANIFEST = {
    "long": "5822b54c482e1305e617f206a63778da149474eab5dd18e97426eb69ebcc17e7",
    "first": "cd2a5437f3cec9fa444767c30beb375585a439f4986f884b3e73d2998e5041e8",
    "next": "781cb770f428f54633072047122843cb1bd8d317114ed6d4872b68336a41523b",
}


def clips(audio, annotations, split):
    start, end, lo, hi = {
        "first": (40, 100, 1, 6),
        "next": (40, 100, 7, 21),
        "long": (100, 180, 1, 2),
    }[split]
    with annotations.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise ValueError("Expected GMD 1.0 MIDI ZIP")
    with ZipFile(annotations) as a, ZipFile(audio) as z:
        counts = Counter()
        clips = []
        for row in csv.DictReader(a.read("groove/info.csv").decode().splitlines()):
            if (
                not row["audio_filename"]
                or row["beat_type"] != "beat"
                or row["time_signature"] != "4-4"
                or "eval" in row["session"]
                or not start < float(row["duration"]) <= end
            ):
                continue
            counts[row["drummer"]] += 1
            n = counts[row["drummer"]]
            if lo <= n <= hi:
                clips.append(
                    (z.getinfo("groove/" + row["audio_filename"]), int(row["bpm"]))
                )
        manifest = "".join(f"{m.filename} {m.CRC:08x}\n" for m, _ in clips)
        if hashlib.sha256(manifest.encode()).hexdigest() != MANIFEST[split]:
            raise ValueError("Unexpected GMD subset")
        for m, bpm in clips:
            grid = np.arange(0.0, end + 1, 60 / bpm)
            yield z.read(m), {"bpm": bpm, "beats": grid, "downbeats": grid[::4]}


def _phase_pair(passages, bands, anchors, bpms):
    """Ask for a choice only if separated passages support the same clock."""
    if len(passages) < 2 or len(passages) != len(bands) or min(map(len, passages)) < 7:
        return ()
    t, w = np.concatenate(passages).T
    t -= t.min()
    if t.max() > 120:
        return ()
    weights = np.clip(w, 0, 1)
    if weights.sum() <= 1e-6:
        return ()
    bins = np.bincount(np.rint(t * 200).astype(int), weights=weights)
    # A fixed 120000 point transform has a 0.1 BPM grid.
    spectrum = abs(np.fft.rfft(bins, n=120000))[:8001] / weights.sum()
    indices = np.rint(bpms * 10).astype(int)[:, None] * [1, 2, 3, 4]
    support = spectrum[indices].sum(axis=1)
    best = support.argmax()
    bpm = float(bpms[best])
    other = bpm / 2 if bpm >= 100 else bpm * 2
    related = np.minimum(abs(bpms / bpm - 1), abs(bpms / other - 1)) <= 0.03
    if (
        support[best] < 1.3
        or support[~related].max() > 0.8 * support[best]
        or any(a.max() >= 0.22 and not related[a.argmax()] for a in anchors)
    ):
        return ()
    peak = indices[best, spectrum[indices[best]].argmax()]
    rate = peak / 10
    if spectrum[peak] < 0.55 or spectrum[peak] < 0.9 * spectrum[500:].max():
        return ()
    for group, (env, dt) in zip(passages, bands, strict=True):
        u, level = np.asarray(group).T
        level = np.clip(level, 0, 1)
        if abs(np.exp(2j * np.pi * u * rate / 60) @ level) < 0.45 * level.sum():
            return ()
        if np.std(env, axis=1).min() < 1e-6 or np.corrcoef(env).min() > 0.8:
            return ()
        profile = _modulation(env, dt)
        envelope = profile.mean(axis=0)
        top = 100 + envelope[100:].argmax()
        freq = np.arange(len(envelope)) * 0.5
        unit = min(bpm, other)
        off = (freq >= 50) & (abs(freq - unit * np.rint(freq / unit)) > 7)
        if envelope[off].max() > 0.6 * envelope[top]:
            return ()
        if min(abs(top / 2 / bpm / k - 1) for k in (0.5, 1, 2, 3, 4, 6, 8)) > 0.03:
            return ()
    if competing(passages, bpm):
        return ()
    return bpm, round(other, 2)


def _split_clock(passages, bpm):
    """Independent windows with two opposite accent phases disagree with a singleton."""
    if len(passages) < 2:
        return False
    for hits in passages:
        if len(hits) < 7:
            return False
        t, w = np.asarray(hits).T
        level = np.clip(w, 0, 1)
        phase = np.exp(2j * np.pi * t * bpm / 60)
        if (
            abs(phase @ level) >= 0.20 * level.sum()
            or abs(phase**2 @ level) <= 0.70 * level.sum()
        ):
            return False
    return True


def audit(records):
    import tempo_estimate as te
    from core import pulse
    from track_index import TrackIndex

    original_window = te._window
    original_novelty = pulse._novelty
    anchors, passages, bands = [], [], []

    def observe(*args):
        score = original_window(*args)
        passages[:] = args[4]
        if score is not None:
            anchors.append(score)
        return score

    def novelty(*args):
        out = original_novelty(*args)
        if out is not None:
            bands.append(out[1:])
        return out

    counts = Counter()
    with (
        tempfile.TemporaryDirectory() as tmp,
        patch.object(te.runtime, "beats", return_value=None),
        patch.object(te, "_window", observe),
        patch.object(pulse, "_novelty", novelty),
    ):
        for data, truth in records:
            anchors.clear()
            passages.clear()
            bands.clear()
            filename = Path(tmp) / "drums.wav"
            filename.write_bytes(data)
            c = te.estimate(TrackIndex(filename.parent)).candidates
            t = truth["bpm"]

            def hit(b, target=t):
                return abs(b / target - 1) <= 0.03

            counts[len(c)] += 1
            counts[f"correct_{len(c)}"] += any(map(hit, c))
            counts["first"] += bool(c and hit(c[0]))
            counts["octave"] += any(hit(b * k) for b in c for k in (0.5, 1, 2))
            if not c:
                pair = _phase_pair(passages, bands, anchors, te._BPMS)
                if pair:
                    counts["new"] += 1
                    counts["new_first"] += hit(pair[0])
                    counts["new_correct"] += any(map(hit, pair))
            elif len(c) == 1 and _split_clock(passages, c[0]):
                counts["veto"] += 1
                counts["lost_correct"] += hit(c[0])
    return dict(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path)
    parser.add_argument("annotations", type=Path)
    args = parser.parse_args()
    for name in ("first", "next"):
        print(name, audit(clips(args.audio, args.annotations, name)))
