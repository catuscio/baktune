"""Reproduce optional paired inference on local public material or score saved logits."""

import argparse
import io
import json
import os
import tempfile
import time
from importlib import import_module
from pathlib import Path
from unittest.mock import patch

import numpy as np


def dataset(args):
    from beat_decode import drums, guitar, loops

    if args.split in ("first", "next", "long"):
        from pulse_refine import clips

        from studio import audio_io

        for source, ref in clips(args.audio, args.annotations, args.split):
            raw = source
            try:
                audio_io.info(io.BytesIO(raw))
            except OSError:
                print("Unsupported WAV excluded from neural comparison")
                continue
            if args.edge:
                sf = import_module("soundfile")

                data, rate = sf.read(io.BytesIO(raw), always_2d=True, dtype="float32")
                if len(data) < 40 * rate:
                    continue
                tail = io.BytesIO()
                sf.write(tail, data[-12 * rate :], rate, format="WAV", subtype="FLOAT")
                raw = tail.getvalue()
                for label in ("beats", "downbeats"):
                    ref[label] = ref[label] - (len(data) / rate - 12)
            yield raw, ref
    elif args.split in ("early", "late", "brid"):
        from beat_ensembles import clips as acoustic

        yield from acoustic(args, intro=args.edge)
    elif args.split == "drums":
        yield from drums(args.audio, args.annotations)
    elif args.split == "loops":
        yield from loops(args.audio, args.annotations)
    else:
        yield from guitar(args.audio, args.annotations, int(args.split))


def collect(home, args):
    from beat_decode import run
    from scipy.signal import resample_poly

    from models import beat_this as bt

    if not args.augment:
        return run(home, args, ensemble=dataset(args))
    # Same 16 s input. Remap a half-frame delay and 110% / 90% lengths
    # to original frame times before any aggregation.
    frontend, predict = bt.logmel, bt.predict
    current = None

    def remember(samples, rate):
        nonlocal current
        current = samples, rate
        return frontend(samples, rate)

    def views(session, spect):
        if current is None:
            raise RuntimeError("Missing audio")
        x, rate = current
        t = np.arange(len(spect))
        shift = round(rate * 0.01)
        outputs = [predict(session, spect)]
        for data, positions in (
            (np.pad(x, (shift, 0)), t + shift * 50 / rate),
            (resample_poly(x, 110, 100), t * 1.1),
            (resample_poly(x, 90, 100), t * 0.9),
        ):
            logits = predict(session, frontend(data, rate))
            outputs.append(
                np.stack([np.interp(positions, np.arange(len(y)), y) for y in logits])
            )
        return np.asarray(outputs, dtype="f")

    with patch.object(bt, "logmel", remember), patch.object(bt, "predict", views):
        return run(home, args, ensemble=dataset(args))


def paired(paths):
    for files in paths:
        small, full = [json.loads(path.read_bytes()) for path in files]
        for s, f in zip(small, full, strict=True):
            z = np.stack([np.asarray(row.pop("values"), dtype="f") for row in (s, f)])
            if s != f or z.shape[-2] != 2 or z.ndim not in (3, 4):
                raise ValueError("Different recording labels or frames")
            yield s, z.reshape(2, -1, 2, z.shape[-1])


def score(rows, views):
    from evaluate_onsets import metrics
    from models import beat_this as bt

    methods = ("small", "full", "mean", "ensemble")
    groups = {name: [] for name in methods}
    for ref, logits in rows:
        small, full = logits[:, views].mean(axis=1)
        duration = ref["duration"]
        for name, z in zip(methods[:3], (small, full, (small + full) / 2), strict=True):
            groups[name].append(bt._markers(z, duration))
        groups["ensemble"].append(bt._paired_markers(small, full, duration))

    exact = {}
    for name, pred in groups.items():
        bpm = np.array([bt._tempo(x[0]) or 0 for x in pred])
        target = np.array([r["bpm"] for r, _ in rows])
        ratio = bpm / target
        exact[name] = abs(ratio - 1) <= 0.03
        result: dict = {
            "n": len(rows),
            "strict": int(exact[name].sum()),
            "octave": int(
                np.any(abs(ratio[:, None] / [0.5, 1, 2] - 1) <= 0.03, axis=1).sum()
            ),
            "missing": int((bpm == 0).sum()),
        }
        for i, field in enumerate(("beats", "downbeats")):
            pairs = [
                (r[field], markers[i])
                for (r, _), markers in zip(rows, pred, strict=True)
            ]
            if any(x for x, _ in pairs):
                result[field] = metrics(pairs, 70)
                result[field]["f1_20ms"] = metrics(pairs, 20)["f1"]
        print(name, json.dumps(result, allow_nan=False))
    _precision(rows, groups)
    for name in methods[:3]:
        print(
            name,
            "gained",
            int((~exact[name] & exact["ensemble"]).sum()),
            "lost",
            int((exact[name] & ~exact["ensemble"]).sum()),
        )


