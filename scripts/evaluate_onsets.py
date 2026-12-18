"""Research-only local, split-aware onset evaluation. No model downloads or uploads."""

import argparse
import hashlib
import json
import math
import resource
import sys
import tempfile
import time
import unicodedata
from bisect import bisect_left
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d, median_filter
from scipy.signal import find_peaks

from analyze import events
from core.events import detect
from studio import audio_io


def pair(truth, found, tolerance_ms):
    """Chronological one-to-one pairing as in evaluate_strings, with signed errors."""
    errors = []
    i = 0
    for onset in sorted(truth):
        while i < len(found) and (onset - found[i]) * 1000 > tolerance_ms + 1e-8:
            i += 1
        if i < len(found) and abs(found[i] - onset) * 1000 <= tolerance_ms + 1e-8:
            errors.append((found[i] - onset) * 1000)
            i += 1
    return errors


def metrics(rows, tolerance):
    truth = sum(len(x) for x, _ in rows)
    predicted = sum(len(y) for _, y in rows)
    errors = [e for x, y in rows for e in pair(x, y, tolerance)]
    n = len(errors)
    per_take = [
        2 * len(pair(x, y, tolerance)) / (len(x) + len(y)) for x, y in rows if x or y
    ]
    return {
        "matches": n,
        "take_macro_f1": float(np.mean(per_take)) if per_take else None,
        "worst_take_f1": min(per_take, default=None),
        "misses": truth - n,
        "false_positives": predicted - n,
        "precision": n / predicted if predicted else None,
        "recall": n / truth if truth else None,
        "f1": 2 * n / (truth + predicted) if truth + predicted else None,
        "bias_ms": float(np.mean(errors)) if n else None,
        "median_abs_ms": float(np.median(np.abs(errors))) if n else None,
        "p95_abs_ms": float(np.percentile(np.abs(errors), 95)) if n else None,
    }


