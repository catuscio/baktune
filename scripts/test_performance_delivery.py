"""One project protocol for linked recordings in their original WAV encodings."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

import projects
from check_group import check
from delivery import inspect, sha, verify_media
from studio import audio_io
from test_song_review import SongOperations


class Delivery(SongOperations, unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.folder = self.home / "stems"
        self.folder.mkdir()
        self.rate = rate = 24000
        t = np.arange(5 * rate) / rate
        x = 0.2 * np.sin(2 * np.pi * 103 * t)
        x[rate : rate + 24] = 1.2
        x[1] = -0.0
        self.target = self.folder / "a.wav"
        self.capture = self.folder / "b.wav"
        self.reference = self.folder / "c,audio=백킹.wav"
        audio_io.write(
            self.target, np.column_stack([x, -x * 0.8]), rate, subtype="FLOAT"
        )
        audio_io.write(self.capture, np.roll(x, 3) * 0.35, rate, subtype="PCM_24")
        audio_io.write(self.reference, x[:rate] * 0.4, rate, subtype="PCM_24")
        self.before = [sha(p) for p in (self.target, self.capture, self.reference)]

    def make(self, instrument):
        self.project = str(self.home / (instrument + ",timing=song.baktune"))
        tracks = projects.scan(self.folder)["tracks"]
        ids = [t["id"] for t in tracks]
        return self.call(
            "create",
            instrument=instrument,
            folder=str(self.folder),
            bpm=120,
            confirmed=True,
            microphones=ids[:2],
            reference=ids[-1],
            roles={ids[0]: "other", ids[1]: "other", ids[2]: "backing"},
        )

    def test_all_performances_mixed_widths_and_lengths(self):
        for inst in ("drums", "guitar", "bass"):
            with self.subTest(inst=inst):
                state = self.make(inst)
                self.assertEqual(state["instrument"], inst)
                view = self.call(
                    "song_prepare",
                    revision=1,
                    locale="en",
                    sections=[
                        {"first": 1, "last": 1, "bar": 1, "beat": 3, "ms": 10},
                        {"first": 2, "last": 2, "bar": 2, "beat": 2, "ms": -19},
                    ],
                )
                self.assertEqual(view["player"]["instrument"], inst)
                info = self.call("song_data", review=view["review"], section=1)["info"]
                self.assertEqual(set(info["quality"]), {"A", "B", "C"})
                self.assertEqual(info["quality"]["A"]["status"], "N/A")
                self.assertEqual(info["quality"]["B"]["integrity"], "PASS")
                self.assertEqual(
                    view["quality"]["1"]["B"]["warnings"],
                    info["quality"]["B"]["warnings"],
                )
                self.assertEqual(info["evidence"]["reference"], self.reference.name)
                self.assertTrue(
                    all(
                        note["ref"] is None
                        for note in info["evidence"]["notes"]
                        if note["sample"] >= self.rate
                    )
                )
                self.assertGreaterEqual(view["estimatedBytes"], 5 * self.rate * 11 * 2)
                with self.assertRaises(ValueError):
                    self.export(view)
                chosen = self.save(view, 1, "B")
                with self.assertRaises(ValueError):
                    self.save(chosen, 2, "B", corrupt=True)
                picked = self.save(chosen, 2, "A")
                result = self.export(picked)
                self.assertEqual(result, self.call("song_open")["delivery"])
                self.assertEqual(result["player"]["instrument"], inst)
                base = Path(result["export"])
                choices = json.loads((base / "receipt.json").read_text())["choices"]
                self.assertEqual(choices["1"]["quality"], view["quality"]["1"]["B"])
                self.assertEqual(choices["2"]["quality"]["status"], "N/A")
                self.assertEqual(
                    choices["1"]["intent"],
                    {"source": self.rate, "destination": self.rate + 240},
                )
                folder = base / inst.title()
                archive = base / (inst.title() + ".zip")
                report = inspect(folder / "group.json", archive)
                self.assertEqual(report["instrument"], inst)
                self.assertEqual(report["channels"], 3)
                self.assertTrue(report["map_verified"])
                self.assertEqual(len(report["files"]), 2)
                first, second = [folder / p for p in report["files"]]
                self.assertEqual(audio_io.info(first).subtype, "FLOAT")
                self.assertEqual(audio_io.info(second).subtype, "PCM_24")
                for old, new in ((self.target, first), (self.capture, second)):
                    a = audio_io.read(old, always_2d=True)[0]
                    b = audio_io.read(new, always_2d=True)[0]
                    # Same delay applied to every channel including inverted and over-unity samples.
                    np.testing.assert_array_equal(
                        a[self.rate : self.rate + 64],
                        b[self.rate + 240 : self.rate + 304],
                    )
                    np.testing.assert_array_equal(
                        a[2 * self.rate :], b[2 * self.rate :]
                    )
                    self.assertEqual(len(a), len(b))
                media = base / "daw"
                shutil.copytree(folder, media)
                self.assertEqual(verify_media(folder / "group.json", media, report), 2)
                self.assertEqual(
                    self.before,
                    [sha(p) for p in (self.target, self.capture, self.reference)],
                )
                with archive.open("ab") as stream:
                    stream.write(b"changed")
                self.assertNotIn("delivery", self.call("song_open"))

    def test_never_pad_a_linked_file(self):
        audio_io.write(
            self.folder / "a2.wav", np.zeros(self.rate), self.rate, subtype="FLOAT"
        )
        ids = [t["id"] for t in projects.scan(self.folder)["tracks"]]
        for instrument in ("drums", "guitar", "bass"):
            with self.assertRaisesRegex(ValueError, "DAW"):
                projects.dispatch(
                    {
                        "action": "create",
                        "instrument": instrument,
                        "folder": str(self.folder),
                        "project": str(
                            self.home / (instrument + ",timing=song.baktune")
                        ),
                        "bpm": 120,
                        "microphones": ids[:2],
                        "confirmed": True,
                    }
                )

    def test_one_bit_float_difference_blocks_verification(self):
        self.make("guitar")
        view = self.call(
            "song_prepare",
            revision=1,
            locale="ko",
            sections=[
                {
                    "first": 1,
                    "last": 2,
                    "variants": [
                        {
                            "edits": [
                                [2000, 13, 69000, "power"],
                                [73500, 0, 1444, "half"],
                            ]
                        }
                    ],
                }
            ],
        )
        result = self.export(self.save(view, 1, "B"))
        folder = Path(result["export"]) / "Guitar"
        group = folder / "group.json"
        path = folder / json.loads(group.read_text())["pairs"][0][1]
        self.assertTrue(check(group)["map_match"])
        x = audio_io.read(path, dtype="float32")[0]
        for frame in [1, 4000, 69001, 74000, 100000]:
            with self.subTest(frame=frame):
                changed = x.copy()
                changed.view(np.uint32)[frame, 0] ^= 1
                path.unlink()
                audio_io.write(path, changed, self.rate, subtype="FLOAT")
                data = check(group)
                self.assertFalse(data["map_match"])
                self.assertEqual(data["tracks"][0]["first_bad_frame"], frame)
