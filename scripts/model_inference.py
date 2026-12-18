"""Offline, single-request process. Receive mono PCM only, never file names."""

import io
import json
import os
import stat
import sys
import tempfile
import zipfile
from importlib import import_module
from pathlib import Path

import numpy as np

from models import registry


def unpack(data, root):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        files = archive.infolist()
        if len(files) > 1000 or sum(f.file_size for f in files) > 128 * 1024**2:
            raise ValueError("Runtime exceeds budget")
        for f in files:
            name = Path(f.filename)
            if (
                name.is_absolute()
                or ".." in name.parts
                or "\\" in f.filename
                or stat.S_ISLNK(f.external_attr >> 16)
                or name.suffix in {".pth", ".pyc"}
            ):
                raise ValueError("Invalid runtime entry")
            target = root / name
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(archive.read(f))


def run(key, rate, samples):
    if not registry.supported() or key not in registry.active():
        raise ValueError("Unavailable")

    def load(k):
        spec = registry.PACKS[k]
        return registry.verified(registry.location() / spec.filename, spec)

    os.environ["ORT_DISABLE_TELEMETRY"] = "1"
    adapter = import_module(
        "models.basic_pitch" if key == "guitar" else "models.beat_this"
    )
    with tempfile.TemporaryDirectory() as tmp:
        unpack(load("runtime"), Path(tmp))
        sys.path.insert(0, tmp)
        ort = import_module("onnxruntime")
        if not ort.__file__ or not Path(ort.__file__).resolve().is_relative_to(
            Path(tmp).resolve()
        ):
            raise ValueError("Wrong runtime")
        ort.disable_telemetry_events()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        options.enable_cpu_mem_arena = False
        options.enable_mem_pattern = False
        session = ort.InferenceSession(
            load(key), sess_options=options, providers=["CPUExecutionProvider"]
        )
        return adapter.analyze(session, samples, rate)


if __name__ == "__main__":
    name, sr = sys.argv[1:]
    rate = int(sr)
    if not 8000 <= rate <= 384000:
        raise ValueError("Unexpected sample rate")
    data = sys.stdin.buffer.read(4 * rate * 60 + 1)
    result = run(name, rate, np.frombuffer(data, dtype="<f4"))
    print(json.dumps(result, allow_nan=False))
