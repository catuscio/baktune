import unittest
from pathlib import Path
from unittest.mock import patch

import projects
import test_strings_export
from desktop_worker import execute


class Sessions(unittest.TestCase):
    def setUp(self):
        fixture = test_strings_export.IsolatedTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.root = fixture.manifest.parent
        self.enterContext(patch.object(projects, "APP", self.root))
        self.req: dict = {
            "target": fixture.targets[0],
            "linked": [fixture.targets[1]],
            "confirmed": True,
            "reference": fixture.targets[2],
            "bpm": 120,
            "first": 1,
            "last": 1,
            "instrument": "guitar",
        }

    def test_guitar_and_bass(self):
        for inst in ("guitar", "bass"):
            req = {**self.req, "instrument": inst}
            marker = execute({**req, "action": "take_analyze"})["notes"][0]
            self.assertIsNotNone(marker["delta"])
            view = execute(
                {
                    **req,
                    "action": "take_prepare",
                    "sections": [
                        {"first": 1, "last": 1, "sample": marker["sample"], "ms": -10},
                        {"first": 2, "last": 2, "ms": 12},
                    ],
                }
            )
            key = view["review"]

            def call(action, review=key, **kwargs):
                return execute({"action": "take_" + action, "review": review, **kwargs})

            export = {
                "confirmed": True,
                "output": str(self.root),
                "tracks": view["tracks"],
            }
            with self.assertRaises(ValueError):
                call("export", revision=0, **export)
            for i, code in enumerate(("B", "A"), 1):
                info = call("data", section=i)["info"]
                self.assertEqual(set(info["dryHashes"]), set("ABC"))
                t = next(t for t in info["tracks"] if t["key"] == code)
                pick = {
                    "approved": code,
                    "flag": False,
                    "sha256": t["sha256"],
                    "drySha256": info["dryHashes"][code],
                }
                row = {
                    **pick,
                    "history": [{**pick, "before": None, "beforeSha256": None}],
                }
                call("save", section=i, row=row, revision=i - 1)
                with self.assertRaises(ValueError):
                    call("save", section=i, row=row, revision=i - 1)
            self.assertTrue(call("open")["complete"])
            with self.assertRaises(ValueError):
                call("export", revision=2, **{**export, "tracks": []})
            dest = call("export", revision=2, **export)
            self.assertEqual(len(list(Path(dest["folder"]).glob("*.wav"))), 2)
        self.assertEqual(len(execute({"action": "take_list"})["items"]), 2)

    def test_analysis_has_no_review_or_approval(self):
        execute({**self.req, "action": "take_analyze"})
        self.assertFalse((self.root / "Strings.baktune").exists())
        with self.assertRaises(ValueError):
            execute({**self.req, "action": "take_analyze", "confirmed": False})

    def test_many_captures_require_confirmation_for_either_instrument(self):
        captures = []
        for i in range(13):
            p = self.root / f"simultaneous {i}.wav"
            p.write_bytes(Path(self.req["linked"][0]).read_bytes())
            captures.append(str(p))
        for instrument in ("guitar", "bass"):
            req = {
                **self.req,
                "instrument": instrument,
                "linked": captures,
                "action": "take_analyze",
            }
            with self.assertRaises(ValueError):
                execute({**req, "confirmed": False})
            self.assertTrue(execute(req)["notes"])
            with self.assertRaises(ValueError):
                execute({**req, "linked": [*captures, self.req["reference"]]})
