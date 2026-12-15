"""Synthetic PCM boundaries and publication interleavings."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from check_group import check
from delivery import build, inspect, publish_directory, sha
from demo import make_demo
from test_audio_compat import write_wav
from test_delivery import decisions, save


class GroupChecks(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.group = self.root / "group.json"
        self.spec: dict = {
            "start": 2,
            "frames": 8,
            "rate": 48000,
            "pairs": [["a.wav", "x.wav"], ["b.wav", "y.wav"]],
            "edits": [],
        }

    def write(self, width=3, source=None, output=None):
        save(self.group, self.spec)
        for src, dst in self.spec["pairs"]:
            for name, samples in [(src, source or [0] * 12), (dst, output or [0] * 8)]:
                data = b"".join(
                    v.to_bytes(width, "little", signed=True) for v in samples
                )
                write_wav(self.root / name, 48000, data, width=width)

    def test_partial_slices_preserve_both_rails(self):
        for width in (2, 3):
            unit = 1 << (width * 8 - 1)
            x = [-unit, unit - 1] * 4
            self.write(width, [0, 0, *x, 0], x)
            self.assertTrue(check(self.group)["map_match"])

    def test_fade_tolerance_does_not_hide_clipping(self):
        self.spec["edits"] = [[1, 1, 3, "power"], [5, 0, 3]]
        self.write(2, [-23171] * 12, [-23171] * 2 + [-32768] + [-23171] * 5)
        with self.assertRaisesRegex(ValueError, "overload"):
            check(self.group)

    def test_open_delay_on_silence(self):
        self.spec["edits"] = [[1, 1, 3]]
        self.write()
        with self.assertRaisesRegex(ValueError, "zero delay"):
            check(self.group)

    def test_duplicate_and_cross_role_hardlinks(self):
        self.spec["start"] = 0
        for original, alias in [("a", "b"), ("x", "y"), ("x", "b")]:
            with self.subTest(alias=alias, original=original):
                self.write(source=[0] * 8)
                path = self.root / f"{alias}.wav"
                path.unlink()
                path.hardlink_to(self.root / f"{original}.wav")
                with self.assertRaisesRegex(ValueError, "Duplicate"):
                    check(self.group)
                path.unlink()


class Publication(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "demo"
        self.config = make_demo(self.root)
        decisions(self.root)
        self.target = self.root / "out"

    def build(self):
        build(self.root / "plan.json", self.root / "snapshot.json", self.target)

    def test_extra_source_frame_even_with_updated_hash(self):
        row = self.config["sources"][-1]
        path = self.root / row["file"]
        write_wav(path, 48000, bytes(3 * (384000 + 1)))
        row["sha256"] = sha(path)
        save(self.root / "plan.json", self.config)
        with self.assertRaisesRegex(ValueError, "Source format"):
            self.build()
        self.assertFalse(self.target.exists())

    def test_review_changed_after_verification(self):
        def change(*args):
            result = inspect(*args)
            (self.root / "studio/01/data.js").write_text("changed")
            return result

        with (
            patch("delivery.inspect", side_effect=change),
            self.assertRaisesRegex(ValueError, "review changed"),
        ):
            self.build()
        self.assertFalse(self.target.exists())

    def test_staged_archive_changed_after_verification(self):
        def change(group, archive):
            result = inspect(group, archive)
            archive.write_bytes(b"changed")
            return result

        with (
            patch("delivery.inspect", side_effect=change),
            self.assertRaisesRegex(ValueError, "verified files changed"),
        ):
            self.build()
        self.assertFalse(self.target.exists())

    def test_competing_empty_directory_survives(self):
        def race(staged, dest):
            dest.mkdir()
            publish_directory(staged, dest)

        with (
            patch("delivery.publish_directory", side_effect=race),
            self.assertRaises(FileExistsError),
        ):
            self.build()
        self.assertEqual(list(self.target.iterdir()), [])
        self.assertFalse(list(self.root.glob(".dry-*")))

    def test_publication_failure_leaves_no_destination(self):
        with (
            patch("delivery.publish_directory", side_effect=OSError("disk full")),
            self.assertRaisesRegex(OSError, "disk full"),
        ):
            self.build()
        self.assertFalse(self.target.exists())
        self.assertFalse(list(self.root.glob(".dry-*")))
