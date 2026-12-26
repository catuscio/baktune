"""Use temporary generated audio for import, ownership and approval checks."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from core.audio import render
from delivery import codes, dry_hash
from legacy_import import study
from projects import dispatch
from studio import audio_io


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.raw = self.root / "raw"
        self.raw.mkdir()
        self.group = self.root / "group.json"
        self.dest = self.root / "Copy.baktune"
        self.spec: dict = {
            "start": 500,
            "frames": 180000,
            "rate": 24000,
            "pairs": [["/missing/01 Z.wav", "one.wav"], ["moving/A.wav", "two.wav"]],
            "edits": [
                [48000, 1800, 480],
                [50000, 0, 360, "half"],
                [55000, -400, 240],
                [57000, 0, 240],
                [110000, 150, 240],
                [120000, 0, 240],
            ],
            "approved": "B",
        }
        self.changes = ["1:120:4/4"]
        self.write()
        self.x = np.random.default_rng(20).uniform(-0.2, 0.2, (192000, 2))
        self.x = codes(self.x).astype(float) * 2**-23
        edits = [e if len(e) == 4 else [*e, "linear_sum"] for e in self.spec["edits"]]
        self.y = render(self.x[500:180500], edits)
        for i, (name, out) in enumerate([("Z.wav", "one.wav"), ("A.wav", "two.wav")]):
            audio_io.write(self.raw / name, self.x[:, i], 24000, subtype="PCM_24")
            audio_io.write(
                self.root / out, codes(self.y)[:, i] << 8, 24000, subtype="PCM_24"
            )
        (self.raw / "Unrelated.wav").write_bytes(b"unrelated")

    def write(self):
        self.group.write_text(json.dumps(self.spec))

    def migrate(self):
        return study(self.group, self.raw, self.changes, dest=self.dest)

    def test_desktop_checks_archive_before_import(self):
        from desktop_worker import execute

        args = {
            "group": str(self.group),
            "folder": str(self.raw),
            "changes": self.changes,
            "seconds": 0,
            "locale": "en",
        }
        report = execute({**args, "action": "archive_inspect"})
        self.assertFalse(self.dest.exists())
        request = {
            **args,
            "action": "archive_create",
            "fingerprint": report["fingerprint"],
            "destination": str(self.dest),
        }
        with self.assertRaises(ValueError):
            execute({**request, "changes": ["1:121:4/4"]})
        self.assertFalse(self.dest.exists())
        estimate = {"estimated": True, "id": "proposal", "bpm": 120}
        with (
            patch("session_setup.matching_hint", side_effect=[estimate, None]),
            self.assertRaisesRegex(ValueError, "추정 템포"),
        ):
            execute({**request, "estimateId": "proposal"})
        self.assertFalse(self.dest.exists())
        self.assertEqual(execute(request)["approvals"], 0)

    def test_verified_order_maps_and_fresh_decisions(self):
        report = study(self.group, self.raw, self.changes)
        self.assertNotIn("project", report)
        self.assertFalse(self.dest.exists())
        self.assertEqual(report["order"], ["Z.wav", "A.wav"])
        self.assertEqual(report["ranges"], [[1, 2], [3, 3]])
        self.assertEqual(report["delays_over_50ms"], 1)
        self.migrate()

        def request(action, **kwargs):
            return dispatch({"action": action, "project": str(self.dest), **kwargs})

        view = request("song_open")
        self.assertFalse(view["complete"])
        self.assertEqual(view["saved"], {"1": None, "2": None})
        for i, (start, end) in enumerate(((0, 96000), (96000, 144000)), 1):
            data = request("song_data", review=view["review"], section=i)
            expected = self.x.copy()
            expected[500:180500] = self.y
            self.assertEqual(
                data["info"]["dryHashes"],
                {"A": dry_hash(self.x[start:end]), "B": dry_hash(expected[start:end])},
            )
        with self.assertRaises(ValueError):
            self.migrate()

    def test_meter_and_pickup(self):
        report = study(
            self.group, self.raw, ["1:120:4/4", "2:120:3/4"], offset=80, dest=self.dest
        )
        self.assertEqual(report["ranges"], [[1, 2], [3, 4]])

    def test_fail_closed(self):
        old = self.spec
        for update in [
            {"edits": old["edits"][:-1]},
            {"edits": [[0, 800, 240], [6000, 0, 240]]},
            {"pairs": [["A.wav", "one.wav"], ["Z.wav", "two.wav"]]},
            {"pairs": [["Z.wav", "one.wav"], ["Z.wav", "two.wav"]]},
            {"pairs": [["Z.wav", "../one.wav"], ["A.wav", "two.wav"]]},
        ]:
            self.spec = old | update
            self.write()
            with self.subTest(update=update), self.assertRaises(ValueError):
                self.migrate()
            self.assertFalse(self.dest.exists())

    def test_reject_ambiguous_source_and_changed_archive(self):
        duplicate = self.raw / "01 Z.wav"
        duplicate.write_bytes((self.raw / "Z.wav").read_bytes())
        with self.assertRaisesRegex(ValueError, "exactly one"):
            self.migrate()
        duplicate.unlink()

        def changing(req):
            result = dispatch(req)
            if req["action"] == "song_prepare":
                self.group.write_text(json.dumps(self.spec, indent=2))
            return result

        with (
            patch("projects.dispatch", side_effect=changing),
            self.assertRaisesRegex(ValueError, "changed"),
        ):
            self.migrate()
        self.assertFalse(self.dest.exists())
