"""Exercise an end-to-end synthetic review without shipping fixture recordings."""

import contextlib
import hashlib
import io
import json
import os
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import numpy as np

import delivery
from analyze import analyze
from delivery import build, inspect, safe_names, selection, sha, verify_media
from demo import make_demo
from final_player import final_player
from maintenance import drift, retention
from prepare import prepare
from review_plan import decode
from studio import audio_io


def save(path, obj):
    path.write_text(json.dumps(obj))


def decisions(folder, versions=("C", "B")):
    plan = json.loads((folder / "plan.json").read_text())
    state = {"project": plan["project"], "schema": 2, "saved": {}, "mode": "review"}
    for i, v in enumerate(versions, 1):
        m, _, h = decode(folder / f"studio/{i:02}/data.js", v)
        state["saved"][str(i)] = {
            "approved": v,
            "sha256": h,
            "drySha256": m["dryHashes"][v],
        }
    save(folder / "snapshot.json", state)
    return state


class Fingerprints(unittest.TestCase):
    def test_block_hashes_match_frame_major_bytes_and_check_the_last_block(self):
        rng = np.random.default_rng(1773)
        samples = rng.uniform(-0.9, 0.9, size=(131075, 6))[::-1, ::2]
        original = samples.copy()
        expected = hashlib.sha256(delivery.codes(samples).tobytes()).hexdigest()
        self.assertEqual(delivery.dry_hash(samples), expected)
        pcm, floating = io.BytesIO(), io.BytesIO()
        audio_io.write(pcm, samples[:, :2], 48000, subtype="PCM_24")
        audio_io.write(floating, samples[:, 2:], 48000, subtype="FLOAT")
        mixed = delivery.performance_hash([pcm, floating])
        expected = hashlib.sha256(b"BakTune performance v1PCM_24/2/")
        expected.update(delivery.codes(samples[:, :2]).tobytes())
        expected.update(b"FLOAT/1/")
        expected.update(samples[:, 2:].astype("<f4").tobytes())
        self.assertEqual(mixed(samples), expected.hexdigest())
        self.assertEqual(samples.tobytes(), original.tobytes())
        for channel, value in [(0, 1.0), (1, 1 - 2**-26), (2, np.inf), (2, 1e90)]:
            invalid = samples.copy()
            invalid[-1, channel] = value
            with (
                self.subTest(channel=channel, value=value),
                self.assertRaises(ValueError),
            ):
                mixed(invalid)


