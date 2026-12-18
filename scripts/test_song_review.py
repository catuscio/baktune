"""Desktop drum review integration tests with four synthetic microphones."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import delivery
from demo import make_demo
from projects import comparison_draft, dispatch


class SongOperations:
    project: str

    def call(self, action, **kwargs):
        return dispatch({"action": action, "project": self.project, **kwargs})

    def save(self, view, section, code, flag=False, corrupt=False):
        key = str(section)
        data = self.call("song_data", review=view["review"], section=section)
        old = view["saved"][key] or {}
        pick = {
            "approved": code,
            "sha256": view["player"]["hashes"][key][code] if code else None,
            "drySha256": data["info"]["dryHashes"][code] if code else None,
            "flag": flag,
        }
        if corrupt:
            pick["drySha256"] = "0" * 64
        event = {
            **pick,
            "before": old.get("approved"),
            "beforeSha256": old.get("sha256"),
            "at": "2026-01-01T00:00:00Z",
        }
        row = {**pick, "unknown": False, "history": [*old.get("history", []), event]}
        return self.call(
            "song_save",
            review=view["review"],
            revision=view["revision"],
            section=section,
            row=row,
        )

    def export(self, view, **args):
        return self.call(
            "song_export", review=view["review"], revision=view["revision"], **args
        )


class SongReview(SongOperations, unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        make_demo(self.home / "seed")
        folder = str(self.home / "seed/raw")
        self.project = str(self.home / "Song.baktune")
        self.tracks = dispatch({"action": "scan", "folder": folder})["tracks"]
        self.state = self.call(
            "create",
            folder=folder,
            bpm=120,
            microphones=[t["id"] for t in self.tracks],
            roles={
                t["id"]: role
                for t, role in zip(
                    self.tracks, ["kick", "snare", "oh", "oh"], strict=True
                )
            },
        )
        self.sections: list[dict] = [
            {"first": 1, "last": 2, "bar": 1, "beat": 4, "ms": -26},
            {"first": 3, "last": 4, "bar": 3, "beat": 3, "ms": 19},
        ]

    def prepare(self):
        return self.call(
            "song_prepare", revision=self.state["revision"], sections=self.sections
        )

    def test_listening_to_existing_audio_skips_rendering_dependencies(self):
        import subprocess
        import sys

        self.prepare()
        # Use a fresh interpreter. The fixture generator already loaded SciPy.
        subprocess.run(
            [
                sys.executable,
                "-EsB",
                "-c",
                """
import sys
from projects import dispatch
for action in ("song_open", "song_data"):
    result = dispatch({"action": action, "project": sys.argv[1], "section": 1})
    assert result["ready"]
