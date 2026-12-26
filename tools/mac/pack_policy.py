"""Keep model weights and inference engines out of every default app build."""

import hashlib
import sys
from pathlib import Path

WEIGHTS = {
    ".onnx",
    ".ort",
    ".safetensors",
    ".pt",
    ".pth",
    ".tflite",
    ".mlmodel",
    ".mlpackage",
    ".mlmodelc",
    ".ckpt",
    ".keras",
    ".gguf",
}
ENGINES = ("onnxruntime", "torch", "tensorflow", "tflite_runtime", "mlx", "coremltools")
STDLIB_PATH = "runtime/lib/python312.zip"
STDLIB_DIGEST = "b571d42748a57a63a360b69e9a6109d89c1e6f2ed30c47dfb6c393e60e5d809c"


def check_stdlib(stream):
    if hashlib.file_digest(stream, "sha256").hexdigest() != STDLIB_DIGEST:
        raise ValueError("Unexpected embedded standard library")


def is_stdlib(package, entry):
    """Only the exact private CPython archive may pass the outer ZIP checks."""
    if entry.filename != "BakTune/BakTune.app/Contents/Resources/" + STDLIB_PATH:
        return False
    if entry.file_size > 8 * 1024 * 1024:
        raise ValueError("Unexpected standard library size")
    with package.open(entry) as stream:
        check_stdlib(stream)
    return True


def contains_pack(name):
    parts = Path(name.casefold()).parts
    for i, part in enumerate(parts):
        if (
            Path(part).suffix in WEIGHTS
            or part in {"analysispacks", "runtime.zip", "onnxruntime"}
            or part.startswith(("libonnxruntime", "libtorch", "libtensorflow"))
        ):
            return True
        # SciPy includes compatibility wrappers for third-party array APIs.
        # Only inspect top-level package and wheel names for these runtimes.
        package = (i > 0 and parts[i - 1] == "site-packages") or part.endswith(".whl")
        if package and part.split("-", 1)[0] in ENGINES:
            return True
    return False


if __name__ == "__main__":
    root = Path(sys.argv[1])
    if not root.is_dir():
        raise SystemExit("Missing app resources")
    with (root / STDLIB_PATH).open("rb") as stream:
        check_stdlib(stream)
    for item in root.rglob("*"):
        relative = item.relative_to(root).as_posix()
        if contains_pack(relative) or (
            item.suffix.lower() in {".zip", ".whl"} and relative != STDLIB_PATH
        ):
            raise SystemExit(
                f"Unexpected optional model or runtime in app – {relative}"
            )
