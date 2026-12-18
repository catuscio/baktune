"""Convert official CPJKU/beat_this checkpoints offline, using synthetic data only.

From the repository root in an isolated research environment, set PYTHONPATH=scripts
and run python research/export_beat_this.py <checkpoint-dir> <output-dir>.
Tested with CPJKU/beat_this b95c8ab0c58c2d9fcfd40508ae8dffbc05ac4f5c,
torch and torchaudio 2.11.0, onnx, onnxruntime and scipy. Retain the upstream
LICENSE with any artifacts. Source https://github.com/CPJKU/beat_this
"""

import argparse
import hashlib
import json
import tempfile
import time
from importlib import import_module
from pathlib import Path

import numpy as np

from models import beat_this as adapter

torch = import_module("torch")
ort = import_module("onnxruntime")
load_model = import_module("beat_this.inference").load_model
LogMelSpect = import_module("beat_this.preprocessing").LogMelSpect

CHECKPOINTS = {
    "small0": "6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b",
    "final0": "8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331",
}


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def synthetic():
    # 1488 frames, plus the six frames of border at both ends.
    x = np.zeros(1487 * 441, dtype="f")
    rng = np.random.default_rng(783)
    t = np.arange(4410) / adapter.RATE
    for i, start in enumerate(range(3000, len(x) - len(t), 11025)):
        x[start : start + len(t)] = (
            (
                np.sin(2 * np.pi * (90 if i % 4 == 0 else 220) * t)
                + rng.normal(0, 0.1, len(t))
            )
            * np.exp(-25 * t)
            * 0.5
        )
    return x


def split_attention(path):
    """Tile queries. Each softmax still attends to every key."""
    onnx = import_module("onnx")
    model = onnx.load(str(path))
    graph = model.graph
    nodes = list(graph.node)
    del graph.node[:]
    for i, node in enumerate(nodes):
        if (
            node.op_type != "Softmax"
            or "attend" not in node.name
            or "attnF" in node.name
        ):
            graph.node.append(node)
            continue
        before = graph.node.pop()
        after = nodes[i + 1]
        if before.op_type != "MatMul" or after.op_type != "MatMul":
            raise ValueError("Unknown attention graph")
        name = node.name + "/tile"
        count = 12
        parts = [name + str(j) for j in range(count)]
        make = onnx.helper.make_node
        graph.node.append(
            make("Split", [before.input[0]], parts, axis=2, num_outputs=count)
        )
        for part in parts:
            graph.node.extend(
                [
                    make("MatMul", [part, before.input[1]], [part + "qk"]),
                    make("Softmax", [part + "qk"], [part + "a"], axis=-1),
                    make("MatMul", [part + "a", after.input[1]], [part + "v"]),
                ]
            )
        nodes[i + 1] = make("Concat", [p + "v" for p in parts], after.output, axis=2)
    onnx.checker.check_model(model)
    onnx.save(model, str(path))


@torch.no_grad()
def export(name, source, output, tile):
    path = source / (name + ".ckpt")
    if sha(path) != CHECKPOINTS[name]:
        raise ValueError("Unexpected official checkpoint digest")
    net = load_model(str(path)).eval()
    x = synthetic()
    spec = LogMelSpect()(torch.from_numpy(x))
    padded = torch.nn.functional.pad(spec, (0, 0, 6, 6))[None]
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    with tempfile.TemporaryDirectory(dir=output) as directory:
        target = Path(directory) / (name + ".onnx")
        torch.onnx.export(
            net,
            (padded,),
            str(target),
            input_names=["logmel"],
            output_names=["beat", "downbeat"],
            opset_version=18,
            dynamo=False,
        )
        if tile:
            split_attention(target)
        ort_session = ort.InferenceSession(
            str(target), options, providers=["CPUExecutionProvider"]
        )
        ref = net(padded)
        expected = np.stack([ref[k].numpy()[0] for k in ("beat", "downbeat")])
        native = np.array(ort_session.run(None, {"logmel": padded.numpy()}))[:, 0]
        np.testing.assert_allclose(native, expected, atol=0.001, rtol=0.0001)
        start = time.perf_counter()
        actual = adapter.predict(ort_session, adapter.logmel(x, adapter.RATE))
        elapsed = time.perf_counter() - start
        diff = np.abs(actual - expected[:, 6:-6])
        np.testing.assert_allclose(actual, expected[:, 6:-6], atol=0.005, rtol=0.0001)
        target.rename(output / target.name)
        final = output / target.name
        print(
            json.dumps(
                {
                    "name": name,
                    "sha256": sha(final),
                    "size": final.stat().st_size,
                    "seconds": elapsed,
                    "max_error": float(diff.max()),
                    "onnx_error": float(np.max(abs(native - expected))),
                }
            ),
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--tile",
        action="store_true",
        help="Split attention queries to reduce peak memory",
    )
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True)
    torch.set_num_threads(2)
    for model in CHECKPOINTS:
        export(model, args.source, args.output, args.tile)