assert result["audio"]
assert "scipy" not in sys.modules
""",
                self.project,
            ],
            cwd=Path(__file__).resolve().parent,
            check=True,
        )

    def test_only_successful_manual_preparation_consumes_its_exact_draft(self):
        req = {"project": self.project, "id": self.state["id"], "revision": 1}
        edit = {**req, "sections": self.sections, "draftToken": None}
        first = comparison_draft(edit)
        next_edit = comparison_draft({**edit, **first})
        with self.assertRaises(ValueError):
            self.call("song_prepare", revision=1, sections=[], **next_edit)
        self.assertEqual(comparison_draft(req)["sections"], self.sections)
        unrelated = self.prepare()
        self.assertNotIn("draftConsumed", unrelated)
        self.assertEqual(comparison_draft(req)["draftToken"], next_edit["draftToken"])
        view = self.save(unrelated, 1, "A")
        args = {"revision": unrelated["projectRevision"], "sections": self.sections}
        stale = self.call("song_prepare", **args, **first)
        self.assertFalse(stale["draftConsumed"])
        self.assertEqual(stale["saved"], view["saved"])
        with patch("projects.consume_draft", side_effect=OSError("read only")):
            retry = self.call("song_prepare", **args, **next_edit)
        self.assertFalse(retry["draftConsumed"])
        result = self.call("song_prepare", **args, **next_edit)
        self.assertTrue(result["draftConsumed"])
        self.assertEqual(result["saved"], view["saved"])
        self.assertFalse((Path(self.project) / "draft.json").exists())

    def test_preview_reuses_only_unchanged_sources(self):
        import prepare
        import projects

        with (
            patch.object(projects, "_sha", wraps=projects._sha) as hashes,
            patch.object(prepare, "sha", side_effect=AssertionError("redundant scan")),
        ):
            self.state["revision"] = self.prepare()["projectRevision"]
            self.sections[0]["ms"] = -21
            self.state["revision"] = self.prepare()["projectRevision"]
            hashes.assert_not_called()
        source = Path(self.tracks[0]["path"])
        with source.open("r+b") as f:
            f.seek(-2, 2)
            sample = f.read(1)[0]
            f.seek(-1, 1)
            f.write(bytes([sample ^ 1]))
        with self.assertRaises(ValueError):
            self.prepare()

    def test_export(self):
        view = self.prepare()
        self.assertEqual(self.call("song_open"), view)
        view = self.save(view, 1, "C")
        view = self.save(view, 2, "A")
        self.assertTrue(view["complete"])
        result = self.export(view, output=str(self.home))
        self.assertTrue(result["verified"])
        self.assertEqual(self.call("song_open")["delivery"], result)
        path = Path(result["export"])
        delivery.inspect(path / "Drums/group.json", path / "Drums.zip")
        data = self.call(
            "song_data", review=view["review"], release=result["release"], section=1
        )
        self.assertTrue(data["audio"])
        self.assertEqual(data["player"]["mode"], "final")
        with (path / "Drums.zip").open("ab") as stream:
            stream.write(b"changed")
        self.assertNotIn("delivery", self.call("song_open"))

    def test_revisit_undo_and_stale_write(self):
        initial = self.prepare()
        with self.assertRaises(ValueError):
            self.export(initial)
        with self.assertRaises(ValueError):
            self.save(initial, 1, "B", corrupt=True)
        view = self.save(initial, 1, "B")
        with self.assertRaises(ValueError):
            self.save(initial, 1, "A")
        view = self.save(view, 1, None)
        view = self.save(view, 2, "C", flag=True)
        self.assertEqual(view["pending"], [1, 2])
        view = self.save(view, 1, "A")
        with self.assertRaises(ValueError):
            self.export(view)
        view = self.save(view, 2, "C")
        self.assertEqual(view, self.call("song_open"))
        self.assertTrue(view["complete"])
        self.assertEqual(view["revision"], 5)
        self.assertEqual(view["last"], 2)

    def test_new_renderer_does_not_reuse_or_replace_approved_legacy_audio(self):
        # Recreate the earlier review identity with the same explicit request.
        self.sections[0]["sample"] = round(self.tracks[0]["rate"] * 1.5)
        with patch("song_review.ENGINE", "performance-2"):
            old = self.save(self.save(self.prepare(), 1, "B"), 2, "A")
        self.state = self.call("open")
        new = self.prepare()
        self.assertNotEqual(new["review"], old["review"])
        self.assertEqual(new["versions"], [old["review"], new["review"]])
        self.assertEqual(new["pending"], [1, 2])
        self.assertEqual(self.prepare()["review"], new["review"])
        reopened = self.call("song_open", review=old["review"])
        self.assertEqual(reopened["saved"], old["saved"])
        self.assertEqual(reopened["player"]["hashes"], old["player"]["hashes"])
        self.assertTrue(self.export(reopened)["verified"])
        self.assertEqual(
            self.call("song_open", review=new["review"])["pending"], [1, 2]
        )

    def test_version_history_and_first_beat(self):
        old = self.save(self.prepare(), 1, "A")
        self.assertEqual(self.prepare(), old)
        self.sections[1].update(at=0, variants=[{"ms": 15}, {"ms": -13}, {"ms": -9}])
        self.state = self.call("open")
        new = self.prepare()
        self.assertEqual(new["versions"], [old["review"], new["review"]])
        self.assertEqual(new["pending"], [1, 2])
        old_again = self.call("song_open", review=old["review"])
        self.assertEqual(old_again["saved"], old["saved"])
        view = self.save(new, 1, "B")
        view = self.save(view, 2, "D")
        self.assertTrue(self.export(view)["verified"])

    def test_relink(self):
        view = self.save(self.save(self.prepare(), 1, "C"), 2, "A")
        track = self.tracks[0]
        other = Path(track["path"]).rename(self.home / "elsewhere.wav")
        with self.assertRaises(ValueError):
            self.export(view)
        self.state = self.call(
            "relink", revision=view["projectRevision"], id=track["id"], path=str(other)
        )
        self.assertEqual(self.prepare()["review"], view["review"])
        self.assertTrue(self.export(view)["verified"])

    def test_inflight_revision_change(self):
        from unittest.mock import patch

        from final_player import final_player

        view = self.save(self.save(self.prepare(), 1, "C"), 2, "A")

        def revisit(*args):
            final_player(*args)
            self.save(view, 1, "C", flag=True)

        with (
            patch("final_player.final_player", side_effect=revisit),
            self.assertRaises(ValueError),
        ):
            self.export(view)
        self.assertFalse(list((Path(self.project) / "exports").iterdir()))

    def test_modified_data_plan_sources_and_history(self):
        view = self.save(self.save(self.prepare(), 1, "B"), 2, "A")
        root = Path(self.project)
        folder = root / "versions" / view["review"]
        snap = root / "decisions" / view["review"] / "snapshot.json"
        for path in (
            folder / "studio/02/data.js",
            folder / "plan.json",
            folder / "studio/index.html",
            Path(self.tracks[0]["path"]),
            snap,
        ):
            original = path.read_bytes()
            path.write_bytes(
                original + b"!"
                if path != snap
                else original.replace(b'"revision": 2', b'"revision": 1')
            )
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.export(view)
            path.write_bytes(original)
        self.assertFalse(list((root / "exports").iterdir()))

    def test_unclamped_moves_roundtrip(self):
        self.sections[0]["ms"] = -76.25
        self.sections[1].update(beat=1, ms=121)
        view = self.prepare()
        for i, ms in enumerate((-76.25, 121), 1):
            info = self.call("song_data", review=view["review"], section=i)["info"]
            self.assertAlmostEqual(info["localCuts"][0][2], ms, delta=0.03)
            view = self.save(view, i, "B")
        self.assertTrue((Path(self.export(view)["export"]) / "Drums.zip").is_file())

    def test_one_sample_does_not_require_half(self):
        self.sections[0]["ms"] = 1000 / self.tracks[0]["rate"]
        self.assertEqual(set(self.prepare()["player"]["hashes"]["1"]), {"A", "B"})

    def test_overlap_invalid_shifts(self):
        for args in (
            {"first": 2},
            {"ms": 0},
            {"ms": -5000},
            {"ms": 1e308},
            {"at": 8},
            {"variants": [{"ms": 10}] * 2},
            {
                "variants": [
                    {
                        "edits": [
                            [200, 51, 50, "linear_sum"],
                            [900, 10, 50, "linear_sum"],
                        ]
                    }
                ]
            },
        ):
            self.sections[1] = {"first": 3, "last": 4, "beat": 2, "ms": 8, **args}
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.prepare()
        self.assertFalse(self.call("open")["versions"])

    def test_cancel_after_render_preserves_previous_release(self):
        from unittest.mock import patch

        view = self.save(self.save(self.prepare(), 1, "A"), 2, "B")
        release = self.export(view)
        dest = Path(release["export"])
        previous = delivery.sha(dest / "Drums.zip")
        rendered = False
        build = delivery.build

        def render(*args):
            nonlocal rendered
            receipt = build(*args)
            rendered = True
            return receipt

        def cancel(_job):
            if rendered:
                raise InterruptedError

        with (
            patch("delivery.build", side_effect=render),
            patch("projects.cancel_point", side_effect=cancel),
            self.assertRaises(InterruptedError),
        ):
            self.export(view)
        self.assertTrue(rendered)
        self.assertEqual(list(dest.parent.iterdir()), [dest])
        self.assertEqual(delivery.sha(dest / "Drums.zip"), previous)

    def test_disk_full_before_save_and_publish(self):
        import errno

        view = self.save(self.save(self.prepare(), 1, "C"), 2, "A")
        original = self.export(view)
        dest = Path(original["export"])
        digest = delivery.sha(dest / "Drums.zip")
        error = OSError(errno.ENOSPC, "test disk full")
        with (
            patch("song_review.os.fsync", side_effect=error),
            self.assertRaises(OSError),
        ):
            self.save(view, 2, "B")

        rename = Path.rename

        def fail_publish(src, target):
            if src.name.startswith(".baktune-") and target.name.startswith("BakTune-"):
                raise error
            return rename(src, target)

        with patch.object(Path, "rename", fail_publish), self.assertRaises(OSError):
            self.export(view)
        self.assertEqual(list(dest.parent.iterdir()), [dest])
        self.assertEqual(delivery.sha(dest / "Drums.zip"), digest)
        reopened = self.call("song_open")
        self.assertEqual(reopened["saved"], view["saved"])
        self.assertEqual(reopened["delivery"]["release"], original["release"])
        self.assertTrue(self.export(view)["verified"])
