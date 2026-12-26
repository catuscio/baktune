import hashlib
import io
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from mac.pack_policy import contains_pack
from mac.runtime_profile import compact_stdlib
from mac.verify_preview import check_entries


class Preview(unittest.TestCase):
    def test_stdlib_archive_pins_the_only_nested_zip(self):
        path = "BakTune/BakTune.app/Contents/Resources/runtime/lib/python312.zip"
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            stdlib = root / "python3.12"
            stdlib.mkdir()
            for name in ("json", "site-packages", "encodings"):
                package = stdlib / name
                package.mkdir()
                (package / "__init__.py").write_text("answer = 42\n")
            (stdlib / "os.py").write_text("landmark = True\n")
            compact_stdlib(stdlib)
            data = (root / "python312.zip").read_bytes()
            with ZipFile(io.BytesIO(data)) as inner:
                self.assertEqual(
                    inner.namelist(), ["json/__init__.py", "json/__init__.pyc"]
                )
                self.assertNotIn(str(root).encode(), inner.read("json/__init__.pyc"))
            self.assertTrue((stdlib / "os.py").exists())
            self.assertTrue((stdlib / "site-packages/__init__.py").exists())
            self.assertTrue((stdlib / "encodings/__init__.py").exists())
            digest = hashlib.sha256(data).hexdigest()
            with patch("mac.pack_policy.STDLIB_DIGEST", digest):
                with ZipFile(io.BytesIO(), "w") as package:
                    package.writestr(path, data)
                    check_entries(package)
                for name, payload in [(path, data + b"extra"), (path + ".zip", data)]:
                    with ZipFile(io.BytesIO(), "w") as package:
                        package.writestr(name, payload)
                        with self.assertRaises(ValueError):
                            check_entries(package)

    def test_engine_adapters_are_allowed_without_neural_payloads(self):
        for name in (
            "scripts/models/beat_this.py",
            "scripts/models/basic_pitch.py",
            "tools/build_onnx_runtime.py",
            "runtime/lib/python3.12/site-packages/scipy/_lib/array_api_compat/torch/__init__.py",
        ):
            self.assertFalse(contains_pack(name))

    def test_preview_contents(self):
        with ZipFile(io.BytesIO(), "w") as package:
            package.writestr("BakTune/BakTune.app/Contents/MacOS/BakTune", b"")
            package.writestr(
                "BakTune/BakTune.app/Contents/Resources/source/scripts/demo.py", b""
            )
            check_entries(package)

    def test_rejects_second_app(self):
        with ZipFile(io.BytesIO(), "w") as package:
            package.writestr("BakTune/BakTune Connect.app/Contents/MacOS/Connect", b"")
            with self.assertRaises(ValueError):
                check_entries(package)

    def test_preview_rejects_private_files_and_unsafe_paths(self):
        for path in [
            "example.wav",
            "Session.logicx/song",
            "track.caf",
            "secret.p12",
            "snapshot.json",
            ".env.local",
            "._Info.plist",
            "../outside",
            "/outside",
            "link",
            "MacOS/Player",
            "Resources/UI/connect.js",
            "Resources/notes.txt",
            "Resources/source/trace.jsonl",
            "Resources/source/state.sqlite3",
            "Resources/source/snapshot.json",
            "Resources/source/mix.wav",
            "Resources/source/models/small0.onnx",
            "Resources/source/models/final0.onnx",
            "Resources/source/models/nmp.onnx",
            "Resources/runtime/runtime.zip",
            "Resources/runtime/lib/libonnxruntime.1.dylib",
            "Resources/runtime/lib/site-packages/torch/__init__.py",
            "Resources/runtime/lib/site-packages/onnxruntime/capi/engine.so",
            "Resources/source/AnalysisPacks/active.json",
            "Resources/source/models/Beat.MLPackage/Manifest.json",
            "Resources/source/models/weights.SAFETENSORS",
            "Resources/source/models/kit.ort",
        ]:
            with self.subTest(path=path), ZipFile(io.BytesIO(), "w") as package:
                item = ZipInfo("BakTune/BakTune.app/Contents/" + path)
                if path == "link":
                    item.external_attr = stat.S_IFLNK << 16
                package.writestr(item, b"")
                with self.assertRaises(ValueError):
                    check_entries(package)