def _precision(rows, groups):
    """Measure timing drift conditional on the original ensemble's correct level."""
    from models import beat_this as bt

    target = np.array([r["bpm"] for r, _ in rows])
    bpms = {
        name: np.array([bt._tempo(x[0]) or 0 for x in groups[name]])
        for name in ("small", "full", "ensemble")
    }
    base = bpms["ensemble"]
    bpms["steady"] = np.array(
        [
            bt.steady_tempo(x[0], p) or 0
            for x, p in zip(groups["ensemble"], base, strict=True)
        ]
    )
    correct = abs(base / target - 1) <= 0.03
    for name, bpm in bpms.items():
        error = abs(bpm / target - 1)
        values = {
            "hits": [int((error <= tol).sum()) for tol in (0.002, 0.005, 0.01, 0.03)],
            "lost_at_3pct": int((correct & (error > 0.03)).sum()),
        }
        phase = []
        for (row, _), keep, tempo in zip(rows, correct, bpm, strict=True):
            if name in ("small", "full") or not keep or not tempo or not row["beats"]:
                continue
            t = np.asarray(row["beats"]) - np.arange(len(row["beats"])) * 60 / tempo
            phase.append(1000 * np.mean(abs(t - np.median(t))))
        if phase:
            values.update(
                phase_count=len(phase), grid_mae_ms=round(float(np.mean(phase)), 3)
            )
        print("precision", name, json.dumps(values, allow_nan=False))


def worker(home, args):
    from models import registry, runtime
    from studio import audio_io

    if not registry.ROOT.resolve().is_relative_to(home) or registry.active():
        raise RuntimeError("Expected fresh isolated registry")
    key = args.enable_local_pack
    for k in ("runtime", *registry.dependencies(key)):
        registry.manage("import", k, args.packs / registry.PACKS[k].filename)
    registry.manage("enable", key)
    if set(registry.active()) != {key}:
        raise RuntimeError("Unexpected active packs")
    for (raw, _), (ref, z) in zip(dataset(args), paired(args.pair), strict=True):
        audio, sr = audio_io.read(io.BytesIO(raw), dtype="float32", always_2d=True)
        width = min(sr * args.seconds, len(audio))
        start = (len(audio) - width) // 2
        samples = runtime._mono(audio[start : start + width])
        before = time.perf_counter()
        actual = runtime.infer(key, samples, sr)
        elapsed = time.perf_counter() - before
        from models import beat_this as bt

        small, full = z[:, 0]
        if key == "ensemble":
            markers = bt._paired_markers(small, full, ref["duration"])
        else:
            markers = bt._markers(small if key == "small" else full, ref["duration"])
        if bt._result(*markers) != actual:
            raise ValueError("Worker mismatch")
        print("matched", key, round(elapsed, 4), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pair", nargs=2, type=Path, action="append", metavar=("SMALL", "FULL")
    )
    parser.add_argument("--views", type=int, nargs="+", default=[0])
    parser.add_argument(
        "--split",
        choices=(
            "0",
            "1",
            "2",
            "3",
            "4",
            "5",
            "early",
            "late",
            "brid",
            "first",
            "next",
            "long",
            "drums",
            "loops",
        ),
    )
    parser.add_argument(
        "--edge", action="store_true", help="Disjoint acoustic intro or GMD tail"
    )
    parser.add_argument("--audio", type=Path)
    parser.add_argument("--annotations", type=Path)
    parser.add_argument("--enable-local-pack", choices=("small", "full", "ensemble"))
    parser.add_argument("--packs", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--augment", action="store_true")
    parser.add_argument("--seconds", type=int, default=16, choices=[16, 60])
    parser.set_defaults(limit=None, average_channels=False, reflect=False, soxr=False)
    args = parser.parse_args()
    if args.edge and args.split not in (
        "early",
        "late",
        "brid",
        "first",
        "next",
        "long",
    ):
        parser.error("Edge evaluation needs an acoustic or GMD split")
    if args.enable_local_pack:
        if not all((args.audio, args.annotations, args.packs, args.split)):
            parser.error("Supply local archives, split and packs")
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, HOME=str(Path(tmp).resolve())),
        ):
            home = Path(tmp).resolve()
            if args.pair:
                worker(home, args)
            elif args.output and args.enable_local_pack != "ensemble":
                with args.output.open("x") as stream:
                    json.dump(collect(home, args), stream, allow_nan=False)
            else:
                parser.error("Supply paired files or an output for one model")
    elif args.pair:
        score(list(paired(args.pair)), args.views)
    else:
        parser.error("Supply saved logit pairs or explicit local opt-in")
