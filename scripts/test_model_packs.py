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

import performance_analysis
from model_inference import unpack
from models import drum_bleed, registry, runtime
from studio import audio_io
from tempo_estimate import estimate
from track_index import TrackIndex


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

    def drum_archive(self, model=b"drums", extra=False):
        path = self.root / "Drum-Bleed-1.zip"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr(registry.PACKS["drums"].filename, model)
            z.writestr("NOTICE.md", b"attribution")
            if extra:
                z.writestr("other.onnx", model)
        data = path.read_bytes()
        pin = registry.Pack(
            path.name, "test", len(data), hashlib.sha256(data).hexdigest()
        )
        return path, pin

    def test_drum_archive_installs_only_the_inactive_model(self):
        path, pin = self.drum_archive()
        with patch.object(registry, "_DRUM_ARCHIVE", pin):
            registry.manage("import", "drums", path)
            self.assertFalse(registry.active())
            model = self.store / registry.PACKS["drums"].filename
            self.assertEqual(list(self.store.iterdir()), [model])
            self.assertEqual(model.read_bytes(), b"drums")
            self.install("runtime")
            registry.manage("enable", "drums")
            self.assertEqual(set(registry.active()), {"drums"})
            model.write_bytes(b"broken")
            registry.manage("import", "drums", path)
            self.assertFalse(registry.active())
            self.assertEqual(model.read_bytes(), b"drums")
        self.child.assert_not_called()

    def test_only_pinned_drum_archive_reaches_zip_parser(self):
        path, pin = self.drum_archive()
        link = self.root / "link.zip"
        link.symlink_to(path)
        data = path.read_bytes()
        with (
            patch.object(registry, "_DRUM_ARCHIVE", pin),
            patch.object(zipfile, "ZipFile") as parser,
        ):
            for key, source in (("guitar", path), ("runtime", path), ("drums", link)):
                with self.assertRaises(ValueError):
                    registry.manage("import", key, source)
            for bad in (data[:-1], data + b"!", b"!" + data[1:]):
                path.write_bytes(bad)
                with self.assertRaises(ValueError):
                    registry.manage("import", "drums", path)
            parser.assert_not_called()
        self.assertFalse(list(self.store.iterdir()))
        self.child.assert_not_called()

    def test_inner_drum_pin_failure_preserves_installation_and_selection(self):
        self.install("runtime", "drums")
        registry.manage("enable", "drums")
        before = {p: p.read_bytes() for p in self.store.iterdir()}
        for data, extra in ((b"wrong", False), (b"drums!", False), (b"drums", True)):
            path, pin = self.drum_archive(data, extra)
            with (
                patch.object(registry, "_DRUM_ARCHIVE", pin),
                self.assertRaises(ValueError),
            ):
                registry.manage("import", "drums", path)
            self.assertEqual({p: p.read_bytes() for p in self.store.iterdir()}, before)
        self.child.assert_not_called()

    def test_only_explicit_downloads_follow_bounded_https_redirects(self):
        packs = registry.manage("list")["packs"]
        self.assertEqual(
            {row["key"] for row in packs if row["download"]},
            {"runtime", "small", "full", "guitar"},
        )
        with self.assertRaisesRegex(ValueError, "No published download"):
            registry.manage("download", "drums")
        with self.assertRaises(ValueError):
            registry.manage("download", "https://invalid.example/file")
        self.child.assert_not_called()
        for key, spec in registry.PACKS.items():
            if key == "drums":
                continue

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
        self.assertEqual(self.child.call_count, 4)
        self.assertFalse(registry.active())

    def test_ensemble_is_one_explicit_choice_pinned_to_both_files(self):
        self.install("runtime", "small")
        registry.manage("enable", "small")
        with self.assertRaises((OSError, ValueError)):
            registry.manage("enable", "ensemble")
        self.install("full")
        self.assertEqual(set(registry.active()), {"small"})
        result = registry.manage("enable", "ensemble")
        self.assertTrue(result["modes"]["ensemble"])
        self.assertEqual(set(registry.active()), {"ensemble"})
        self.assertFalse(any(row["enabled"] for row in result["packs"]))
        signature = registry.signature()
        self.assertEqual(
            [k for k, *_ in signature], ["runtime", "ensemble", "ensemble"]
        )
        (self.store / registry.PACKS["full"].filename).write_bytes(b"broken")
        self.assertNotEqual(registry.signature(), signature)
        with self.assertRaises(ValueError):
            registry.manage("enable", "ensemble")
        self.install("full")
        registry.manage("enable", "full")
        self.assertEqual(set(registry.active()), {"full"})
        registry.manage("enable", "ensemble")
        registry.manage("remove", "small")
        self.assertEqual(registry.active(), {})
        self.install("small")
        self.assertEqual(registry.active(), {})
        self.child.assert_not_called()

    def test_no_implicit_consent_for_shared_weights(self):
        self.install("runtime", "guitar")
        registry.manage("enable", "guitar")
        self.assertIsNone(runtime.bass(self.root / "none", 44100, 0, 44100, []))
        self.assertFalse(registry.listing()["modes"]["bass"])
        previous = registry.signature()
        registry.manage("enable", "bass")
        self.assertEqual(set(registry.active()), {"bass", "guitar"})
        registry.manage("disable", "guitar")
        self.assertEqual(set(registry.active()), {"bass"})
        self.assertNotEqual(registry.signature(), previous)
        self.assertEqual(
            runtime.guitar(self.root / "none", 44100, 0, 44100, []), (None, set())
        )
        registry.manage("remove", "guitar")
        self.assertFalse(registry.active())
        for mode in ("bass", "ensemble"):
            for action in ("download", "import", "remove"):
                with self.assertRaises(ValueError):
                    registry.manage(action, mode)
        self.child.assert_not_called()

    def test_repair_does_not_restart_dependent_modes(self):
        self.install("runtime", "small", "full", "guitar", "drums")
        for mode in ("ensemble", "guitar", "bass", "drums"):
            registry.manage("enable", mode)
        (self.store / registry.PACKS["guitar"].filename).unlink()
        self.assertIn("guitar", registry.active())
        self.install("guitar")
        self.assertEqual(set(registry.active()), {"drums", "ensemble"})
        (self.store / registry.PACKS["full"].filename).write_bytes(b"bad")
        self.install("full")
        self.assertEqual(set(registry.active()), {"drums"})
        (self.store / registry.PACKS["runtime"].filename).unlink()
        self.install("runtime")
        self.assertFalse(registry.active())
        self.child.assert_not_called()

    def test_activation_roundtrip_does_not_alias_an_inflight_snapshot(self):
        self.install("runtime", "small")
        initial = registry.snapshot()
        registry.manage("enable", "small")
        (self.store / registry.PACKS["small"].filename).unlink()
        registry.manage("disable", "small")
        self.assertEqual(registry.signature(), [])
        self.assertNotEqual(registry.snapshot(), initial)
        self.assertEqual(registry.snapshot(), registry.snapshot())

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
        self.install("small", "full", "guitar", "drums")
        with self.assertRaises(ValueError):
            registry.manage("enable", "small")
        self.install("runtime")
        self.assertEqual(registry.signature(), [])
        for key in ("small", "guitar", "drums", "full"):
            registry.manage("enable", key)
        self.assertEqual(set(registry.active()), {"guitar", "drums", "full"})
        registry.manage("disable", "full")
        self.assertEqual(set(registry.active()), {"guitar", "drums"})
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
        self.install("runtime", "full")
        registry.manage("enable", "full")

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

    def test_default_installed_and_disabled_analysis_stays_offline(self):
        rate = 24000
        song = self.root / "song"
        song.mkdir()
        t = np.arange(rate // 2) / rate
        note = 0.5 * np.sin(2 * np.pi * 220 * t) * np.exp(-20 * t)
        path = song / "Guitar.wav"
        audio_io.write(path, np.tile(note, 16), rate, subtype="PCM_24")
        cfg = song / "config.json"
        cfg.write_text(
            json.dumps(
                {"instrument": "guitar", "bpm": 120, "tracks": {"guitar": [path.name]}}
            )
        )
        network = self.enterContext(patch.object(registry, "_fetch"))
        observed = []
        for state in ("absent", "installed", "disabled"):
            with self.subTest(state=state):
                if state == "installed":
                    self.install(*registry.PACKS)
                if state == "disabled":
                    for key in ("guitar", "small", "drums", "bass", "ensemble"):
                        registry.manage("enable", key)
                        registry.manage("disable", key)
                registry.manage("list")
                self.assertEqual(registry.signature(), [])
                for key in (*registry.BEATS, "guitar", "bass", "drums"):
                    with self.assertRaises(ValueError):
                        runtime.infer(key, note, rate)
                out = self.root / state
                with patch.object(runtime, "infer") as inference:
                    pulse = estimate(TrackIndex(song)).summary()
                    performance_analysis.analyze(cfg, out)
                result = json.loads((out / "summary.json").read_bytes())
                self.assertGreater(result["candidates"], 0)
                self.assertNotIn("model_evidence", result)
                self.assertNotIn("model_evidence", pulse)
                observed.append((pulse, (out / "hits.csv").read_bytes()))
                inference.assert_not_called()
                network.assert_not_called()
                self.child.assert_not_called()
                if state == "absent":
                    self.assertFalse(self.store.exists())
        self.assertEqual(observed, [observed[0]] * 3)

    def test_drum_features_require_explicit_activation_and_bounded_replies(self):
        events = np.zeros((6, 8))
        events[:, 0] = np.arange(6) * 100
        events[:, 1] = np.arange(6) % 3
        power = np.ones((6, 3, 7), dtype="f")
        inputs = (events, power, power, np.ones((6, 3), bool), 44100)
        rows = drum_bleed.features(*inputs[:-1])
        self.assertEqual(rows.shape, (6, drum_bleed.WIDTH))
        self.install("runtime", "drums")
        with patch.object(drum_bleed, "features") as vectorize:
            self.assertEqual(runtime.drums(*inputs), (None, []))
            vectorize.assert_not_called()
        with self.assertRaises(ValueError):
            runtime.infer("drums", rows, 44100)
        registry.manage("enable", "drums")
        for bad in (rows.ravel(), rows[:, :-1], rows + 5, rows * np.nan):
            with self.assertRaises(ValueError):
                runtime.infer("drums", bad, 44100)
        self.child.assert_not_called()
        self.child.return_value.stdout = b"[0,5]"
        self.assertEqual(
            runtime.drums(*inputs), ({"pack": "drums", "status": "evidence"}, [0, 5])
        )
        self.assertEqual(self.child.call_args.kwargs["input"], rows.tobytes())
        for bad in (b"null", b"[1, 1]", b"[true]", b"[0,6]", b"[-1]", b"{}"):
            self.child.return_value.stdout = bad
            self.assertEqual(
                runtime.drums(*inputs),
                ({"pack": "drums", "status": "dsp_fallback"}, []),
            )
        registry.manage("disable", "drums")
        self.child.reset_mock()
        self.assertEqual(runtime.drums(*inputs), (None, []))
        self.child.assert_not_called()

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

    def test_no_path_to_worker_and_fail_closed(self):
        path = self.root / "private.wav"
        rate = 24000
        audio_io.write(path, np.full(rate, 0.25), rate, subtype="PCM_24")
        self.assertEqual(runtime.guitar(path, rate, 0, rate, [12000]), (None, set()))
        self.assertIsNone(runtime.beats(path, rate, 0, rate, [120]))
        self.child.assert_not_called()
        self.install("runtime", "guitar", "small")
        for key in ("guitar", "small"):
            registry.manage("enable", key)
        self.child.return_value.stdout = b'{"onsets":[11995,20000],"sustained":[11995]}'
        status, hits = runtime.guitar(path, rate, 0, rate, [12000])
        self.assertEqual(hits, {12000})
        self.assertEqual(status["model"], 2)
        self.assertEqual(status["sustained"], 1)
        args, opts = self.child.call_args
        self.assertNotIn(str(path), str(args))
        self.assertEqual(len(opts["input"]), 4 * rate)
        self.assertEqual(opts["timeout"], 60)
        audio_io.write(path, np.full(2 * rate, 0.25), rate, subtype="PCM_24")
        logits = np.zeros((2, 100), dtype="<f4")
        logits[0, ::25] = 1
        logits[1, 0] = 1
        self.child.return_value.stdout = logits.tobytes()
        result = runtime.beats(path, rate, 50, 2 * rate - 50, [120])
        args, opts = self.child.call_args
        self.assertNotIn(str(path), str(args))
        self.assertEqual(args[0][-1], "mel-v1")
        self.assertEqual(len(opts["input"]), 100 * 128 * 4)
        self.assertEqual(result["beats"], [50, 12050, 24050, 36050])
        self.assertEqual(result["downbeats"], [50])
        self.assertEqual(result["status"], "agree")
        for response in (
            b"invalid",
            b"[false]",
            b"[24000]",
            b"[2,1]",
            b"[1.5]",
            b'{"onsets":[1],"sustained":[2]}',
            b'{"onsets":[1],"sustained":[true]}',
            b'{"onsets":[1],"sustained":[1],"private":[]}',
            b'{"onsets":[1]}',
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
