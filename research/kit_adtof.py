"""Offline noncommercial reference only. See kit_adtof.md for inputs and terms."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from importlib import import_module
from pathlib import Path
from unittest.mock import patch

import kit_enst
import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import resample_poly

MODEL = "189ca3c2bc7339a5f0fdc0bb11069d4bcc4fafabd142e945228c368c379b6227"
ORIGINAL = "ff611129cb4a4d30722a54251e893341a58a016a40c419ab1e3786fc77a04779"
THRESHOLDS = (0.22, 0.24, 0.32, 0.22, 0.30)
ROLES = ("kick", "snare", "tom", "hat", "cymbal")


def verified(path, digest, size):
    if path.stat().st_size != size:
        raise ValueError("Unexpected file size")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Unknown checkpoint")
    return data


def session(model, checkpoint):
    data = verified(model, MODEL, 2171762)
    source = verified(checkpoint, ORIGINAL, 5419973)
    onnx = import_module("onnx")
    graph = onnx.load_model_from_string(data)
    onnx.checker.check_model(graph)
    if graph.functions or any(node.domain for node in graph.graph.node):
        raise ValueError("Expected standard operators")
    # Recover TensorFlow parameter layout without deserializing its checkpoint.
    total = 0
    for tensor in graph.graph.initializer:
        if tensor.external_data:
            raise ValueError("Expected embedded parameters")
        if tensor.name in ("frontend.filterbank", "onnx::STFT_635"):
            continue
        x = onnx.numpy_helper.to_array(tensor)
        if x.ndim == 4:
            x = x.transpose(2, 3, 1, 0)
        if tensor.name.startswith("onnx::GRU"):
            blocks = x.reshape(2, 2, 180) if x.ndim == 2 else x.transpose(0, 2, 1)
        else:
            blocks = [x]
        for block in blocks:
            if block.tobytes() not in source:
                raise ValueError("Parameter absent from original")
            total += block.size
    if total != 450125:
        raise ValueError("Unexpected parameter count")
    ort = import_module("onnxruntime")
    if ort.__version__ != "1.32.0":
        raise ValueError("Use the isolated reference runtime")
    ort.disable_telemetry_events()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    return ort.InferenceSession(data, options, providers=["CPUExecutionProvider"])


def peaks(activations, rate):
    """100 Hz sigmoid peaks with the card's asymmetric madmom windows."""
    out = {}
    for role, scores, threshold in zip(ROLES, activations.T, THRESHOLDS, strict=True):
        avg = uniform_filter1d(scores, 12, origin=4, mode="constant")
        keep = np.where(scores >= avg + threshold, scores, 0)
        top = maximum_filter1d(keep, 4, origin=0, mode="constant")
        last = -3
        out[role] = []
        for frame in np.flatnonzero((keep > 0) & (keep == top)):
            if frame - last > 2:
                out[role].append((round(int(frame) * rate / 100), False))
                last = frame
    return out


def predict(net, channels, rate):
    y = np.mean(channels, axis=0, dtype=np.float32)
    if rate == 48000:
        y = resample_poly(y, 147, 160)
    elif rate != 44100:
        raise ValueError("Unexpected sample rate")
    y = np.clip(y, -1, 1)
    (scores,) = net.run(["activations"], {"waveform": y[None, :]})
    if scores.shape != (1, (len(y) + 440) // 441, 5) or not np.all(
        (scores >= 0) & (scores <= 1)
    ):
        raise ValueError(f"Unexpected activations {scores.shape}, input {len(y)}")
    return peaks(scores[0], rate)


def gmd(net, args):
    import kit_articulations as art

    rate, samples = art.library(args)
    scores = defaultdict(Counter)
    digest = hashlib.sha256()
    rng = np.random.default_rng(803341)
    count = 0
    for notes, bpm in art.schedules(args.midi, args.split):
        x, truth = art.render(notes, samples, rate, rng)
        digest.update(x.tobytes() + json.dumps(truth).encode())
        digest.update(str(bpm).encode())
        hits = predict(net, x.astype(np.float32) / 32768, rate)
        events = [art.Marker(t, False, False) for t, _ in hits["hat"]]
        for ms in (5, 10, 20):
            counts = art.match(truth, events, rate, ms, defaultdict(list), count)
            scores[ms].update(
                {
                    k: v
                    for k, v in counts.items()
                    if not k.startswith(("editable_", "proposed_"))
                }
            )
        count += 1
    return {"takes": count, "input_sha256": digest.hexdigest(), "hat": scores}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("checkpoint", type=Path)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--enst", type=Path)
    mode.add_argument("--kit", choices=("drs", "mul", "cro"))
    p.add_argument("--midi", type=Path)
    p.add_argument("--samples", type=Path)
    p.add_argument("--more", type=Path)
    p.add_argument("--split", choices=("dev", "test", "reserve"))
    args = p.parse_args()
    if args.kit and (
        not args.midi
        or not args.samples
        or not args.split
        or (args.kit != "cro" and not args.more)
    ):
        p.error("Need MIDI, samples, split and (except for Crocell) additional samples")
    net = session(args.model, args.checkpoint)
    if args.enst:

        def compare(waves):
            return {"adtof": predict(net, list(waves.values()), kit_enst.RATE)}

        # Reuse the exact ENST integrity, reference and chronological scoring path.
        with patch.object(kit_enst, "compare", compare):
            result = kit_enst.evaluate(args.enst, True, None)
    else:
        result = gmd(net, args)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
