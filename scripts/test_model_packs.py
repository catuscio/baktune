"""Offline optional pack lifecycle and inference isolation. No customer data."""

import hashlib
import io
import json
import stat
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import numpy as np

from model_inference import unpack
from models import registry, runtime
from studio import audio_io


class ModelPacks(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.store = self.root / "packs"
        self.enterContext(patch.object(registry, "ROOT", self.store))
        self.enterContext(patch.object(registry, "supported", return_value=True))
        packs = {}
        for key, spec in registry.PACKS.items():
            data = key.encode()
            (self.root / key).write_bytes(data)
            packs[key] = registry.Pack(
                spec.filename,
                "test",
                len(data),
                hashlib.sha256(data).hexdigest(),
                spec.url,
            )
        self.enterContext(patch.object(registry, "PACKS", packs))
        self.child = self.enterContext(patch.object(subprocess, "run"))

    def install(self, *keys):
        for key in keys:
            registry.manage("import", key, self.root / key)

    def test_only_explicit_downloads_follow_bounded_https_redirects(self):
        packs = registry.manage("list")["packs"]
        self.assertTrue(all(row["download"] for row in packs))
        with self.assertRaises(ValueError):
            registry.manage("download", "https://invalid.example/file")
        self.child.assert_not_called()
        for key, spec in registry.PACKS.items():

            def fetch(command, check, timeout, key=key, spec=spec):
                self.assertTrue(check)
                self.assertLessEqual(timeout, 100)
                self.assertEqual(command[:2], ["/usr/bin/curl", "-q"])
                self.assertEqual(command[-1], spec.url)
                self.assertTrue(spec.url.startswith("https://"))
                self.assertIn("--location", command)
                for flag in ("--proto", "--proto-redir"):
                    self.assertEqual(command[command.index(flag) + 1], "=https")
                self.assertEqual(command[command.index("--max-redirs") + 1], "4")
                self.assertEqual(
                    command[command.index("--max-filesize") + 1], str(spec.size)
                )
                Path(command[command.index("-o") + 1]).write_bytes(key.encode())

            self.child.side_effect = fetch
            registry.manage("download", key)
            self.assertEqual((self.store / spec.filename).read_bytes(), key.encode())
        self.assertEqual(self.child.call_count, len(packs))
        self.assertFalse(registry.active())

    def test_bad_download_preserves_verified_file_and_selection(self):
        self.install("runtime", "small")
        registry.manage("enable", "small")
        before = registry.signature()
        expected = set(self.store.iterdir())

        def corrupt(args, **kwargs):
            Path(args[args.index("-o") + 1]).write_bytes(b"wrong")

        self.child.side_effect = corrupt
        with self.assertRaises(ValueError):
            registry.manage("download", "small")
        self.assertEqual(registry.signature(), before)
        self.assertEqual(set(self.store.iterdir()), expected)
        self.assertEqual(
            (self.store / registry.PACKS["small"].filename).read_bytes(), b"small"
        )

    def test_explicit_enable_and_mutually_exclusive_beat_models(self):
        self.assertFalse(registry.active())
        self.assertTrue(
            all(r["state"] == "absent" for r in registry.listing()["packs"])
        )
        self.assertFalse(self.store.exists())
        self.install("small", "full", "guitar")
        with self.assertRaises(ValueError):
            registry.manage("enable", "small")
        self.install("runtime")
        self.assertEqual(registry.signature(), [])
        for key in ("small", "guitar", "full"):
            registry.manage("enable", key)
        self.assertEqual(set(registry.active()), {"guitar", "full"})
        registry.manage("disable", "full")
        self.assertEqual(set(registry.active()), {"guitar"})
        registry.manage("remove", "runtime")
        self.assertFalse(registry.active())
        self.child.assert_not_called()

    def test_install_lock_blocks_concurrent_model_activation(self):
        self.install("runtime", "small")
        with registry.lock_file(self.root / ".setup.lock") as lock:
            registry.acquire(lock)
            with self.assertRaises(BlockingIOError):
                registry.manage("enable", "small")
        self.assertFalse(registry.active())

    def test_wrong_digest_corruption_and_symlinks(self):
        self.install("runtime", "guitar")
        registry.manage("enable", "guitar")
        before = registry.signature()
        model = self.store / registry.PACKS["guitar"].filename
        bad = self.root / "bad"
        bad.write_bytes(b"------")
        with self.assertRaises(ValueError):
            registry.manage("import", "guitar", bad)
        self.assertEqual(model.read_bytes(), b"guitar")
        model.write_bytes(b"bad")
        self.assertNotEqual(before, registry.signature())
        self.assertIn("invalid", [r["state"] for r in registry.listing()["packs"]])
        model.unlink()
        model.symlink_to(self.root / "guitar")
        with self.assertRaises(ValueError):
            registry.manage("enable", "guitar")
        (self.store / "active.json").write_text("not json")
        self.assertFalse(registry.active())
        target = self.root / "alias"
        target.symlink_to(self.store)
        with patch.object(registry, "ROOT", target), self.assertRaises(OSError):
            registry.manage("remove", "guitar")

    def test_corrupt_preferences_preserve_dsp_and_beat_exclusivity(self):
        self.install("runtime", "small", "full", "guitar")
        prefs = {k: registry.PACKS[k].digest for k in ("small", "full", "guitar")}
        (self.store / "active.json").write_text(json.dumps(prefs))
        self.assertEqual(set(registry.active()), {"guitar"})
        self.assertIsNone(runtime.beats(self.root / "missing.wav", 24000, 0, 10, []))
        self.child.assert_not_called()
        self.store.chmod(0o755)
        self.assertFalse(registry.active())
        self.assertEqual(registry.signature(), [])
        cycle = self.root / "cycle"
        cycle.symlink_to(cycle)
        with patch.object(registry, "ROOT", cycle):
            self.assertFalse(registry.active())
            self.assertEqual(registry.signature(), [])

    def test_timeout_cleans_extracted_runtime(self):
        def timeout(*args, **kwargs):
            nonlocal artifact
            artifact = Path(kwargs["env"]["TMPDIR"]) / "extracted"
            artifact.write_bytes(b"partial")
            raise subprocess.TimeoutExpired("worker", 60)

        artifact = None
        self.child.side_effect = timeout
        with self.assertRaises(subprocess.TimeoutExpired):
            runtime.infer("full", np.zeros(200), 24000)
        assert artifact is not None
        self.assertFalse(artifact.exists())

    def test_archive_rejects_escape_link_and_startup_files(self):
        for name in ("../escape", "bad\\file", "evil.pth", "evil.pyc", "link"):
            content = io.BytesIO()
            with zipfile.ZipFile(content, "w") as z:
                info = zipfile.ZipInfo(name)
                if name == "link":
                    info.external_attr = stat.S_IFLNK << 16
                z.writestr(info, b"../escape")
            with self.assertRaises(ValueError):
                unpack(content.getvalue(), self.store)
        self.assertFalse((self.root / "escape").exists())

    def test_pcm_only_child_and_fail_closed(self):
        path = self.root / "private.wav"
        rate = 24000
        audio_io.write(path, np.full(rate, 0.25), rate, subtype="PCM_24")
        self.assertEqual(runtime.guitar(path, rate, 0, rate, [12000]), (None, set()))
        self.assertIsNone(runtime.beats(path, rate, 0, rate, [120]))
        self.child.assert_not_called()
        self.install("runtime", "guitar", "small")
        for key in ("guitar", "small"):
            registry.manage("enable", key)
        self.child.return_value.stdout = b"[11995,20000]"
        status, hits = runtime.guitar(path, rate, 0, rate, [12000])
        self.assertEqual(hits, {12000})
        self.assertEqual(status["model"], 2)
        args, opts = self.child.call_args
        self.assertNotIn(str(path), str(args))
        self.assertEqual(len(opts["input"]), 4 * rate)
        self.assertEqual(opts["timeout"], 60)
        self.child.return_value.stdout = json.dumps(
            {"bpm": 120, "beats": [0, 0.5], "downbeats": [0]}
        ).encode()
        result = runtime.beats(path, rate, 50, rate - 50, [120])
        self.assertEqual(result["beats"], [50, 12050])
        self.assertEqual(result["status"], "agree")
        for response in (
            b"invalid",
            b"[false]",
            b"[24000]",
            b"[2,1]",
            b"[1.5]",
            b'{"bpm":NaN,"beats":[],"downbeats":[]}',
        ):
            self.child.return_value.stdout = response
            self.assertEqual(
                runtime.guitar(path, rate, 0, rate, [12000]),
                ({"pack": "guitar", "status": "dsp_fallback"}, set()),
            )
            self.assertEqual(
                runtime.beats(path, rate, 0, rate, [120])["status"], "dsp_fallback"
            )
        self.child.side_effect = subprocess.TimeoutExpired("worker", 60)
        self.assertEqual(
            runtime.beats(path, rate, 0, rate, [120])["status"], "dsp_fallback"
        )
