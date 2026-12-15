"""CPU-only onset experiment. Input is synthetic and never a recording path."""

import hashlib
import json
import sys
import time
from importlib import import_module
from importlib.metadata import distribution
from pathlib import Path

import numpy as np
from scipy.signal import find_peaks, resample_poly

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from evaluate_onsets import evaluate, synthetic
from studio import audio_io

MODEL_HASH = "2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec"
RATE = 22050
HOP = 256
SIZE = 2 * RATE - HOP
EDGE = 15
STRIDE = SIZE - 2 * EDGE * HOP


def predict(session, samples):
    # Keep the center of each overlapping window. Compute timestamps from
    # exact sample offsets so the non-integral frame stride cannot accumulate.
    x = np.pad(samples.astype(np.float32), (EDGE * HOP, SIZE))
    scores, times = [], []
    for start in range(0, len(samples), STRIDE):
        block = x[start : start + SIZE][None, :, None]
        (onsets,) = session.run(
            ["StatefulPartitionedCall:2"], {"serving_default_input_2:0": block}
        )
        middle = onsets[0, EDGE:-EDGE, :].max(axis=1)
        scores.extend(middle)
        times.extend(start + HOP * np.arange(len(middle)))
    peaks, _ = find_peaks(scores, height=0.5, distance=3)
    return [int(times[i]) / RATE for i in peaks if times[i] < len(samples)]


def augment(samples, rate):
    fx = import_module("pedalboard")
    effects = fx.Pedalboard(
        [
            fx.Compressor(threshold_db=-18, ratio=3),
            fx.PeakFilter(cutoff_frequency_hz=1200, gain_db=3),
            fx.Distortion(drive_db=3),
            fx.Reverb(room_size=0.25, wet_level=0.1, dry_level=0.7),
        ]
    )
    impulse = np.zeros(rate, dtype=np.float32)
    impulse[1000] = 0.5
    if np.argmax(abs(effects(impulse, rate, reset=True))) != 1000:
        raise ValueError("Delay detected; realign labels before evaluation")
    wet = effects(samples.astype(np.float32), rate, reset=True)
    if wet.shape != samples.shape or not np.isfinite(wet).all():
        raise ValueError("Effect changed duration or produced invalid samples")
    return wet / max(1.0, float(abs(wet).max()) / 0.98)


def pluck(root: Path):
    rate = 48000
    x = np.zeros(3 * rate)
    t = np.arange(19200) / rate
    starts = []
    for i, note in enumerate([40, 47, 52, 56, 59, 64, 59]):
        start = 12000 * (i + 1)
        starts.append(start / rate)
        hz = 440 * 2 ** ((note - 69) / 12)
        for h in range(1, 10):
            x[start : start + len(t)] += (
                np.sin(2 * np.pi * hz * h * t) * np.exp(-(8 + h) * t) / h
            )
    audio_io.write(root / "pluck.wav", 0.6 * x / abs(x).max(), rate, subtype="PCM_24")
    return {
        "id": "pluck",
        "kind": "guitar",
        "song": "pluck",
        "performer": "generated",
        "source": "pluck",
        "split": "dev",
        "wav": "pluck.wav",
        "onsets": starts,
        "precision_ms": 1000 / rate,
    }


def run(root: Path):
    root.mkdir()
    ort = import_module("onnxruntime")
    ort.disable_telemetry_events()
    model = Path(
        str(
            distribution("basic-pitch").locate_file(
                "basic_pitch/saved_models/icassp_2022/nmp.onnx"
            )
        )
    )
    if hashlib.sha256(model.read_bytes()).hexdigest() != MODEL_HASH:
        raise ValueError("Unexpected ONNX model")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    start = time.perf_counter()
    session = ort.InferenceSession(str(model), opts, providers=["CPUExecutionProvider"])
    load_seconds = time.perf_counter() - start
    manifest = synthetic(root)
    tracks = []
    results = {}
    elapsed = 0.0
    for row in [*json.loads(manifest.read_text())["tracks"], pluck(root)]:
        if row["kind"] not in {"bass", "guitar"}:
            continue
        dry, rate = audio_io.read(root / row["wav"])
        if rate != 48000:
            raise ValueError("Expected 48 kHz test signals")
        for label in ["dry", "wet"]:
            key = row["id"] + "-" + label
            current = dict(row, id=key, technique=key)
            if label == "wet":
                current["wav"] = key + ".wav"
                audio_io.write(
                    root / current["wav"], augment(dry, rate), rate, subtype="PCM_24"
                )
            tracks.append(current)
            samples, _ = audio_io.read(root / current["wav"])
            start = time.perf_counter()
            results[key] = predict(session, resample_poly(samples, 147, 320))
            elapsed += time.perf_counter() - start
    manifest.write_text(json.dumps({"tracks": tracks}))
    predictions = root / "model.json"
    predictions.write_text(
        json.dumps(
            {
                "onsets": results,
                "inference_seconds": elapsed,
                "model_bytes": model.stat().st_size,
            }
        )
    )
    print(
        "Model bytes, load seconds, inference seconds",
        model.stat().st_size,
        load_seconds,
        elapsed,
    )
    for method in ["dsp", "model", "hybrid"]:
        report = evaluate(manifest, "dev", method, predictions)
        (root / f"{method}-report.json").write_text(json.dumps(report, indent=2))
        print(method, report["process_peak_bytes"])
        for row in report["results"]:
            if row["technique"] != "all":
                print(
                    row["technique"],
                    *[round(v["f1"], 3) for v in row["tolerance_ms"].values()],
                )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
