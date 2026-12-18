"""Build a standalone macOS 14+ arm64, CPython 3.12 inference add-on.

Fetch the four pinned wheels from https://pypi.org into a fresh directory,
without installing them. For example, with a Python providing pip:
  python -m pip download --no-deps --only-binary=:all: --dest WHEELS \
    --platform macosx_14_0_arm64 --python-version 312 --abi cp312 \
    onnxruntime==1.32.0 packaging==26.4 protobuf==7.37.0 flatbuffers==26.12.11
  python tools/build_onnx_runtime.py WHEELS runtime.zip \
    --python /Applications/BakTune.app/Contents/Resources/runtime/bin/python3

Offline build. The application supplies NumPy. The Python extension links
the runtime directly, so omit the duplicate C library, training/conversion
utilities and toy networks. Preserve upstream notices and privacy guidance.
Set ORT_DISABLE_TELEMETRY=1 before importing this runtime in every worker.
"""

import argparse
import hashlib
import io
import os
import subprocess
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

WHEELS = {
    "onnxruntime-1.32.0-cp312-cp312-macosx_14_0_arm64.whl": "d52510bbbcc880c13b826f7d75cdf33ac5cf0bb864d960000fc29ce73f0cb83e",
    "flatbuffers-26.12.11-py3-none-any.whl": "d66fbef33012bcb895eed8254f91ced8c3d5ef4ed6019ae3fe96195edd53e6b3",
    "protobuf-7.37.0-py3-none-any.whl": "34913c332e903b77d163aa93648243d050ad93687dae8fdd4ea88a0a88911e6f",
    "packaging-26.4-py3-none-any.whl": "81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2",
}

SMOKE = """
import sys, platform
if sys.version_info[:2] != (3,12) or sys.platform != "darwin" or platform.machine() != "arm64":
    raise RuntimeError("Expected CPython 3.12 on Apple Silicon")
sys.path.insert(0,sys.argv[1])
import numpy as np
import onnxruntime as ort
ort.disable_telemetry_events()
if ort.__version__ != "1.32.0" or not ort.__file__.startswith(sys.argv[1]+"/"):
    raise RuntimeError("Wrong runtime")
session = ort.InferenceSession(sys.stdin.buffer.read(),providers=["CPUExecutionProvider"])
x = np.arange(6,dtype=np.float32).reshape(3,2)
np.testing.assert_array_equal(session.run(None,{"X":x})[0],x*(x+1))
print("Verified",sys.version.split()[0],np.__version__,ort.__version__)
"""


def include(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name or not path.parts:
        raise ValueError("Unsafe wheel path")
    if path.parts[0].endswith(".dist-info"):
        return path.name in {"METADATA", "WHEEL", "LICENSE"} or "licenses" in path.parts
    if path.parts[0] == "onnxruntime":
        return name in {
            "onnxruntime/__init__.py",
            "onnxruntime/LICENSE",
            "onnxruntime/Privacy.md",
            "onnxruntime/ThirdPartyNotices.txt",
            "onnxruntime/capi/onnxruntime_pybind11_state.so",
        } or (name.startswith("onnxruntime/capi/") and name.endswith(".py"))
    return name.startswith(
        ("google/protobuf/", "packaging/", "flatbuffers/")
    ) and name.endswith(".py")


def build(wheels, output, python):
    members = {}
    test_model = None
    for name, digest in WHEELS.items():
        raw = (wheels / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"Unexpected PyPI wheel SHA-256: {name}")
        with zipfile.ZipFile(io.BytesIO(raw)) as wheel:
            for item in wheel.infolist():
                if item.filename == "onnxruntime/datasets/mul_1.onnx":
                    test_model = wheel.read(item)
                if not item.is_dir() and include(item.filename):
                    if item.filename in members:
                        raise ValueError("Duplicate wheel member")
                    members[item.filename] = wheel.read(item)
    if not test_model:
        raise ValueError("No inference probe")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        for name, data in members.items():
            file = root / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
        subprocess.run(
            [python, "-IB", "-c", SMOKE, str(root)],
            input=test_model,
            check=True,
            env={**os.environ, "ORT_DISABLE_TELEMETRY": "1"},
        )
    with zipfile.ZipFile(output, "x") as archive:
        for name, data in sorted(members.items()):
            item = zipfile.ZipInfo(name)
            item.external_attr = 0o100644 << 16
            item.create_system = 3
            archive.writestr(
                item, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9
            )
    print(len(members), "files", sum(map(len, members.values())), "unpacked bytes")
    print(output.stat().st_size, hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheels", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--python", type=Path, required=True)
    opts = parser.parse_args()
    build(opts.wheels, opts.output, opts.python)
