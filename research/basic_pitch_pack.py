"""Verify an official 0.4.0 wheel and benchmark the app adapter on generated WAVs.

In an isolated dev env with the project's NumPy and SciPy versions, add
basic-pitch==0.4.0 (--no-deps) and onnxruntime==1.32.0. Run
python research/basic_pitch_pack.py <new-output-directory>.
"""

import json
import resource
import sys
from hashlib import sha256
from importlib import import_module
from importlib.metadata import distribution
from pathlib import Path
from statistics import median
from time import perf_counter

from onset_holdout import generate

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from evaluate_onsets import baseline, metrics, refine
from models.basic_pitch import analyze
from studio import audio_io

SOURCE = "https://raw.githubusercontent.com/spotify/basic-pitch/v0.4.0/basic_pitch/saved_models/icassp_2022/nmp.onnx"
SHA256 = "2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec"


def verify():
    wheel = distribution("basic-pitch")
    model = Path(
        str(wheel.locate_file("basic_pitch/saved_models/icassp_2022/nmp.onnx"))
    ).read_bytes()
    if (
        wheel.version != "0.4.0"
        or len(model) != 230444
        or sha256(model).hexdigest() != SHA256
    ):
        raise ValueError("Unexpected Basic Pitch build")
    return model


def benchmark(root):
    model = verify()
    root.mkdir()
    (root / "nmp.onnx").write_bytes(model)
    data = root / "synthetic"
    generate(data)
    takes = []
    for row in json.loads((data / "test.json").read_text())["tracks"]:
        if row["kind"] == "guitar":
            path = data / row["wav"]
            samples, rate = audio_io.read(path)
            takes.append((row["onsets"], samples, rate, baseline(path, "guitar", None)))

    ort = import_module("onnxruntime")
    ort.disable_telemetry_events()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    begin = perf_counter()
    session = ort.InferenceSession(model, opts, providers=["CPUExecutionProvider"])
    setup = perf_counter() - begin
    durations = []
    for _ in range(3):
        pairs = {"dsp": [], "model": [], "refined": []}
        elapsed = 0.0
        for truth, x, rate, dsp in takes:
            begin = perf_counter()
            times = [sample / rate for sample in analyze(session, x, rate)]
            elapsed += perf_counter() - begin
            pairs["dsp"].append((truth, dsp))
            pairs["model"].append((truth, times))
            pairs["refined"].append((truth, refine(times, dsp)))
        durations.append(elapsed)
    report = {
        "source": SOURCE,
        "bytes": len(model),
        "sha256": SHA256,
        "runtime": ort.__version__,
        "setup_seconds": setup,
        "audio_seconds": sum(len(x) / rate for _, x, rate, _ in takes),
        "median_inference_seconds": median(durations),
        "process_peak_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        * (1 if sys.platform == "darwin" else 1024),
        "at_5ms": {method: metrics(rows, 5) for method, rows in pairs.items()},
    }
    (root / "report.json").write_text(json.dumps(report, allow_nan=False, indent=2))
    print(json.dumps(report, allow_nan=False, indent=2))


if __name__ == "__main__":
    benchmark(Path(sys.argv[1]))
