"""Local external drum benchmark. Use only official archives. See beat_decode.md."""

import argparse
import hashlib
import io
import json
import os
import tempfile
from collections import Counter
from importlib import import_module
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np

sf = import_module("soundfile")

DIGESTS = {
    "early": "471e6f64ea6e16d40106645662f3d11be9bb7b20162df77d1e06766a66a288e2",
    "late": "8156ae875a05a9d3ef0e01df0c310994d2dd7d7be4300953396c1a0001034f49",
    "brid": "7eb64523331a1a3edbf889afcf936b64721d032bd65c352a092ed4097d42e4fe",
}


def clips(args, *, intro=False):
    brid = args.split == "brid"
    checksum = (
        "678b2fa99c8d220cddd9f5e20d55d0c1"
        if brid
        else "f78aff60aa413cb4960c0c77cc31c243"
    )
    if hashlib.md5(args.annotations.read_bytes()).hexdigest() != checksum:
        raise ValueError("Unexpected annotation ZIP")
    hashes = []
    with ZipFile(args.audio) as sounds, ZipFile(args.annotations) as labels:
        for name in sounds.namelist():
            if brid:
                if not name.startswith("Data/Acoustic Mixtures/") or not name.endswith(
                    ".wav"
                ):
                    continue
            elif not name.endswith(".flac") or ("2014" in name) != (
                args.split == "late"
            ):
                continue
            key = Path(name).stem
            ann = (
                f"Annotations/beats/{key}.beats"
                if brid
                else f"candombe_annotations/with_bar_number/{key}.csv"
            )
            with sf.SoundFile(io.BytesIO(sounds.read(name))) as stream:
                rate = stream.samplerate
                start = max(0, (len(stream) - 16 * rate) // 2) if brid else 8 * rate
                data = stream.read(start + 16 * rate, always_2d=True, dtype="float32")
            x = data[start:]
            wav = _mono_wave(x, rate)
            hashes.append(hashlib.sha256(wav).hexdigest())
            if intro:
                if start < 8 * rate:
                    continue
                start = 0
                x = data[: 8 * rate]
                wav = _mono_wave(x, rate)
            truth = {"beats": [], "downbeats": []}
            for line in labels.read(ann).decode().splitlines():
                t, n = line.replace(",", " ").split()
                if start / rate <= float(t) < (start + len(x)) / rate:
                    truth["beats"].append(float(t) - start / rate)
                    if n.split(".")[-1] == "1":
                        truth["downbeats"].append(float(t) - start / rate)
            if intro and len(truth["beats"]) < 4:
                continue
            yield wav, dict(truth, bpm=float(60 / np.median(np.diff(truth["beats"]))))
    if (
        hashlib.sha256("".join(sorted(hashes)).encode()).hexdigest()
        != DIGESTS[args.split]
    ):
        raise ValueError("Unexpected ensemble PCM")


def _mono_wave(x, rate):
    mono = x[:, np.argmax(np.sum(x**2, axis=0))]
    buf = io.BytesIO()
    sf.write(buf, mono, rate, format="WAV", subtype="PCM_24")
    return buf.getvalue()


def measure(home, args):
    from tempo_reference import aubio_estimate, librosa_estimate, tally

    from evaluate_onsets import metrics

    results = []
    if args.enable_local_pack:
        from beat_decode import run

        from models import beat_this

        for ref in run(home, args, ensemble=clips(args)):
            with (
                patch.object(beat_this, "logmel", return_value=None),
                patch.object(
                    beat_this, "predict", return_value=np.asarray(ref["values"])
                ),
            ):
                pred = beat_this.analyze(
                    None, np.zeros(round(ref["duration"] * ref["rate"])), ref["rate"]
                )
            results.append((ref, pred))
    elif args.reference:
        tracker = aubio_estimate if args.reference == "aubio" else librosa_estimate
        for wav, ref in clips(args):
            x, sr = sf.read(io.BytesIO(wav), dtype="float32")
            bpm, beats = tracker(x, sr)
            results.append((ref, {"bpm": bpm, "beats": beats}))
    else:
        from models import registry
        from tempo_estimate import estimate
        from track_index import TrackIndex

        if not registry.ROOT.resolve().is_relative_to(home) or registry.active():
            raise RuntimeError("Expected an empty temporary registry")
        folder = home / "ensemble"
        folder.mkdir()
        for wav, ref in clips(args):
            (folder / "drums.wav").write_bytes(wav)
            results.append((ref, estimate(TrackIndex(folder)).summary()))
    c = Counter()
    for ref, pred in results:
        bpms = pred.get("candidates", [pred["bpm"]] if pred["bpm"] else [])
        tally(c, bpms, ref["bpm"])
        c["first"] += int(bool(bpms) and abs(bpms[0] / ref["bpm"] - 1) <= 0.03)
        if pred.get("downbeat_advice"):
            c["cues"] += 1
    return {
        "tempo": c,
        **{
            k: metrics([(ref[k], pred[k]) for ref, pred in results], 70)
            for k in ("beats", "downbeats")
            if k in results[0][1]
        },
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("split", choices=DIGESTS)
    cli.add_argument("annotations", type=Path)
    cli.add_argument("audio", type=Path)
    cli.add_argument("--packs", type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--reference", choices=("librosa", "aubio"))
    mode.add_argument("--enable-local-pack", choices=("small", "full"))
    cli.set_defaults(
        seconds=16, limit=None, average_channels=False, reflect=False, soxr=False
    )
    args = cli.parse_args()
    if args.enable_local_pack and not args.packs:
        cli.error("Supply the local pack directory")
    with (
        tempfile.TemporaryDirectory() as tmp,
        patch.dict(os.environ, HOME=str(Path(tmp).resolve())),
    ):
        print(json.dumps(measure(Path(tmp).resolve(), args), allow_nan=False))
