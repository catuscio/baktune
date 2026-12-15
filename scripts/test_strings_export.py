"""Experimental isolated performance export using only generated PCM."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from review_plan import decode
from strings_export import export, prepare
from studio import audio_io


class IsolatedTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.manifest = root / "spec.json"
        self.snapshot = root / "snapshot.json"
        self.studio = root / "studio"
        self.dest = root / "isolated"
        signal = np.zeros(80000)
        signal[8000:16000] = 0.2 * np.sin(np.arange(8000) * 0.1)
        signal[40000:48000] = signal[8000:16000]
        signal[-1000] = 0.11
        self.targets = []
        for i, x in enumerate(
            [np.column_stack([signal, -signal]), np.roll(signal, 3), signal * 0.25]
        ):
            p = root / f"{i}.wav"
            audio_io.write(p, x, 16000, subtype="PCM_24")
            self.targets.append(str(p))
        self.spec: dict = {
            "instrument": "guitar",
            "same_performance": True,
            "song": "Test",
            "bpm": 120,
            "sections": [
                {
                    "title": "Verse",
                    "first": i,
                    "last": i,
                    "target": self.targets[0],
                    "linked": [self.targets[1]],
                    "backing": {"Drums": self.targets[2]},
                    "ms": 10,
                }
                for i in (1, 2)
            ],
        }

    def prepare(self):
        self.manifest.write_text(json.dumps(self.spec))
        prepare(self.manifest, self.studio)
        html = (self.studio / "index.html").read_text()
        project, _ = json.JSONDecoder().raw_decode(html.split("const project=", 1)[1])
        saved = {}
        for i, code in enumerate(["B", "A"], 1):
            meta, _, digest = decode(self.studio / f"{i:02}/data.js", code)
            saved[str(i)] = {
                "approved": code,
                "flag": False,
                "sha256": digest,
                "drySha256": meta["dryHashes"][code],
            }
        self.state: dict = {
            "project": project["storage"],
            "schema": 2,
            "mode": "review",
            "saved": saved,
        }

    def export(self):
        self.snapshot.write_text(json.dumps(self.state))
        export(self.manifest, self.studio, self.snapshot, self.dest)

    def test_guitar(self):
        self.prepare()
        self.export()
        self.assertEqual(len(list(self.dest.glob("*.wav"))), 2)
        for i, src in enumerate(self.targets[:2], 1):
            x, _ = audio_io.read(src, always_2d=True)
            y, _ = audio_io.read(self.dest / f"guitar-{i:02}.wav", always_2d=True)
            np.testing.assert_array_equal(x[32000:], y[32000:])
            np.testing.assert_array_equal(x[8000:16010], y[8160:16170])
        with self.assertRaises(FileExistsError):
            self.export()

    def test_bass(self):
        self.spec["instrument"] = "bass"
        for row in self.spec["sections"]:
            row["target"] = self.targets[1]
            row["linked"] = []
            row["ms"] = -9
        self.prepare()
        self.export()
        self.assertTrue((self.dest / "bass-01.wav").is_file())
        self.assertFalse((self.dest / "bass-02.wav").exists())

    def test_reject_unsafe(self):
        self.spec["same_performance"] = False
        with self.assertRaises(ValueError):
            self.prepare()
        self.spec["same_performance"] = True
        self.spec["sections"][1]["first"] = 1
        with self.assertRaises(ValueError):
            self.prepare()
        self.spec["sections"][1]["first"] = 2
        self.prepare()
        row = self.state["saved"]["1"]
        for invalid in [
            {"flag": True},
            {"drySha256": "bad"},
            {"approved": None},
            {"sha256": "bad"},
        ]:
            self.state["saved"]["1"] = {**row, **invalid}
            with self.assertRaises(ValueError):
                self.export()
        self.state["saved"]["1"] = row
        with Path(self.targets[2]).open("ab") as f:
            f.write(b"changed")
        with self.assertRaises(ValueError):
            self.export()
        self.assertFalse(self.dest.exists())
