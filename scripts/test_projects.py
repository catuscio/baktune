"""Temporary Mac project, cache, crash recovery and concurrent writer checks."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import numpy as np

import projects as p
from studio import audio_io


class Projects(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.folder = self.root / "녹음"
        self.folder.mkdir()
        self.project = self.root / "곡.baktune"
        self.enterContext(patch.object(p, "APP", self.root / "app"))
        self.enterContext(patch.object(p, "DEFAULT_CACHE", self.root / "cache"))
        x = np.zeros(96000)
        x[5000:10000] = np.sin(np.arange(5000) * 0.2) * 0.3
        for i, name in enumerate(("01 킥.wav", "02 Snare.WAV", "03 리듬 기타.wav")):
            audio_io.write(
                self.folder / name, np.roll(x, i * 500), 48000, subtype="PCM_24"
            )
        self.tracks = p.scan(self.folder)["tracks"]
        self.req = {
            "action": "create",
            "folder": str(self.folder),
            "project": str(self.project),
            "bpm": 120,
            "microphones": [t["id"] for t in self.tracks[:2]],
            "reference": self.tracks[2]["id"],
        }

    def test_reference_ignores_other_performances(self):
        original = self.tracks[2]["path"]
        shutil.copyfile(original, self.folder / "04 rhythm.wav")
        state = p.dispatch(self.req)
        self.assertEqual(len(state["tracks"]), 4)
        self.assertEqual(p._analysis_tracks(state)[0]["rhythm"], [original])
        state["reference"] = None
        self.assertEqual(len(p._analysis_tracks(state)[0]["rhythm"]), 2)

    def test_roles_and_input_safety(self):
        source = Path(self.tracks[0]["path"])
        (self.folder / "link.wav").symlink_to(source)
        (self.folder / ".private.wav").write_bytes(source.read_bytes())
        self.assertEqual(
            [t["role"] for t in p.scan(self.folder)["tracks"]],
            ["kick", "snare", "rhythm"],
        )
        with self.assertRaises(ValueError):
            p.dispatch(
                {
                    **self.req,
                    "microphones": [self.tracks[0]["id"], self.tracks[2]["id"]],
                }
            )
        audio_io.write(source, np.zeros(44100), 44100, subtype="PCM_24")
        with self.assertRaisesRegex(ValueError, "DAW"):
            p.dispatch(self.req)
        self.assertFalse(self.project.exists())

    def test_embed_and_storage(self):
        with (
            patch.object(
                shutil, "disk_usage", return_value=shutil._ntuple_diskusage(1, 1, 0)
            ),
            self.assertRaisesRegex(ValueError, "MB"),
        ):
            p.dispatch({**self.req, "embed": True})
        self.assertFalse(self.project.exists())
        p.dispatch({**self.req, "embed": True})
        self.folder.rename(self.root / "unplug")
        new = self.project.rename(self.root / "new.baktune")
        state = p.open_project(new)
        self.assertTrue(state["ready"])
        self.assertTrue(
            all(Path(t["path"]).is_relative_to(new) for t in state["tracks"])
        )
        stats = p.dispatch({"action": "storage", "project": str(new)})
        self.assertEqual(stats["reference_bytes"], 0)
        self.assertGreater(stats["project_bytes"], sum(t["bytes"] for t in self.tracks))

    def test_relink_and_keep_decisions(self):
        p.dispatch(self.req)
        decisions = self.project / "decisions" / "manual.json"
        decisions.write_text("approved")
        old = Path(self.tracks[0]["path"])
        new = old.rename(self.root / "new.wav")
        self.assertEqual(p.open_project(self.project)["tracks"][0]["status"], "missing")
        old.write_bytes(Path(self.tracks[1]["path"]).read_bytes())
        self.assertEqual(
            p.open_project(self.project, quick=True)["tracks"][0]["status"], "changed"
        )
        req = {
            "action": "relink",
            "project": str(self.project),
            "id": self.tracks[0]["id"],
            "revision": 1,
        }
        with self.assertRaises(ValueError):
            p.dispatch({**req, "path": str(old)})
        state = p.dispatch({**req, "path": str(new)})
        self.assertTrue(state["ready"])
        with self.assertRaises(ValueError):
            p.dispatch({**req, "path": str(new)})
        self.assertEqual(decisions.read_text(), "approved")

    def test_explicit_manifest_recovery(self):
        p.dispatch(self.req)
        manifest = self.project / "project.json"
        saved = manifest.read_bytes()
        with self.assertRaises(ValueError):
            p.recover_manifest(self.project)
        manifest.write_bytes(b"{")
        offer = p.recover_manifest(self.project)
        self.assertEqual(manifest.read_bytes(), b"{")
        manifest.write_bytes(b"broken")
        with self.assertRaises(ValueError):
            p.recover_manifest(self.project, offer["proof"])
        p.recover_manifest(self.project, p.recover_manifest(self.project)["proof"])
        self.assertEqual(manifest.read_bytes(), saved)
        self.assertEqual(
            next((self.project / "history").glob("damaged-*.bak")).read_bytes(),
            b"broken",
        )
        manifest.unlink()
        (self.project / "history/published.json").unlink()
        with self.assertRaises(ValueError):
            p.recover_manifest(self.project)

    def test_crash_and_retry(self):
        p.dispatch(self.req)
        plan = {"id": "a", "kind": "drums"}
        cmd = """import os,sys,projects