def max_flux(x, rate):
    """Experimental SuperFlux-style local maximum on log-magnitude spectra."""
    hop = round(rate * 0.002)
    size = hop * 16
    if len(x) < size + 4 * hop:
        return []
    windows = np.lib.stride_tricks.sliding_window_view(x, size, axis=0)[::hop]
    taper = np.hanning(size)
    flux = []
    for start in range(0, len(windows) - 3, 256):
        block = windows[start : start + 259] * taper
        spectrum = np.log1p(10 * abs(np.fft.rfft(block, axis=-1))).mean(axis=1)
        previous = maximum_filter1d(spectrum[:-3], 3, axis=1)
        flux.extend(np.maximum(spectrum[3:] - previous, 0).sum(axis=1))
    local = median_filter(flux, size=101, mode="nearest")
    peaks, _ = find_peaks(
        flux, distance=12, prominence=np.maximum(2 * local, 0.09 * max(flux))
    )
    return [float(((i + 3) * hop + size // 2) / rate) for i in peaks]


def refine(anchors, dsp):
    """Snap only isolated predictions with one unambiguous local DSP attack."""
    result = []
    for i, t in enumerate(anchors):
        lo = bisect_left(dsp, t - 0.025)
        hi = bisect_left(dsp, t + 0.025)
        isolated = (not i or t - anchors[i - 1] > 0.05) and (
            i + 1 == len(anchors) or anchors[i + 1] - t > 0.05
        )
        result.append(dsp[lo] if isolated and hi == lo + 1 else t)
    return result


def times(values, duration):
    if not isinstance(values, list) or any(
        type(v) not in (int, float) or not 0 <= v < duration for v in values
    ):
        raise ValueError("Expected onset times in seconds inside the recording")
    return sorted(values)


def audio_hash(path):
    """Exclude container metadata. Read bounded blocks, including both channels."""
    with audio_io.reader(path) as audio:
        digest = hashlib.sha256(f"{audio.samplerate}:{audio.channels}:".encode())
        while len(block := audio.read(65536, always_2d=True)):
            digest.update(block.astype("<f8", copy=False).tobytes())
        return digest.hexdigest()


def validate(root, rows, *, known=None):
    if known is None:
        known = {}
    identifiers = set()
    for row in rows:
        if row["split"] not in ("dev", "test") or row["kind"] not in (
            "guitar",
            "bass",
            "kick",
            "snare",
            "tom",
            "hat",
            "ride",
            "oh",
        ):
            raise ValueError("Unknown split or instrument")
        key = row["id"]
        if not key or key in identifiers:
            raise ValueError("Duplicate or missing track ID")
        identifiers.add(key)
        digest = audio_hash(root / row["wav"])
        for field in ("song", "performer", "source", "digest"):
            value = digest if field == "digest" else row[field]
            if (
                not isinstance(value, str)
                or not value.strip()
                or known.setdefault(
                    (field, unicodedata.normalize("NFC", value.strip().casefold())),
                    row["split"],
                )
                != row["split"]
            ):
                raise ValueError(f"Missing or overlapping {field} across splits")


def baseline(path, kind, audio):
    if kind in {"guitar", "bass"}:
        x, rate = audio if audio is not None else audio_io.read(path, always_2d=True)
        return [
            s / rate
            for s in detect(x, rate, 100, 16, "strum" if kind == "guitar" else "finger")
        ]
    return [t for t, _ in events(path, kind)]


def dataset_rows(manifest, idmt, development=None):
    if idmt:
        from evaluate_strings import examples

        counts = {"bass": 0, "guitar": 0}
        for kind, audio, notes in examples(manifest):
            counts[kind] += 1
            yield (
                {
                    "split": "dev",
                    "id": f"{kind}-{counts[kind]:02d}",
                    "kind": kind,
                    "technique": "all",
                    "onsets": [n[0] for n in notes],
                },
                None,
                audio,
            )
        return
    rows = json.loads(manifest.read_text())["tracks"]
    known = {}
    if development is not None:
        prior = json.loads(development.read_text())["tracks"]
        if (
            not prior
            or any(r["split"] != "dev" for r in prior)
            or any(r["split"] != "test" for r in rows)
        ):
            raise ValueError("Use separate development and test manifests")
        validate(development.parent, prior, known=known)
    validate(manifest.parent, rows, known=known)
    for row in rows:
        yield row, manifest.parent / row["wav"], None


def evaluate(
    manifest, split, method, predictions=None, *, idmt=False, development=None
):
    if development is not None and (idmt or split != "test"):
        raise ValueError("Use --development with --manifest and --split test")
    if idmt and split != "dev":
        raise ValueError("This IDMT subset is development data")
    model = method in ("model", "hybrid")
    supplied = json.loads(predictions.read_text()) if model and predictions else {}
    grouped: dict[tuple, list] = {}
    duration = elapsed = 0.0
    for row, path, audio in dataset_rows(manifest, idmt, development):
        if row["split"] != split:
            continue
        kind = row["kind"]
        if audio is None:
            info = audio_io.info(path)
            if info.samplerate < 22050 or info.channels not in (1, 2):
                raise ValueError("Expected mono or stereo WAV at 22050 Hz or above")
            length = info.duration
        else:
            length = len(audio[0]) / audio[1]
        duration += length
        truth = times(row["onsets"], length)
        precision = float(row.get("precision_ms", math.inf))
        start = time.perf_counter()
        if method == "dsp":
            detected = baseline(path, kind, audio)
        elif method in ("maxflux", "maxflux-dsp"):
            detected = max_flux(
                *(audio if audio is not None else audio_io.read(path, always_2d=True))
            )
            if method == "maxflux-dsp":
                detected = refine(detected, baseline(path, kind, audio))
        elif model:
            detected = times(supplied["onsets"][row["id"]], length)
            if method == "hybrid":
                detected = refine(detected, baseline(path, kind, audio))
        else:
            raise ValueError("Unknown method")
        elapsed += time.perf_counter() - start
        for technique in {row["technique"], "all"}:
            grouped.setdefault((kind, technique), []).append(
                (truth, detected, precision)
            )
    if not grouped:
        raise ValueError("No tracks in selected split")
    report = []
    for (kind, technique), values in sorted(grouped.items()):
        pairs = [(x, y) for x, y, _ in values]
        tolerances = [5, 10, 30]
        if all(0 < p <= 1 for _, _, p in values):
            tolerances.insert(0, 2)
        report.append(
            {
                "kind": kind,
                "technique": technique,
                "files": len(values),
                "tolerance_ms": {str(t): metrics(pairs, t) for t in tolerances},
            }
        )
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {
        "method": method,
        "split": split,
        "checked_development_manifest": development is not None,
        "audio_seconds": duration,
        "local_seconds": elapsed,
        "process_peak_bytes": peak if sys.platform == "darwin" else peak * 1024,
        "model_bytes": supplied.get("model_bytes"),
        "inference_seconds": supplied.get("inference_seconds"),
        "results": report,
    }


def synthetic(root, *, seed=7, snare_decay=42):
    rows = []
    rate = 48000
    rng = np.random.default_rng(seed)
    for kind, technique in (
        ("guitar", "vibrato"),
        ("bass", "legato"),
        ("snare", "roll"),
        ("snare", "flam"),
        ("snare", "ghost"),
        ("snare", "bleed"),
    ):
        x = np.zeros(3 * rate)
        starts = list(range(12000, rate * 2, 3000 if technique == "roll" else 12000))
        if technique == "flam":
            starts = sorted([s + offset for s in starts for offset in (0, 1200)])
        for i, s in enumerate(starts):
            t = np.arange(18000) / rate
            if kind == "snare":
                y = rng.normal(size=len(t)) * np.exp(-snare_decay * t)
                if technique == "ghost" and i % 2:
                    y *= 0.1
                if technique == "bleed":
                    y[6000:] += (
                        0.3
                        * np.sin(2 * np.pi * 65 * t[:-6000])
                        * np.exp(-20 * t[:-6000])
                    )
            else:
                freq = (110 if kind == "bass" else 330) * (1 + (i % 3) * 0.12)
                y = np.sin(
                    2 * np.pi * freq * t + 1.2 * np.sin(2 * np.pi * 6 * t)
                ) * np.exp(-8 * t)
                if technique == "legato":
                    y *= np.minimum(1, t * 40)
            x[s : s + len(t)] += y
        wav = technique + ".wav"
        audio_io.write(root / wav, x / (2 * abs(x).max()), rate, subtype="PCM_24")
        rows.append(
            {
                "id": technique,
                "kind": kind,
                "technique": technique,
                "song": technique,
                "performer": "generated",
                "source": technique,
                "split": "dev",
                "wav": wav,
                "onsets": [s / rate for s in starts],
                "precision_ms": 1000 / rate,
            }
        )
    path = root / "manifest.json"
    path.write_text(json.dumps({"tracks": rows}))
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--manifest", type=Path)
    source.add_argument("--idmt", type=Path)
    source.add_argument("--synthetic", action="store_true")
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    parser.add_argument(
        "--method",
        choices=["dsp", "maxflux", "maxflux-dsp", "model", "hybrid"],
        required=True,
    )
    parser.add_argument("--predictions", type=Path)
    parser.add_argument(
        "--development",
        type=Path,
        help="Reject test overlaps with a separate local development manifest",
    )
    args = parser.parse_args()
    if (args.method in {"model", "hybrid"}) != bool(args.predictions):
        parser.error("Supply --predictions only and always for model or hybrid")
    with tempfile.TemporaryDirectory() as tmp:
        dataset = (
            synthetic(Path(tmp)) if args.synthetic else (args.manifest or args.idmt)
        )
        print(
            json.dumps(
                evaluate(
                    dataset,
                    args.split,
                    args.method,
                    args.predictions,
                    idmt=bool(args.idmt),
                    development=args.development,
                ),
                allow_nan=False,
                indent=2,
            )
        )
