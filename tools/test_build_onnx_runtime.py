"""Offline checks for the optional runtime artifact builder."""

import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import build_onnx_runtime as pack


class Pack(unittest.TestCase):
    def test_reject_untrusted_input(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / next(iter(pack.WHEELS))).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            pack.build(root, root / "out.zip", "python3")
        self.assertFalse((root / "out.zip").exists())
        for name in ("../file.py", "/file.py", "flatbuffers/../file.py", "a\\b.py"):
            with self.assertRaises(ValueError):
                pack.include(name)

    def test_deterministic_inference_only(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        wheel = root / "example.whl"
        with zipfile.ZipFile(wheel, "w") as z:
            for name in (
                "onnxruntime/__init__.py",
                "onnxruntime/LICENSE",
                "onnxruntime/datasets/mul_1.onnx",
                "onnxruntime/capi/unused.dylib",
                "bad.pth",
                "numpy/__init__.py",
            ):
                z.writestr(name, b"example")
        digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
        with (
            patch.object(pack, "WHEELS", {wheel.name: digest}),
            patch("build_onnx_runtime.subprocess.run") as run,
            patch("builtins.print"),
        ):
            for path in ("a.zip", "b.zip"):
                pack.build(root, root / path, "python3")
            self.assertEqual(run.call_args.kwargs["env"]["ORT_DISABLE_TELEMETRY"], "1")
        self.assertEqual((root / "a.zip").read_bytes(), (root / "b.zip").read_bytes())
        with zipfile.ZipFile(root / "a.zip") as z:
            self.assertEqual(
                z.namelist(), ["onnxruntime/LICENSE", "onnxruntime/__init__.py"]
            )
