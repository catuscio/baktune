"""Strict single-answer comparison on GuitarSet batches three through five."""

import argparse
import hashlib
import io
import os
import tempfile
import wave
from collections import Counter, defaultdict
from itertools import repeat
from pathlib import Path
from unittest.mock import patch

import numpy as np
from beat_decode import guitar
from beat_ensemble_score import paired
from tempo_reference import aubio_estimate, librosa_estimate, tally

from models import beat_this as bt
from tempo_estimate import estimate
from track_index import TrackIndex


def run(root, args):
    data = defaultdict(Counter)
    signature = hashlib.sha256()
    tmp = root / "guitar.wav"
    for i, path in enumerate(args.zips, 3):
        clips = guitar(path, args.labels, i)
        if args.pair:
            outputs = paired([args.pair[i - 3]])
            rows = zip(clips, outputs, strict=True)
        else:
            rows = zip(clips, repeat(None))
        for (raw, ref), cached in rows:
            target = ref["bpm"]
            with wave.open(io.BytesIO(raw)) as src:
                rate = src.getframerate()
                assert (src.getnchannels(), src.getsampwidth(), rate) == (1, 2, 44100)
                width = min(16 * rate, src.getnframes())
                begin = (src.getnframes() - width) // 2
                src.setpos(begin)
                pcm = src.readframes(width)
            signature.update(pcm)
            if args.external:
                audio = np.frombuffer(pcm, dtype="<i2").astype("float32") / 32768
                for name, fn in (
                    ("aubio", aubio_estimate),
                    ("librosa", librosa_estimate),
                ):
                    bpm, _ = fn(audio, rate)
                    tally(data[name], [bpm] if bpm else [], target)
                continue
            with wave.open(str(tmp), "wb") as dst:
                dst.setparams((1, 2, rate, 0, "NONE", "not compressed"))
                dst.writeframes(pcm)
            tempos = estimate(TrackIndex(root)).candidates
            tally(data["candidates"], tempos, target)
            tally(data["single"], tempos if len(tempos) == 1 else [], target)
            if cached is not None:
                info, z = cached
                assert (info["rate"], info["duration"], info["bpm"]) == (
                    rate,
                    width / rate,
                    target,
                )
                for key in ("beats", "downbeats"):
                    assert info[key] == [
                        t - begin / rate
                        for t in ref[key]
                        if begin / rate <= t < (begin + width) / rate
                    ]
                markers, _ = bt._paired_markers(*z[:, 0], width / rate)
                bpm = bt.steady_tempo(markers, bt._tempo(markers))
                tally(data["ensemble"], [bpm] if bpm else [], target)
                overlap = [t for t in tempos if bpm and abs(t / bpm - 1) <= 0.03]
                tally(data["overlap"], overlap if len(overlap) == 1 else [], target)
        print(i, signature.hexdigest()[:16], dict(data), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("labels", type=Path)
    parser.add_argument("zips", nargs=3, type=Path)
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--external", action="store_true")
    flags.add_argument("--pair", nargs=2, type=Path, action="append")
    args = parser.parse_args()
    if args.pair and len(args.pair) != 3:
        parser.error("Provide one pair per batch")
    with (
        tempfile.TemporaryDirectory() as home,
        patch.dict(os.environ, HOME=home),
        patch("tempo_estimate.runtime.beats", return_value=None),
    ):
        root = Path(home) / "song"
        root.mkdir()
        run(root, args)