class MacStaging(unittest.TestCase):
    def setUp(self):
        self.root = Path(
            self.enterContext(tempfile.TemporaryDirectory(prefix="stage test "))
        ).resolve()
        self.mac = self.root / "tools/mac"
        self.mac.mkdir(parents=True)
        for name in ("stage.sh", "free-preview.sh", "prepare-beta.sh"):
            (self.mac / name).write_bytes(
                (Path(__file__).parent / "mac" / name).read_bytes()
            )
        self.stages = self.root / "artifacts/mac.noindex"

    def shell(self, command, ok=True):
        result = subprocess.run(
            ["/bin/bash", "-euc", command],
            cwd=self.root,
            check=False,
            capture_output=True,
            text=True,
            env={"PATH": f"{self.root}:/usr/bin:/bin"},
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result.stdout.strip()

    def test_redirects_and_failed_build(self):
        fail = "source tools/mac/stage.sh; stage_mac_output build"
        for link in (self.root / "artifacts", self.stages):
            link.parent.mkdir(exist_ok=True)
            link.symlink_to(self.root)
            self.shell(fail, ok=False)
            link.unlink()
        self.shell(fail + '; mkdir "$out/BakTune.app"; exit 1', ok=False)
        self.assertEqual(list(self.stages.iterdir()), [])

    def test_stamp_failure_discards_the_unfinished_bundle(self):
        desktop = self.root / "desktop"
        desktop.mkdir()
        for path, body in (
            (
                self.root / "git",
                'case "$1" in branch) echo main;; rev-parse) echo hash;; esac',
            ),
            (self.root / "plutil", "exit 1"),
            (
                desktop / "package-mac.sh",
                'source tools/mac/stage.sh; stage_mac_output build; mkdir "$out/BakTune.app"; trap - EXIT; echo "$out/BakTune.app"',
            ),
        ):
            path.write_text("#!/bin/bash\nset -eu\n" + body)
            path.chmod(0o700)
        self.shell("/bin/bash tools/mac/prepare-beta.sh", ok=False)
        self.assertEqual(list(self.stages.iterdir()), [])

    def test_wrapper_owns_only_its_generated_copies(self):
        def stub(path, text):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("#!/bin/bash\nset -eu\n" + text)
            path.chmod(0o700)

        stub(
            self.root / "git",
            'case "$1" in branch) echo main;; rev-parse) echo hash;; esac',
        )
        stub(self.root / "plutil", "echo hash")
        stub(self.root / ".venv/bin/python", 'test -d "$2/BakTune"')
        stage = "source tools/mac/stage.sh; stage_mac_output "
        stub(
            self.mac / "prepare-beta.sh",
            stage
            + 'build; mkdir "$out/BakTune.app"; trap - EXIT; echo "$out/BakTune.app"',
        )
        stub(
            self.mac / "release.sh",
            stage
            + 'release; test -d "$1"; mkdir "$out/BakTune"; touch "$out/BakTune-preview-arm64.zip" "$out/SHA256SUMS"; trap - EXIT; echo "$out"',
        )
        supplied = self.root / "supplied.app"
        supplied.mkdir()
        outputs = set()
        for arg in ("", " supplied.app"):
            out = Path(self.shell("/bin/bash tools/mac/free-preview.sh" + arg))
            outputs.add(out)
            self.assertEqual(out.parent, self.stages)
            self.assertEqual(
                {f.name for f in out.iterdir()},
                {"BakTune-preview-arm64.zip", "SHA256SUMS"},
            )
            self.assertTrue(supplied.is_dir())
            self.assertEqual(set(self.stages.iterdir()), outputs)
        stub(self.root / ".venv/bin/python", "exit 1")
        self.shell("/bin/bash tools/mac/free-preview.sh", ok=False)
        self.assertEqual(set(self.stages.iterdir()), outputs)