real=projects._write
def cut(path,*args,**kwargs):
    if path.name=="project.json": os._exit(81)
    real(path,*args,**kwargs)
projects._write=cut
projects.record_version(sys.argv[1],1,{"id":"a","kind":"drums"})"""
        result = subprocess.run(
            [sys.executable, "-c", cmd, str(self.project)],
            cwd=Path(p.__file__).parent,
            check=False,
        )
        self.assertEqual(result.returncode, 81)
        self.assertIsNone(p.open_project(self.project)["current"])
        self.assertEqual(p.record_version(self.project, 1, plan)["current"], "a")
        self.assertEqual(p.version(self.project, "a"), plan)
        with self.assertRaises(ValueError):
            p.record_version(self.project, 2, {"id": "a"})
        (self.project / "versions/a.json").write_text("{}")
        with self.assertRaises(ValueError):
            p.open_project(self.project)

    def test_concurrent_versions(self):
        p.dispatch(self.req)

        def attempt(i):
            try:
                with p.lock(self.project):
                    p.record_version(self.project, 1, {"id": str(i)})
                return True
            except ValueError:
                return False

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(attempt, [1, 2])), 1)
        self.assertEqual(len(p.open_project(self.project)["versions"]), 1)

    def test_edit_geometry_invalidates_suggestions(self):
        p.dispatch(self.req)
        original = p._sha

        def changed(path, job=None):
            return "a" * 64 if path.name == "group_edits.py" else original(path, job)

        with patch.object(p, "_run_engine", return_value={}) as run:
            p.cached_analysis(self.project)
            with patch.object(p, "_sha", side_effect=changed):
                self.assertFalse(p.cached_analysis(self.project)["cached"])
                self.assertTrue(p.cached_analysis(self.project)["cached"])
            self.assertEqual(run.call_count, 2)

    def test_model_cache_signature_and_fallback(self):
        p.dispatch(self.req)
        with (
            patch.object(p, "_run_engine", return_value={}) as run,
            patch("models.registry.signature", return_value=[]) as signature,
        ):
            p.cached_analysis(self.project)
            self.assertTrue(p.cached_analysis(self.project)["cached"])
            signature.return_value = [("small", "digest")]
            run.return_value = {"model_evidence": {"beats": {"status": "dsp_fallback"}}}
            self.assertFalse(p.cached_analysis(self.project)["cached"])
            run.return_value = {"model_evidence": {"beats": {"status": "agree"}}}
            self.assertFalse(p.cached_analysis(self.project)["cached"])
            self.assertTrue(p.cached_analysis(self.project)["cached"])
            self.assertEqual(run.call_count, 3)

    def test_beat_analysis_cache_follows_selected_mic_order(self):
        p.dispatch(self.req)
        other = self.root / "reversed.baktune"
        p.dispatch(
            {
                **self.req,
                "project": str(other),
                "microphones": [t["id"] for t in reversed(self.tracks[:2])],
            }
        )
        with (
            patch.object(p, "_run_engine", return_value={}) as run,
            patch("models.registry.signature", return_value=[]) as signature,
        ):
            self.assertFalse(p.cached_analysis(self.project)["cached"])
            self.assertTrue(p.cached_analysis(other)["cached"])
            for pack in ("small", "full"):
                signature.return_value = [("runtime", "digest"), (pack, "digest")]
                for path, role in ((self.project, "kick"), (other, "snare")):
                    self.assertFalse(p.cached_analysis(path)["cached"])
                    self.assertEqual(
                        p._beat_role(run.call_args.args[0]["tracks"]), role
                    )
                for path in (self.project, other):
                    self.assertTrue(p.cached_analysis(path)["cached"])
            self.assertEqual(run.call_count, 5)

    def test_model_change_during_analysis_does_not_publish_cache(self):
        p.dispatch(self.req)
        enabled = [("runtime", "digest"), ("small", "digest")]
        with (
            patch.object(p, "_run_engine", return_value={}) as run,
            patch("models.registry.signature", side_effect=[[], enabled, [], [], []]),
        ):
            self.assertFalse(p.cached_analysis(self.project)["cached"])
            self.assertFalse(p.cached_analysis(self.project)["cached"])
            self.assertTrue(p.cached_analysis(self.project)["cached"])
            self.assertEqual(run.call_count, 2)

    def test_dedupe_corruption_rebuild_and_safe_prune(self):
        p.dispatch(self.req)
        with patch.object(p, "_run_engine", wraps=p._run_engine) as run:
            with ThreadPoolExecutor(2) as pool:
                results = list(pool.map(p.cached_analysis, [self.project] * 2))
            self.assertEqual(run.call_count, 1)
            self.assertEqual(sorted(r["cached"] for r in results), [False, True])
            cache = next(p._cache().glob("*.json"))
            cache.write_text("corrupt")
            self.assertFalse(p.cached_analysis(self.project)["cached"])
            self.assertEqual(run.call_count, 2)
            with p._exclusive(cache.with_suffix(".lock")):
                self.assertEqual(p.dispatch({"action": "clean"})["freed_bytes"], 0)
            link = p._cache() / ("f" * 64 + ".json")
            link.symlink_to(self.project / "sources.json")
            self.assertGreater(p.dispatch({"action": "clean"})["freed_bytes"], 0)
            self.assertTrue(link.exists())
            self.assertTrue(p.open_project(self.project)["ready"])
            self.assertFalse(p.cached_analysis(self.project)["cached"])
            self.assertEqual(run.call_count, 3)
            cache.touch()
            os.utime(cache, (1, 1))
            self.assertGreater(p._storage(None, prune=True)["freed_bytes"], 0)

    def test_cancel_never_publishes(self):
        p.dispatch(self.req)
        started = threading.Event()

        def pause(*_):
            started.set()
            time.sleep(0.15)
            return {"test": True}

        with (
            patch.object(p, "_run_engine", side_effect=pause),
            ThreadPoolExecutor(1) as pool,
        ):
            task = pool.submit(p.cached_analysis, self.project, "one")
            self.assertTrue(started.wait(timeout=4))
            p.dispatch({"action": "cancel", "job": "one"})
            with self.assertRaises(InterruptedError):
                task.result(timeout=5)
        self.assertFalse(list(p._cache().glob("*.json")))
        with self.assertRaises(ValueError):
            p.dispatch({"action": "cancel", "job": "../outside"})

    def test_location_and_symlinks(self):
        p.dispatch(self.req)
        ext = self.root / "disk"
        ext.mkdir()
        p.dispatch({"action": "cache_location", "folder": str(ext)})
        self.assertTrue(p._cache().is_relative_to(ext))
        ext.rename(self.root / "unplugged")
        with self.assertRaises(ValueError):
            p.dispatch({"action": "storage"})
        p.dispatch({"action": "cache_location", "folder": None})
        (self.project / "versions").rmdir()
        (self.project / "versions").symlink_to(self.folder)
        with self.assertRaises(ValueError):
            p.record_version(self.project, 1, {"id": "invalid"})
        self.assertFalse((self.folder / "invalid.json").exists())

    def test_cli(self):
        result = subprocess.run(
            [sys.executable, "-Es", p.__file__],
            input=json.dumps(self.req),
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertTrue(json.loads(result.stdout)["ready"])

    def test_create_fails_closed_after_folder_changed(self):
        original = {t["id"]: t["role"] for t in self.tracks}
        (self.folder / "unexpected.wav").write_bytes(b"damaged")
        with self.assertRaisesRegex(ValueError, "목록"):
            p.dispatch({**self.req, "roles": original})
        tracks = p.scan(self.folder)["tracks"]
        self.assertEqual(tracks[-1]["role"], "skip")
        self.assertTrue(p.dispatch(self.req)["ready"])

    def test_rename_only_reuses_analysis_and_preserves_other_files(self):
        p.dispatch(self.req)
        with patch.object(p, "_run_engine", return_value={"count": 1}) as run:
            p.cached_analysis(self.project)
            old = Path(self.tracks[2]["path"])
            old.rename(old.with_name("03 rhythm guitar.wav"))
            new = self.root / "new.baktune"
            p.dispatch(
                {
                    **self.req,
                    "project": str(new),
                    "reference": p.scan(self.folder)["tracks"][2]["id"],
                }
            )
            refreshed = p.cached_analysis(new)
            self.assertTrue(refreshed["cached"])
            self.assertEqual(refreshed["sources"]["rhythm1"], "03 rhythm guitar.wav")
            self.assertEqual(run.call_count, 1)
            unrelated = p._cache() / ("0" * 64 + ".json")
            unrelated.write_text("not a cache")
            p.dispatch({"action": "clean"})
            self.assertEqual(unrelated.read_text(), "not a cache")
