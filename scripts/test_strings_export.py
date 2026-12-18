"""Experimental isolated performance export using only generated PCM."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from review_plan import decode
from strings_export import _verify, export, prepare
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

    def test_missing_managed_lock(self):
        self.prepare()
        self.snapshot = (
            self.dest.parent / "song.baktune" / "decisions" / "snapshot.json"
        )
        self.snapshot.parent.mkdir(parents=True)
        with self.assertRaises(FileNotFoundError):
            self.export()
        self.assertFalse(self.dest.exists())

    def test_player_compatibility_does_not_admit_modified_html(self):
        self.prepare()
        index = self.studio / "index.html"
        text = index.read_text()
        for altered in (
            text + "<script></script>",
            text.replace('"song":"Test', '"song":"Changed'),
        ):
            self.assertNotEqual(altered, text)
            index.write_text(altered)
            with self.assertRaisesRegex(ValueError, "reproduce"):
                self.export()
            self.assertFalse(self.dest.exists())

    def test_trusted_player_still_requires_exact_project(self):
        self.prepare()
        index = self.studio / "index.html"
        marker = "const project="
        tail = index.read_text().split(marker, 1)[1]
        _, end = json.JSONDecoder().raw_decode(tail)
        shell = "<script>" + marker + ";</script>"
        digest = hashlib.sha256(shell.encode()).hexdigest()
        with patch.dict("strings_export._PREVIOUS", {("guitar", "en"): (digest,)}):
            # Even an allowed shell cannot change one byte of the project.
            player = shell.replace(marker, marker + tail[:end])
            index.write_text(player.replace('"song":', '"song": ', 1))
            with self.assertRaisesRegex(ValueError, "reproduce"):
                self.export()
            self.assertFalse(self.dest.exists())
            index.write_text(player)
            self.export()
            self.assertTrue((self.dest / "guitar-01.wav").is_file())

    def test_staged_mutation(self):
        self.prepare()

        def mutate(paths, tracks, choices):
            _verify(paths, tracks, choices)
            with tracks[0].open("r+b") as f:
                f.seek(-1, 2)
                f.write(b"X")

        with (
            patch("strings_export._verify", mutate),
            self.assertRaisesRegex(ValueError, "Staged export"),
        ):
            self.export()
        self.assertFalse(self.dest.exists())

    def test_competing_directory(self):
        from delivery import publish_directory

        self.prepare()

        def compete(staged, dest):
            dest.mkdir()
            publish_directory(staged, dest)

        with (
            patch("strings_export.publish_directory", compete),
            self.assertRaises(FileExistsError),
        ):
            self.export()
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_mixed_precision_linked_guitar(self):
        source = self.targets[0]
        x, _ = audio_io.read(source, dtype="float32")
        x[8151] = [1.25, -1.5]
        x[8300] = [2**-40, -(2**-40)]
        x[40001] = [-0.0, 2**-80]
        x[-1] = [2**-36, -0.0]
        audio_io.write(source, x, 16000, subtype="FLOAT")
        # A backing can end before the target if it covers both reviews.
        audio_io.write(self.targets[2], np.zeros(64000), 16000, subtype="PCM_24")
        self.prepare()
        self.export()
        receipt = json.loads((self.dest / "receipt.json").read_text())
        self.assertEqual(receipt["subtypes"], ["FLOAT", "PCM_24"])
        outputs = sorted(self.dest.glob("*.wav"))
        y, _ = audio_io.read(outputs[0], dtype="float32")
        self.assertEqual(y[8160:16160].tobytes(), x[8000:16000].tobytes())
        self.assertEqual(y[32000:].tobytes(), x[32000:].tobytes())
        for sample in (8460, 40001, -1):
            changed = y.copy()
            changed[sample, 0] = 2**-45
            audio_io.write(outputs[0], changed, 16000, subtype="FLOAT")
            with self.assertRaisesRegex(ValueError, "Unexpected change|Output differs"):
                _verify(self.targets[:2], outputs, receipt["choices"])

    def test_float_bass_desktop(self):
        from desktop_worker import execute

        self.spec["instrument"] = "bass"
        for row in self.spec["sections"]:
            row.update(target=self.targets[1], linked=[], ms=-12)
        signal, _ = audio_io.read(self.targets[1], dtype="float32")
        signal[11979] = 2**-32
        audio_io.write(self.targets[1], signal, 16000, subtype="FLOAT")
        root = Path(execute(self.desktop())["folder"])
        out = root / "bass-01.wav"
        self.assertEqual(audio_io.info(out).subtype, "FLOAT")
        y, _ = audio_io.read(out, dtype="float32")
        self.assertEqual(y[11979 - 192], signal[11979])
        self.assertEqual(y[32000:].tobytes(), signal[32000:].tobytes())

    def test_require_backing_coverage(self):
        audio_io.write(self.targets[2], np.zeros(63999), 16000, subtype="FLOAT")
        with self.assertRaisesRegex(ValueError, "aligned"):
            self.prepare()
        self.assertFalse(self.studio.exists())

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

    def test_approved_join_warning_is_advisory(self):
        self.spec["sections"][0].update(
            protect=[],
            variants=[
                {"label": "wide", "transitions": [[430, 515, 76], [1100, 1300, 0]]}
            ],
        )
        self.prepare()
        self.export()
        choice = json.loads((self.dest / "receipt.json").read_text())["choices"][0]
        self.assertTrue(choice["reviewJoins"])
        self.assertEqual(choice["warnings"], ["reused"])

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

    def desktop(self):
        from desktop_worker import execute

        self.prepare()
        self.snapshot.write_text(json.dumps(self.state))
        inputs = {
            "manifest": str(self.manifest),
            "studio": str(self.studio),
            "snapshot": str(self.snapshot),
        }
        checked = execute({"action": "strings_inspect", **inputs})
        self.assertEqual([c["code"] for c in checked["choices"]], ["B", "A"])
        self.assertEqual(checked["backing"], self.targets[2:])
        return {
            "action": "strings_export",
            **inputs,
            "hashes": checked["hashes"],
            "confirmed": True,
            "output": str(self.dest.parent),
        }

    def test_desktop_export(self):
        from desktop_worker import execute

        req = self.desktop()
        result = execute(req)
        root = Path(result["folder"])
        self.assertEqual(result["count"], 2)
        self.assertEqual(root.parent, self.dest.parent)
        self.assertEqual(
            {p.name for p in root.iterdir()},
            {"guitar-01.wav", "guitar-02.wav", "receipt.json"},
        )
        self.export()
        for path in root.iterdir():
            self.assertEqual(path.read_bytes(), (self.dest / path.name).read_bytes())
        self.assertNotEqual(result["folder"], execute(req)["folder"])

    def test_large_performance_keeps_reference_out_of_both_exports(self):
        from desktop_worker import execute

        source, rate = audio_io.read(self.targets[0], always_2d=True)
        backup = Path(self.targets[2]).read_bytes()
        links = [self.targets[1]]
        for i in range(12):
            p = self.dest.parent / str(i) / "보컬 (take).wav"
            p.parent.mkdir()
            value = np.roll(source, i + 1, axis=0) * (i + 1) / 16
            audio_io.write(p, value if i % 2 else value[:, 0], rate, subtype="PCM_24")
            links.append(str(p))
        for section in self.spec["sections"]:
            section["linked"] = links
        result = execute(self.desktop())
        self.assertEqual(result["count"], 14)
        self.export()
        for i, track in enumerate([self.targets[0], *links], 1):
            name = f"guitar-{i:02}.wav"
            p = Path(result["folder"]) / name
            self.assertEqual(p.read_bytes(), (self.dest / name).read_bytes())
            original, _ = audio_io.read(track, always_2d=True)
            edited, _ = audio_io.read(p, always_2d=True)
            np.testing.assert_array_equal(edited[8160:16190], original[8000:16030])
            np.testing.assert_array_equal(edited[32000:], original[32000:])
        self.assertEqual(Path(self.targets[2]).read_bytes(), backup)

    def test_desktop_requires_current_confirmation(self):
        from desktop_worker import execute

        req = self.desktop()
        for changes in [
            {"confirmed": False},
            {"hashes": []},
            {"output": str(self.studio)},
        ]:
            with self.assertRaises(ValueError):
                execute(req | changes)
        alias = self.studio.parent / "alias"
        alias.symlink_to(self.studio, target_is_directory=True)
        with self.assertRaises(ValueError):
            execute(req | {"studio": str(alias)})
        self.snapshot.write_text(json.dumps(self.state, indent=2))
        with self.assertRaises(ValueError):
            execute(req)
        self.state["saved"]["1"]["flag"] = True
        self.snapshot.write_text(json.dumps(self.state))
        with self.assertRaises(ValueError):
            execute(req | {"action": "strings_inspect"})
        self.assertFalse(list(self.dest.parent.glob("BakTune-*")))

    def test_desktop_bass(self):
        from desktop_worker import execute

        self.spec["instrument"] = "bass"
        for row in self.spec["sections"]:
            row["target"] = self.targets[1]
            row["linked"] = []
        result = execute(self.desktop())
        self.assertEqual(result["count"], 1)
        self.assertTrue((Path(result["folder"]) / "bass-01.wav").is_file())
