"""Offline, single-request process. Receive PCM or features, never file names."""

import io
import json
import os
import shutil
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
            with archive.open(f) as source, target.open("xb") as stream:
                shutil.copyfileobj(source, stream, 256 * 1024)


def _serve_strings(reader, writer, rate, predict):
    """A single track with a bounded request/reply for each context window."""
    while header := reader.read(4):
        length = int.from_bytes(header, "little")
        if len(header) != 4 or not 0 < length <= 60 * rate:
            raise ValueError("Invalid window length")
        block = reader.read(4 * length)
        if len(block) != 4 * length:
            raise ValueError("Truncated window")
        samples = np.frombuffer(block, dtype="<f4")
        if not np.isfinite(samples).all():
            raise ValueError("Invalid samples")
        result = predict(samples)
        del block, samples
        writer.write(json.dumps(result, allow_nan=False) + "\n")
        writer.flush()


def run(key, rate, samples, protocol="pcm"):
    if protocol not in ("pcm", "strings-v1", "mel-v1"):
        raise ValueError("Unknown protocol")
    if protocol == "strings-v1" and key not in ("guitar", "bass"):
        raise ValueError("Invalid string mode")
    if protocol == "mel-v1" and key not in registry.BEATS:
        raise ValueError("Invalid beat mode")
    if not registry.supported() or key not in registry.active():
        raise ValueError("Unavailable")

    def load(k):
        spec = registry.PACKS[k]
        return registry.verified(registry.location() / spec.filename, spec)

    os.environ["ORT_DISABLE_TELEMETRY"] = "1"
    adapters = {
        "guitar": "models.basic_pitch",
        "bass": "models.bass_pitch",
        "drums": "models.drum_bleed",
    }
    adapter = import_module(adapters.get(key, "models.beat_this"))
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
        options.intra_op_num_threads = (
            3 if key in registry.BEATS else 2 if key == "drums" else 4
        )
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        options.inter_op_num_threads = 1
        options.enable_cpu_mem_arena = True
        options.enable_mem_pattern = False

        def open_session(weight):
            # Consent is for a mode, not for every use of the same bytes.
            if key not in registry.active() or weight not in registry.dependencies(key):
                raise ValueError("Unavailable")
            return ort.InferenceSession(
                load(weight), sess_options=options, providers=["CPUExecutionProvider"]
            )

        if protocol == "mel-v1":
            if not 0 < samples.size <= 3001 * 128 or not np.isfinite(samples).all():
                raise ValueError("Invalid beat features")
            spect = samples.reshape(-1, 128)
            # Evaluate sequentially. Recheck consent for each ensemble member.
            return np.stack(
                [
                    adapter.predict(open_session(k), spect)
                    for k in registry.dependencies(key)
                ]
            )
        if key == "ensemble":
            return adapter.ensemble(open_session, samples, rate)
        (weight,) = registry.dependencies(key)
        session = open_session(weight)
        if protocol == "strings-v1":
            analyze = adapter.evidence if key == "guitar" else adapter.analyze

            def predict(block):
                # A changed selection or damaged pack invalidates the entire track.
                if key not in registry.active():
                    raise ValueError("Unavailable")
                load("runtime")
                load(weight)
                return analyze(session, block, rate)

            return _serve_strings(sys.stdin.buffer, sys.stdout, rate, predict)
        if key == "guitar":
            return adapter.evidence(session, samples, rate)
        return adapter.analyze(session, samples, rate)


if __name__ == "__main__":
    name, sr, *flags = sys.argv[1:]
    if flags not in ([], ["strings-v1"], ["mel-v1"]):
        raise ValueError("Unknown protocol")
    rate = int(sr)
    if not 8000 <= rate <= 384000:
        raise ValueError("Unexpected sample rate")
    if flags == ["strings-v1"]:
        run(name, rate, None, "strings-v1")
        sys.exit()
    if flags == ["mel-v1"]:
        data = sys.stdin.buffer.read(3001 * 128 * 4 + 1)
        logits = run(name, rate, np.frombuffer(data, dtype="<f4"), "mel-v1")
        sys.stdout.buffer.write(logits.astype("<f4", copy=False).tobytes())
        sys.exit()
    limit = rate * 60
    if name == "drums":
        from models import drum_bleed

        limit = drum_bleed.MAX_ROWS * drum_bleed.WIDTH
    data = sys.stdin.buffer.read(4 * limit + 1)
    result = run(name, rate, np.frombuffer(data, dtype="<f4"))
    print(json.dumps(result, allow_nan=False))
