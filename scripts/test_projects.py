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


class ListeningReports(unittest.TestCase):
    def rank(self, csv, *, pitched=False):
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder)
            (report / "hits.csv").write_text(csv, encoding="utf-8-sig")
            data = {"sample_rate": 48000, "model_supported": [12000]}
            return p.ranked_hits(report, pitched, data, "backing")

    def test_legacy_columns_and_reference_order(self):
        rows, count = self.rank(
            "source,beat,sub,seconds,vs_grid_ms,vs_backing_ms,flags,bar\n"
            'kick1,2,e,0.25,2,-30,"edge,listen",1\n\n'
            "snare1,1,1,0.5,24,,,2\n"
        )
        self.assertEqual(count, 2)
        self.assertEqual([r["sample"] for r in rows], [12000, 24000])
        self.assertEqual([r["backing"] for r in rows], ["-30", ""])
        self.assertEqual([r["model_supported"] for r in rows], [True, False])
        self.assertEqual(rows[0]["flags"], "edge,listen")
        self.assertNotIn("suggested_samples", rows[0])
        self.assertNotIn("lead", rows[0])

    def test_string_columns_preserve_empty_and_zero_proposals(self):
        rows, count = self.rank(
            "sample,bar,beat,sub,source,vs_grid_ms,flags,vs_reference_ms,"
            "hold_ms,gap_ms,attack_db_rel,editable,confidence,suggested_samples\n"
            "12000,1,2,&,bass1,4,,0,123.4,,-11.2,0,0.875,0\n",
            pitched=True,
        )
        self.assertEqual(count, 1)
        event = rows[0]
        self.assertEqual(event["sample"], 12000)
        self.assertEqual(event["reference_ms"], 0.0)
        self.assertEqual(event["hold_ms"], 123.4)
        self.assertIsNone(event["gap_ms"])
        self.assertEqual(event["attack_db_rel"], -11.2)
        self.assertEqual(event["editable"], 0)
        self.assertEqual(event["confidence"], 0.875)
        self.assertEqual(event["suggested_samples"], 0)
        self.assertIsNone(event["matched_sample"])
        self.assertIsNone(event["timing_basis"])

    def test_pattern_evidence_reaches_player(self):
        rows, _ = self.rank(
            "sample,bar,beat,sub,source,vs_grid_ms,flags,vs_reference_ms,hold_ms,gap_ms,attack_db_rel,suggested_samples,"
            "detection_basis,location_basis,timing_basis,edit_basis\n"
            "12000,1,2,&,bass1,14,,0,,,,0,marker,estimated,within_pattern,held\n",
            pitched=True,
        )
        self.assertEqual(rows[0]["timing_basis"], "within_pattern")
        self.assertEqual(rows[0]["edit_basis"], "held")

    def test_empty_reports_and_truncated_proposals(self):
        self.assertEqual(self.rank(""), ([], 0))
        header = "bar,beat,sub,source,vs_grid_ms,flags,sample,suggested_samples\n"
        self.assertEqual(self.rank(header), ([], 0))
        with self.assertRaises(ValueError):
            self.rank(header + "1,1,1,kick1,0,,123\n")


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

    def test_scan_does_not_load_analyzer_or_inference(self):
        # Use a clean interpreter. Other tests exercise the real DSP first.
        probe = """
import json, sys
from desktop_worker import execute
scan = execute({"action": "scan", "folder": sys.argv[1]})
print(json.dumps({
    "frames": [t["frames"] for t in scan["tracks"]],
    "loaded": sorted({"numpy", "scipy", "onnxruntime", "model_inference"} & sys.modules.keys()),
}))
"""
        result = subprocess.check_output(
            [sys.executable, "-EsB", "-c", probe, str(self.folder)],
            cwd=Path(p.__file__).parent,
            env={**os.environ, "HOME": str(self.root)},
        )
        self.assertEqual(json.loads(result), {"frames": [96000] * 3, "loaded": []})

    def test_automatic_tempo_rechecked_after_copy(self):
        import project_link
        import session_setup as setup

        home = self.root / "connection"
        home.mkdir()
        (home / "folder.txt").write_text(str(self.folder))
        self.enterContext(patch.object(project_link, "HOME", home))
        self.enterContext(patch.object(setup, "beat_settings", return_value=((), None)))
        scanned = p.scan(self.folder)
        snapshot = setup.fingerprint(scanned)
        ids = [snapshot[t["id"]] for t in self.tracks[:2]]
        setup.suggest(
            home, "drums", ids, 120, estimated_from=ids, settings=setup.beat_settings()
        )
        hint = setup.proposal(home, scanned)
        self.assertIsNotNone(hint)
        req = {
            **self.req,
            "estimateId": hint["id"],
            "snapshot": snapshot,
            "embed": True,
        }
        for invalid in (
            {"estimateId": "superseded"},
            {"bpm": 60},
            {"tempoChanges": ["1:95:4/4"]},
        ):
            with self.assertRaisesRegex(ValueError, "추정 템포"):
                p.dispatch({**req, **invalid})
            self.assertFalse(self.project.exists())

        copy = shutil.copyfile

        def expire(src, dest):
            result = copy(src, dest)
            setup.retire_estimate(home)
            return result

        with (
            patch.object(shutil, "copyfile", side_effect=expire),
            self.assertRaisesRegex(ValueError, "추정 템포"),
        ):
            p.dispatch(req)
        self.assertFalse(self.project.exists())
        # A musician can confirm the same number without the old hint.
        self.assertEqual(p.dispatch(self.req)["bpm"], 120)

    def test_current_tempo_does_not_follow_embedded_paths(self):
        hint = {"estimated": True, "id": "initial", "bpm": 120}
        with patch("session_setup.matching_hint", return_value=hint) as check:
            state = p.dispatch({**self.req, "estimateId": "initial", "embed": True})
        self.assertEqual(state["bpm"], 120)
        self.assertEqual(check.call_count, 2)
        self.assertEqual(*check.call_args_list)
        self.assertNotIn("estimateId", (self.project / "project.json").read_text())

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
            run.return_value = {
                "model_evidence": {"beats": {"pack": "small", "status": "dsp_fallback"}}
            }
            self.assertFalse(p.cached_analysis(self.project)["cached"])
            run.return_value = {
                "model_evidence": {"beats": {"pack": "small", "status": "agree"}}
            }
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
            patch(
                "models.registry.signature", side_effect=[[], enabled, [], [], [], []]
            ),
        ):
            self.assertFalse(p.cached_analysis(self.project)["cached"])
            self.assertFalse(p.cached_analysis(self.project)["cached"])
            self.assertTrue(p.cached_analysis(self.project)["cached"])
            self.assertEqual(run.call_count, 2)

    def test_disable_while_waiting_does_not_replay_enabled_cache(self):
        p.dispatch(self.req)
        enabled = (("runtime", "digest"), ("small", "digest"))
        advice = {"model_evidence": {"beats": {"pack": "small", "status": "agree"}}}
        with (
            patch.object(p, "_run_engine", side_effect=[advice, {}]) as run,
            patch.object(p.registry, "snapshot", return_value=(enabled, 1)) as snapshot,
        ):
            self.assertFalse(p.cached_analysis(self.project)["cached"])
            self.assertTrue(p.cached_analysis(self.project)["cached"])
            snapshot.side_effect = [(enabled, 1), ((), 2), ((), 2)]
            result = p.cached_analysis(self.project)
            self.assertNotIn("model_evidence", result)
            self.assertFalse(result["cached"])
            self.assertEqual(run.call_count, 2)

    def test_transient_activation_never_publishes_under_dsp_key(self):
        p.dispatch(self.req)
        advice = {"model_evidence": {"drums": {"pack": "drums", "status": "evidence"}}}
        with (
            patch.object(p, "_run_engine", side_effect=[advice, {}, {}]) as run,
            patch.object(p.registry, "snapshot") as snapshot,
        ):
            # Both endpoints are DSP-only but the user changed preferences twice.
            snapshot.side_effect = [((), 1), ((), 3), ((), 3), ((), 5)]
            with self.assertRaisesRegex(ValueError, "모델"):
                p.cached_analysis(self.project)
            self.assertFalse(p.cached_analysis(self.project)["cached"])
            self.assertFalse(list(p._cache().glob("*.json")))
            snapshot.side_effect = None
            snapshot.return_value = ((), 5)
            self.assertFalse(p.cached_analysis(self.project)["cached"])
            # Stable requests may reuse the same semantic choice across generations.
            snapshot.return_value = ((), 7)
            self.assertTrue(p.cached_analysis(self.project)["cached"])
            self.assertEqual(run.call_count, 3)

    def test_cache_rejects_unselected_pack_even_with_valid_digest(self):
        p.dispatch(self.req)
        enabled = (("runtime", "digest"), ("small", "digest"))
        bad = {"model_evidence": {"beats": {"pack": "ensemble", "status": "agree"}}}
        with (
            patch.object(p.registry, "snapshot", return_value=(enabled, 1)),
            patch.object(p, "_run_engine", side_effect=[bad, {}, {}]) as run,
        ):
            with self.assertRaisesRegex(ValueError, "모델"):
                p.cached_analysis(self.project)
            self.assertFalse(p.cached_analysis(self.project)["cached"])
            target = next(p._cache().glob("*.json"))
            p._write(
                target, {"key": target.stem, "result": bad, "digest": p._digest(bad)}
            )
            result = p.cached_analysis(self.project)
            self.assertFalse(result["cached"])
            self.assertNotIn("model_evidence", result)
            self.assertEqual(run.call_count, 3)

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
