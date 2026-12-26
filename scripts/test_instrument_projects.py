"""The same folder, authorizations and revisions apply to any performance."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import projects
from core.tracks import STYLES, channel_groups
from desktop_errors import message
from desktop_worker import _connected_song, execute
from project_link import current_share, exchange, select_project
from studio import audio_io


class Instruments(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        self.folder = self.root / "stems"
        self.folder.mkdir()
        self.enterContext(patch.object(projects, "APP", self.root / "app"))
        self.enterContext(patch.object(projects, "DEFAULT_CACHE", self.root / "cache"))
        rate = 24000
        secs = np.arange(rate * 5) / rate
        for index, name in enumerate(["a", "b", "c", "d"]):
            phase = (secs - 0.005 * index) % 0.5
            x = np.sin(2 * np.pi * (82 + index) * phase) * 0.45 * np.exp(-18 * phase)
            samples = np.stack([x, -x * 0.7], axis=1) if index == 0 else x
            audio_io.write(self.folder / f"{name}.WAV", samples, rate, subtype="PCM_24")
        self.ids = [r["id"] for r in projects.scan(self.folder)["tracks"]]

    def request(self, name, **options):
        primary, other = {
            "drums": ("kick", "guitar"),
            "guitar": ("lead", "kick"),
            "bass": ("bass", "snare"),
        }[name]
        roles = [primary, "other", primary, other]
        return {
            "action": "create",
            "instrument": name,
            "bpm": 120,
            "folder": str(self.folder),
            "project": str(self.root / (name + ".baktune")),
            "microphones": self.ids[:2],
            "roles": dict(zip(self.ids, roles, strict=True)),
            "confirmed": True,
            "reference": self.ids[3],
            **options,
        }

    def test_auto_link_only_for_a_ready_song_in_the_connected_folder(self):
        home = projects.APP
        home.mkdir(exist_ok=True)
        marker = home / "folder.txt"
        for instrument, embedded in (("drums", False), ("guitar", True)):
            with self.subTest(embedded=embedded):
                p = projects.dispatch(self.request(instrument, embed=embedded))
                self.assertFalse(_connected_song(p, home))
                marker.write_text(str(self.folder))
                self.assertTrue(_connected_song(p, home))
                self.assertFalse(_connected_song({**p, "ready": False}, home))
                marker.write_text(str(self.root / "stems-old"))
                self.assertFalse(_connected_song(p, home))
                marker.unlink()
        self.assertFalse(current_share(home))

    def test_draft_is_private_portable_and_never_overwrites_another_editor(self):
        song = projects.dispatch(self.request("bass", embed=True))
        root = Path(song["project"])
        req = {"action": "comparison_draft", "project": str(root), "id": song["id"]}
        self.assertEqual(execute(req), {"draftToken": None, "sections": []})
        row = {"first": 2, "last": 1, "bar": 1, "beat": 1.25, "ms": 0, "sample": 77}
        edit = {**req, "revision": 1, "sections": [row], "draftToken": None}
        manifest = (root / "project.json").read_bytes()
        with patch.object(projects, "_sha", side_effect=AssertionError("read audio")):
            first = execute(edit)
            self.assertTrue(execute(edit)["conflict"])
            second = execute({**edit, **first})
            self.assertNotEqual(first, second)
            self.assertTrue(execute({**edit, **first, "sections": []})["conflict"])
            self.assertTrue(execute({**edit, **second, "revision": 2})["conflict"])
            self.assertEqual(execute(req), {**second, "sections": [row]})
        self.assertEqual((root / "project.json").read_bytes(), manifest)
        self.assertEqual(projects.open_project(root)["revision"], 1)
        copied = self.root / "Copy.baktune"
        shutil.copytree(root, copied)
        self.assertEqual(execute({**req, "project": str(copied)}), execute(req))
        with (
            patch.object(projects, "_write", side_effect=OSError("full")),
            self.assertRaises(OSError),
        ):
            execute({**edit, **second})
        self.assertEqual(execute(req), {**second, "sections": [row]})
        execute({**edit, **second, "sections": []})
        self.assertFalse((root / "draft.json").exists())

    def test_draft_rejects_untrusted_files_and_non_numeric_content(self):
        song = projects.dispatch(self.request("guitar"))
        root = Path(song["project"])
        req = {
            "action": "comparison_draft",
            "project": str(root),
            "id": song["id"],
            "revision": 1,
            "draftToken": None,
        }
        row = {"first": 1, "last": 2, "bar": 1, "beat": 1, "ms": -10}
        for change in (
            {"ms": True},
            {"sample": -1},
            {"bar": 2**53},
            {"beat": float("inf")},
            {"ms": float("nan")},
            {"approved": "A"},
            {"view": "<html>"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                execute({**req, "sections": [{**row, **change}]})
        for change in (
            {"sections": [row] * 101},
            {"id": "other"},
            {"sections": [None]},
        ):
            with self.assertRaises(ValueError):
                execute({**req, **change})
        file = root / "draft.json"
        self.assertFalse(file.exists())
        execute({**req, "sections": [row]})
        file.write_bytes(file.read_bytes().replace(b"-10", b"-51"))
        with self.assertRaises(ValueError):
            execute(req)
        self.assertTrue(projects.open_project(root)["ready"])
        file.unlink()
        outside = self.root / "outside"
        file.symlink_to(outside)
        with self.assertRaises(ValueError):
            execute({**req, "sections": [row]})
        self.assertFalse(outside.exists())
        self.assertTrue(file.is_symlink())

    def test_targets_must_be_explicit_and_compatible(self):
        for inst in ("drums", "guitar", "bass"):
            request = self.request(inst)
            for wrong in [
                {"confirmed": False},
                {"confirmed": 1},
                {"reference": self.ids[0]},
                {"microphones": []},
                {"microphones": self.ids[:1] * 2},
                {"microphones": self.ids[3:], "reference": None},
                {"instrument": "../Bass"},
                {"instrument": "strings"},
            ]:
                with (
                    self.subTest(inst=inst, wrong=wrong),
                    self.assertRaises(ValueError) as thrown,
                ):
                    projects.dispatch({**request, **wrong})
                self.assertTrue(message(thrown.exception, "en").isascii())
                self.assertFalse(Path(request["project"]).exists())

    def test_targets_are_ordered_and_never_inferred(self):
        for inst in ("drums", "guitar", "bass"):
            state = projects.dispatch(self.request(inst))
            reopened = projects.open_project(state["project"])
            self.assertEqual(reopened["instrument"], inst)
            groups, revisions = projects._analysis_tracks(reopened)
            tracks = reopened["tracks"]
            files = {p for g in groups.values() for p in g}
            self.assertEqual(len(files), 3)
            self.assertEqual(set(groups), set(revisions))
            self.assertNotIn(tracks[2]["path"], files)
            if inst != "drums":
                self.assertEqual(state["style"], STYLES[inst][0])
                self.assertEqual(groups[inst], [t["path"] for t in tracks[:2]])
                self.assertEqual(groups["reference"], [tracks[3]["path"]])
                self.assertEqual(channel_groups(tracks[:2], inst), {inst: [0, 1, 2]})

    def test_independent_double_can_be_the_reference(self):
        for inst in ("guitar", "bass"):
            with self.assertRaises(ValueError):
                projects.dispatch(self.request(inst, style="hi-hat"))
            state = projects.dispatch(
                self.request(inst, reference=self.ids[2], embed=True)
            )
            groups, _ = projects._analysis_tracks(state)
            self.assertEqual(groups["reference"], [state["tracks"][2]["path"]])
            self.assertFalse(set(groups[inst]) & set(groups["reference"]))

    def test_sharing_matches_the_selected_song_and_order(self):
        home = self.root / "app"
        home.mkdir(exist_ok=True)
        folder = home / "folder.txt"
        copy = self.root / "copy"
        shutil.copytree(self.folder, copy)
        for inst in ("drums", "guitar", "bass"):
            state = projects.dispatch(self.request(inst, embed=inst == "bass"))
            folder.write_text(str(self.folder))
            targets = [t["name"] for t in state["tracks"][:2]]
            summary = {
                "token": "revision-one",
                "instrument": inst,
                "id": state["id"],
                "revision": 1,
                "targets": targets,
                "bpm": 120,
            }
            request = {
                "action": "share",
                "project": state["project"],
                "summary": summary,
            }
            exchange(request, home)
            snapshot = home / "DesktopLink/shared.json"
            saved = snapshot.read_bytes()
            payload = json.loads(saved)["data"]
            self.assertEqual(payload["targets"], targets)
            self.assertNotIn(str(self.root), json.dumps(payload))
            self.assertNotIn("folderKey", payload)
            execute(
                {
                    "action": "comparison_draft",
                    "project": state["project"],
                    "id": state["id"],
                    "revision": 1,
                    "draftToken": None,
                    "sections": [
                        {"first": 1, "last": 1, "bar": 1, "beat": 2, "ms": -9}
                    ],
                }
            )
            self.assertTrue(current_share(home))
            self.assertEqual(snapshot.read_bytes(), saved)
            for mismatch in (
                {"id": "another-project"},
                {"revision": 2},
                {"instrument": "bass" if inst != "bass" else "guitar"},
                {"targets": targets[::-1]},
                {"tracks": []},
                {"reference": "other.wav"},
                {"bpm": 121},
            ):
                with (
                    self.subTest(inst=inst, mismatch=mismatch),
                    self.assertRaises(ValueError),
                ):
                    exchange({**request, "summary": {**summary, **mismatch}}, home)
            folder.write_text(str(copy))
            with self.assertRaises(ValueError):
                exchange(request, home)
            self.assertEqual(snapshot.read_bytes(), saved)
        folder.write_text(str(self.folder))
        (self.folder / "a.WAV").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            exchange(request, home)

    def test_replacement_after_source_check_cannot_inherit_a_share(self):
        home = projects.APP
        home.mkdir(exist_ok=True)
        (home / "folder.txt").write_text(str(self.folder))
        state = projects.dispatch(self.request("bass", embed=True))
        original = projects._matches
        source = self.folder / "a.WAV"

        def replace_checked(path, *args):
            valid = original(path, *args)
            if path == source:
                path.write_bytes(b"different recording")
            return valid

        request = {
            "action": "share",
            "project": state["project"],
            "summary": {
                "token": "new",
                "id": state["id"],
                "revision": state["revision"],
            },
        }
        with (
            patch.object(projects, "_matches", replace_checked),
            self.assertRaises(ValueError),
        ):
            exchange(request, home)
        self.assertFalse(current_share(home))

    def test_scope_is_fresh_across_reopen_and_cannot_stop_a_newer_share(self):
        home = projects.APP
        home.mkdir(exist_ok=True)
        marker = home / "folder.txt"
        marker.write_text(str(self.folder))
        p, other = (
            projects.dispatch(self.request(name)) for name in ("bass", "guitar")
        )

        def share(token):
            return exchange(
                {
                    "action": "share",
                    "project": p["project"],
                    "summary": {
                        "id": p["id"],
                        "revision": p["revision"],
                        "token": token,
                    },
                },
                home,
            )

        share("one")
        select_project(projects.open_project(p["project"]), "one", home)
        self.assertEqual(current_share(home)["data"]["token"], "one")
        self.assertFalse(
            exchange({"action": "inbox", "project": other["project"]}, home)
        )
        share("two")
        select_project(other, "one", home)
        with self.assertRaises(ValueError):
            exchange({"action": "unshare", "token": "one"}, home)
        self.assertEqual(current_share(home)["data"]["token"], "two")
        select_project(other, "two", home)
        self.assertFalse(current_share(home))
        share("three")
        marker.write_text(str(self.root))
        self.assertFalse(current_share(home))
        marker.write_text(str(self.folder))
        self.assertFalse(current_share(home))
        share("four")
        (self.folder / "a.WAV").write_bytes(b"changed")
        self.assertFalse(current_share(home))
        self.assertFalse(exchange({"action": "share_status"}, home))

    def test_unbound_snapshot_is_not_a_recording_connection(self):
        home = projects.APP
        link = home / "DesktopLink"
        link.mkdir(parents=True, exist_ok=True)
        (link / "shared.json").write_text('{"scope":null,"data":{"token":"expired"}}')
        self.assertFalse(current_share(home))
        self.assertFalse(exchange({"action": "share_status"}, home))

    def test_role_neutral_filename_and_one_track_need_no_link_confirmation(self):
        for inst in ("drums", "guitar", "bass"):
            state = projects.dispatch(
                self.request(inst, microphones=[self.ids[1]], confirmed=False)
            )
            self.assertEqual(state["microphones"], [self.ids[1]])

    def test_cached_full_song(self):
        for inst in ("drums", "guitar", "bass"):
            state = projects.dispatch(
                self.request(
                    inst, tempoChanges=["1:120:4/4", "2:90:7/8"], downbeatFrame=240
                )
            )
            result = projects.cached_analysis(state["project"])
            self.assertFalse(result["cached"])
            self.assertGreater(result["count"], 0)
            for row in result["candidates"]:
                self.assertIn(row["source"], result["sources"])
                self.assertIsInstance(row["sample"], int)
                if inst != "drums":
                    self.assertIn("reference_ms", row)
                    self.assertIn("hold_ms", row)
            self.assertEqual(
                projects.cached_analysis(state["project"]), {**result, "cached": True}
            )
        changed = projects.dispatch(
            self.request(
                "bass",
                style="picked",
                project=str(self.root / "another.baktune"),
                tempoChanges=["1:120:4/4", "2:90:7/8"],
                downbeatFrame=240,
            )
        )
        self.assertFalse(projects.cached_analysis(changed["project"])["cached"])