class Archive(unittest.TestCase):
    def test_deflate_blocks_roundtrip_and_fallback(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        rng = np.random.default_rng(272)
        block = 32768
        files = {
            "02 킥.wav": rng.bytes(block * 5) + bytes(block * 2) + b"end",
            "01 OH.wav": bytes(block * 4) + rng.bytes(block * 2),
            "small.wav": b"abc",
        }
        for name, data in files.items():
            (root / name).write_bytes(data)
        for cpus, fallback in [(4, False), (4, True), (1, False), (None, False)]:
            archive = root / f"{cpus}-{fallback}.zip"
            with (
                self.subTest(cpus=cpus, fallback=fallback),
                patch("delivery.os.cpu_count", return_value=cpus),
                patch("delivery._BLOCK", block),
                patch(
                    "delivery._deflate_block", wraps=delivery._deflate_block
                ) as compress,
                patch.object(delivery._ParallelDeflate, "attach", return_value=None)
                if fallback
                else contextlib.nullcontext(),
                patch("zipfile.ZIP64_LIMIT", block * 3),
            ):
                delivery._archive(root, list(files), archive)
                if fallback or cpus != 4:
                    compress.assert_not_called()
                else:
                    self.assertEqual(compress.call_count, 14)
                with zipfile.ZipFile(archive) as reader:
                    self.assertEqual(reader.namelist(), list(files))
                    self.assertIsNone(reader.testzip())
                    for info in reader.infolist():
                        self.assertEqual(info.compress_type, zipfile.ZIP_DEFLATED)
                        self.assertEqual(reader.read(info), files[info.filename])


class Delivery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "example"
        self.plan = make_demo(self.root)
        self.state = decisions(self.root)
        self.plan_path = self.root / "plan.json"
        self.snapshot = self.root / "snapshot.json"
        self.target = self.root / "out"

    def build(self):
        return build(self.plan_path, self.snapshot, self.target)

    def test_export_audit_rehashes_zip_and_wavs_without_inflating_twice(self):
        result = self.build()
        audit = delivery.ArchiveAudit(result["zip_sha256"], result["files"])
        group = self.target / "Drums/group.json"
        archive = self.target / "Drums.zip"
        with (
            patch.object(
                zipfile.ZipFile, "open", side_effect=AssertionError("inflated twice")
            ),
            patch("delivery.sha", wraps=sha) as hashed,
        ):
            report = inspect(group, archive, audit)
        self.assertEqual(report["files"], result["files"])
        paths = {call.args[0] for call in hashed.call_args_list}
        self.assertIn(archive, paths)
        for name in result["files"]:
            self.assertIn(group.parent / name, paths)
        # An independent verification has no access to the prior export.
        with (
            patch.object(zipfile.ZipFile, "open", side_effect=OSError("fresh read")),
            self.assertRaisesRegex(OSError, "fresh read"),
        ):
            inspect(group, archive)
        # Even a valid ZIP with unchanged checksums for every member must
        # be rejected if the container changed between the two passes.
        with zipfile.ZipFile(archive, "a") as zipped:
            zipped.comment = b"changed"
        with self.assertRaisesRegex(ValueError, "Archive changed"):
            inspect(group, archive, audit)

    def test_no_audit_result_if_zip_changes_during_verification(self):
        self.build()
        group = self.target / "Drums/group.json"
        archive = self.target / "Drums.zip"

        def changed(path):
            value = sha(path)
            if path == archive:
                with zipfile.ZipFile(archive, "a") as zipped:
                    zipped.comment = b"changed"
            return value

        with (
            patch("delivery.sha", changed),
            self.assertRaisesRegex(ValueError, "Archive changed"),
        ):
            inspect(group, archive)

    def test_roundtrip(self):
        result = self.build()
        self.assertEqual(result["channels"], 4)
        self.assertEqual(result["choices"]["1"]["version"], "C")
        self.assertEqual(result["choices"]["2"]["version"], "B")
        group = self.target / "Drums/group.json"
        archive = self.target / "Drums.zip"
        self.assertEqual(inspect(group, archive)["files"], result["files"])
        with self.assertRaises(FileExistsError):
            self.build()
        with zipfile.ZipFile(archive, "a") as z:
            z.writestr("unrelated.txt", "wrong")
        with self.assertRaisesRegex(ValueError, "ZIP"):
            inspect(group, archive)

    def test_daw_media_compares_samples_not_metadata(self):
        self.build()
        group = self.target / "Drums/group.json"
        report = inspect(group, self.target / "Drums.zip")
        media = self.target / "Media"
        shutil.copytree(group.parent, media)
        wav = media / next(iter(report["files"]))
        data = bytearray(wav.read_bytes())
        data.extend(b"JUNK" + bytes(4))
        data[4:8] = (len(data) - 8).to_bytes(4, "little")
        wav.write_bytes(data)
        self.assertEqual(verify_media(group, media, report), 4)
        data[-10] ^= 1
        wav.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "samples differ"):
            verify_media(group, media, report)

    def test_final_is_derived_from_delivery(self):
        self.build()
        output = self.root / "listen"
        final_player(self.plan_path, self.target, output)
        for i in [1, 2]:
            meta, _, _ = decode(output / f"{i:02}/data.js", "B")
            self.assertEqual([t["key"] for t in meta["tracks"] if t["version"]], ["B"])
            self.assertNotIn("alternatives", meta)
            self.assertNotIn("dryHashes", meta)
        self.assertIn('"mode":"final"', (output / "index.html").read_text())
        self.assertNotIn(
            "history", (output / "01/data.js").read_text().split(",audio=")[0]
        )

    def test_preexisting_negative_rail_is_preserved(self):
        from audition import render

        x = np.zeros((200, 2))
        x[20, 0] = -1
        z = render(x, [[50, 1, 20, "half"], [100, 0, 20, "half"]])
        self.assertEqual(z[20, 0], -1)
        with self.assertRaisesRegex(ValueError, "overload"):
            render(
                np.full((200, 2), 0.95), [[50, 1, 20, "power"], [100, 0, 20, "half"]]
            )

    def test_original_is_exact(self):
        decisions(self.root, ("A", "A"))
        self.build()
        for src in self.plan["sources"]:
            x = audio_io.read(self.root / src["file"], dtype="int32")[0]
            y = audio_io.read(self.target / "Drums" / src["name"], dtype="int32")[0]
            np.testing.assert_array_equal(x, y)

    def test_nonzero_start_and_partial_ownership(self):
        self.plan["sections"]["2"]["take"] = [210000, 360000]
        save(self.plan_path, self.plan)
        self.build()
        group = self.target / "Drums/group.json"
        self.assertTrue(inspect(group, self.target / "Drums.zip")["map_verified"])

    def test_reject_cut_inside_edit(self):
        for start in (67000, 70000):
            self.plan["sections"]["1"]["take"] = [start, 180000]
            save(self.plan_path, self.plan)
            with self.assertRaisesRegex(ValueError, "cuts through"):
                self.build()
            self.assertFalse(self.target.exists())

    def test_reject_changed_decisions(self):
        for case in [
            {"approved": None},
            {"approved": "A"},
            {"flag": True},
            {"unknown": True},
            {"sha256": "changed"},
            {"drySha256": None},
            {"approved": "M"},
        ]:
            state = json.loads(json.dumps(self.state))
            state["saved"]["1"].update(case)
            save(self.snapshot, state)
            with self.assertRaises(ValueError):
                self.build()
        for case in [{"project": "other"}, {"mode": "final"}, {"saved": {}}]:
            save(self.snapshot, dict(self.state, **case))
            with self.assertRaises(ValueError):
                self.build()
        self.assertFalse(self.target.exists())

    def test_failed_compression_never_publishes(self):
        with (
            patch("delivery._BLOCK", 32768),
            patch("delivery.os.cpu_count", return_value=2),
            patch("delivery._deflate_block", side_effect=OSError("failed to compress")),
            self.assertRaisesRegex(OSError, "failed to compress"),
        ):
            self.build()
        self.assertFalse(self.target.exists())

    def test_revisit_during_last_source_check(self):
        # Force the interleaving found with GuardPublish disabled.
        last = (self.root / self.plan["sources"][-1]["file"]).resolve()
        old_hash = sha(self.snapshot)
        armed = False

        def hook(path):
            nonlocal armed
            digest = sha(path)
            if armed and Path(path).resolve() == last:
                self.state["saved"]["1"]["flag"] = True
                save(self.snapshot, self.state)
            return digest

        def after_inspect(*args):
            nonlocal armed
            result = inspect(*args)
            armed = True
            return result

        with (
            patch("delivery.inspect", side_effect=after_inspect),
            patch("delivery.sha", side_effect=hook),
            self.assertRaisesRegex(ValueError, "snapshot changed"),
        ):
            self.build()
        self.assertNotEqual(old_hash, sha(self.snapshot))
        self.assertFalse(self.target.exists())

    @unittest.skipUnless(os.name == "posix", "Desktop lock requires flock")
    def test_desktop_holds_writer_lock_through_publication(self):
        import fcntl

        from delivery import publish_directory

        folder = self.root / "Song.baktune" / "decisions"
        folder.mkdir(parents=True)
        self.snapshot = folder / "snapshot.json"
        save(self.snapshot, self.state)
        lock = folder / "write.lock"
        lock.touch()

        def check_move(*args):
            with lock.open("rb") as other, self.assertRaises(BlockingIOError):
                fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return publish_directory(*args)

        with patch("delivery.publish_directory", side_effect=check_move) as intercepted:
            self.build()
        intercepted.assert_called_once()
        with lock.open("rb") as other:
            fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_reject_modified_map_and_mix(self):
        row = self.plan["sections"]["1"]["versions"]["C"][0]
        row[1] += 1
        save(self.plan_path, self.plan)
        with self.assertRaisesRegex(ValueError, "Dry microphone"):
            self.build()
        row[1] -= 1
        self.plan["matrix"][0][0] /= 2
        save(self.plan_path, self.plan)
        with self.assertRaisesRegex(ValueError, "Preview"):
            self.build()

    def test_source_changed(self):
        src = self.root / self.plan["sources"][0]["file"]
        with src.open("ab") as f:
            f.write(b"modified")
        with self.assertRaisesRegex(ValueError, "hash"):
            self.build()

    def test_names(self):
        for name in (
            "../other.wav",
            "a/b.wav",
            "a\\b.wav",
            "x.wav:ads",
            "x.zip",
            ".hidden.wav",
            "KICK.wav",
        ):
            with self.assertRaises(ValueError):
                safe_names(["Kick.wav", name])

    def test_prepare_and_analyze(self):
        self.plan.update(song="New song", bpm=120, aligned=True)
        save(self.plan_path, self.plan)
        dest = self.root / "reviews"
        prepare(self.plan_path, dest)
        decisions(dest)
        spec, *_ = selection(dest / "plan.json", dest / "snapshot.json")
        self.assertEqual(len(spec["edits"]), 4)
        analysis = self.root / "song.json"
        save(
            analysis,
            {
                "bpm": 120,
                "beats": 4,
                "downbeat_sec": 0,
                "tracks": {
                    "kick": [self.plan["sources"][0]["file"]],
                    "snare": [self.plan["sources"][1]["file"]],
                },
            },
        )
        with contextlib.redirect_stdout(io.StringIO()):
            analyze(analysis, self.root / "analysis")
        summary = json.loads((self.root / "analysis/summary.json").read_text())
        self.assertGreater(summary["candidates"], 0)

    def test_prepare_rejects_unaligned(self):
        self.plan.update(song="Test", bpm=120, aligned=True)
        self.plan["sections"]["1"]["start"] = 123
        save(self.plan_path, self.plan)
        dest = self.root / "target"
        with self.assertRaisesRegex(ValueError, "bar"):
            prepare(self.plan_path, dest)
        self.assertFalse(dest.exists())


class Maintenance(unittest.TestCase):
    def test_protection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "x.logicx").mkdir()
            names = [
                "master.wav",
                "raw.wav",
                "old.wav",
                "x.logicx/test.wav",
                "wrong.wav",
                "mystery.wav",
            ]
            for n in names:
                (root / n).write_bytes(b"same")
            save(root / "group.json", {"pairs": [["raw.wav", "master.wav"]]})
            policy = {
                "keep": ["master.wav"],
                "retired": {n: sha(root / n) for n in names[:-1]},
            }
            policy["retired"]["wrong.wav"] = "invalid"
            result = retention(root, policy)
            self.assertEqual(
                [r["path"] for r in result if r["action"] == "review"], ["old.wav"]
            )
            self.assertTrue((root / "old.wav").exists())
            self.assertEqual(
                drift(root, root), {"missing": [], "changed": [], "extra": []}
            )
            with self.assertRaises(ValueError):
                retention(root, {"keep": ["../outside"]})
