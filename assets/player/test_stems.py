import json
import re
import tempfile
import unittest
from pathlib import Path

import numpy as np

import audio_io
from build import ROOT, render
from stems import inventory, package


def fixture(root):
    src = root / "recordings"
    src.mkdir()
    uses = ["A", "B", "micA", "micB", "vocal", "vocal", "click"] + ["part"] * 5
    for i, use in enumerate(uses):
        audio_io.write(src / f"{i:02} {use}.wav", np.zeros((48000, 1 + i % 2)), 24000)
    cfg = inventory(src)
    assert cfg["files"][4]["hints"] == ["vocal"]
    assert all(t["use"] == "review" for t in cfg["files"])
    for row, use in zip(cfg["files"], uses, strict=True):
        row.update(use=use, group="Room L/R")
    cfg.update(
        aligned=True, song="Test", bpm=120, first=1, sections=[{"first": 1, "last": 1}]
    )
    return cfg


class Test(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = fixture(self.root)

    def run_pack(self):
        manifest = self.root / "test.json"
        manifest.write_text(json.dumps(self.cfg))
        package(manifest, self.root / "player")

    def test_mapping(self):
        self.run_pack()
        html = (self.root / "player/index.html").read_text()
        self.assertIn("Room L/R", html)
        self.assertIn('"stem5":"vocal"', html)
        self.assertTrue((self.root / "player/01/data.js").is_file())

    def test_bad_inputs(self):
        for index, use in [(4, "review"), (1, "skip"), (3, "skip"), (7, "A")]:
            row = self.cfg["files"][index]
            prev = row["use"]
            row["use"] = use
            with self.assertRaises(ValueError):
                self.run_pack()
            row["use"] = prev
        self.cfg["aligned"] = False
        with self.assertRaises(ValueError):
            self.run_pack()
        self.cfg["aligned"] = True
        audio_io.write(self.root / "recordings/00 A.wav", np.zeros(48000), 48000)
        with self.assertRaises(ValueError):
            self.run_pack()

    def test_drums_only(self):
        self.cfg["files"] = self.cfg["files"][:2]
        self.run_pack()


class StudioBuild(unittest.TestCase):
    def test_translation_and_inlining(self):
        translations = json.loads((ROOT / "ko.json").read_text())
        template = (ROOT / "studio.html").read_text() + (
            ROOT / "waves.html"
        ).read_text()
        needed = set(re.findall(r"\{\{([^}]+)\}\}", template)) - {"locale"}
        self.assertFalse(needed - translations.keys())
        for locale in ["en", "ko"]:
            html = render(
                {
                    "song": "</script><script>x",
                    "locale": locale,
                    "bpm": 120,
                    "beats": 4,
                    "ranges": ["1"],
                }
            )
            self.assertEqual(html.count("</script>"), 1)
            self.assertIn(f'lang="{locale}"', html)
            self.assertNotIn("/* WAVES */", html)
            self.assertNotIn("/* INTERACTIVE */", html)
            self.assertNotIn("{{", html)
            self.assertIn("function setupInteractive", html)
        with self.assertRaises(ValueError):
            render({"song": "Song", "bpm": 120, "beats": 3, "ranges": ["1"]})

    def test_reject_invalid_tempo(self):
        for value in ("120", 0, None, True, float("nan")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                render({"bpm": value, "beats": 4, "ranges": ["1"]})

    def test_final_mode(self):
        from section import write_section

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            x = np.zeros((8000, 2))
            original = ("A", "Dry", x)
            edit = ("B", "Final", x)
            with self.assertRaises(ValueError):
                write_section(root, 1, 48000, {}, [edit], [])
            with self.assertRaises(ValueError):
                write_section(root, 1, 48000, {}, [original, edit], [], mode="final")
            hashes = write_section(root, 1, 48000, {}, [edit], [], mode="final")
            self.assertEqual(list(hashes), ["B"])
            with self.assertRaises(FileExistsError):
                write_section(root, 1, 48000, {}, [edit], [], mode="final")

    def test_additional_versions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = fixture(root)
            cfg["files"][-1].update(use="R")
            manifest = root / "mapping.json"
            manifest.write_text(json.dumps(cfg))
            package(manifest, root / "more")
            text = (root / "more/01/data.js").read_text()
            meta = json.JSONDecoder().raw_decode(text.split("const info=", 1)[1])[0]
            self.assertTrue(
                any(t["key"] == "R" and t["version"] for t in meta["tracks"])
            )
            for row in cfg["files"]:
                if row["use"] not in ("B", "part", "click", "vocal"):
                    row.update(use="skip")
            cfg.update(mode="final", locale="ko")
            manifest.write_text(json.dumps(cfg))
            package(manifest, root / "final")
            self.assertIn('"mode":"final"', (root / "final/index.html").read_text())
