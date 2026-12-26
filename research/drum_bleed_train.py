"""Fit or export the separate, opt-in drum pack. Does not change installed packs."""

import argparse
import hashlib
from importlib import import_module
from pathlib import Path

import numpy as np

KITS = ("drs", "mul", "cro", "aasi")
PARTS = ("dev-0", "test-0", "reserve-0", "test-1", "test-2", "test-3")
WIDTH = 86


def _training(directory):
    # This fixed allowlist deliberately excludes all other datasets and partitions.
    corpus = {}
    digest = hashlib.sha256()
    for kit in KITS:
        for part in PARTS:
            if part == "dev-0" and kit == "cro":
                continue
            name = f"{kit}-{part}"
            with np.load(directory / (name + ".npz"), allow_pickle=False) as data:
                x, y = data["x"], data["y"]
                if (
                    x.shape != (len(y), WIDTH)
                    or y.dtype != np.dtype(bool)
                    or not np.isfinite(x).all()
                ):
                    raise ValueError("Unexpected feature or target format")
                digest.update(name.encode() + str(data["source"]).encode())
                digest.update(x.tobytes() + y.tobytes())
                corpus[name] = (x, y)
    print("Training fingerprint", digest.hexdigest())
    return corpus


def fit(directory, path):
    classifier = import_module("sklearn.neural_network").MLPClassifier
    corpus = _training(directory)
    arrays = {}
    for i, seed in enumerate((1042, 2061, 94290)):
        names = list(corpus)
        if i == 1:
            names = [name for name in names if not name.endswith(("-2", "-3"))]
        if i == 2:
            names.reverse()
        x = np.vstack([corpus[n][0] for n in names])
        y = np.concatenate([corpus[n][1] for n in names])
        model = classifier(
            (48, 24),
            random_state=seed,
            max_iter=35,
            batch_size=384,
            alpha=0.15,
            learning_rate_init=0.003,
        )
        model.fit(x, y)
        print(seed, len(y), int(y.sum()), model.n_iter_)
        for j, w in enumerate(model.coefs_):
            arrays[f"w{i}_{j}"] = w
            arrays[f"b{i}_{j}"] = model.intercepts_[j]
    np.savez(path, **arrays)


def support(rows, arrays):
    """NumPy reference. Maximum logit means that a single dissent preserves the hit."""
    heads = []
    for i in range(3):
        x = rows
        for j in range(3):
            x = x @ arrays[f"w{i}_{j}"] + arrays[f"b{i}_{j}"]
            if j < 2:
                x = np.maximum(x, 0)
        heads.append(x)
    return np.maximum.reduce(heads)


def export(path, destination):
    onnx = import_module("onnx")
    graph = onnx.helper
    ops, weights, heads = [], [], []
    with np.load(path, allow_pickle=False) as params:
        for i in range(3):
            x = "events"
            for j in range(3):
                key = f"{i}_{j}"
                w, b, h = "w" + key, "b" + key, "h" + key
                weights.extend(
                    onnx.numpy_helper.from_array(params[name], name) for name in (w, b)
                )
                ops.append(graph.make_node("Gemm", [x, w, b], [h]))
                x = h
                if j < 2:
                    x = "r" + key
                    ops.append(graph.make_node("Relu", [h], [x]))
            heads.append(x)
    ops.append(graph.make_node("Max", heads, ["support"]))
    network = graph.make_graph(
        ops,
        "BakTune Drum Bleed 1",
        [graph.make_tensor_value_info("events", onnx.TensorProto.FLOAT, ["n", WIDTH])],
        [graph.make_tensor_value_info("support", onnx.TensorProto.FLOAT, ["n", 1])],
        initializer=weights,
    )
    model = graph.make_model(
        network,
        producer_name="BakTune",
        opset_imports=[graph.make_opsetid("", 17)],
        ir_version=8,
    )
    onnx.checker.check_model(model, full_check=True)
    data = model.SerializeToString()
    destination.write_bytes(data)
    print(len(data), hashlib.sha256(data).hexdigest())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("step", choices=("fit", "export"))
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    if args.step == "fit":
        fit(args.input, args.output)
    else:
        export(args.input, args.output)


if __name__ == "__main__":
    main()
