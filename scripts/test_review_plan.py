import runpy
import tempfile
import unittest
from pathlib import Path

import numpy as np

from approvals import check_studio, section_data
from review_plan import boundaries, compare_shared, coverage, inventory, ownership


class TestPlan(unittest.TestCase):
    def test_section_json_offsets_and_trailing_data(self):
        label = '수정 ,audio= ["B"]'
        text = 'const info= {"title":"수정 ,audio= [\\"B\\"]"} ,audio= ["AQID", "BAUG"]\r\n'
        self.assertEqual(section_data(text), ({"title": label}, ["AQID", "BAUG"]))
        self.assertEqual(section_data("{},audio=[]"), ({}, []))
        for invalid in (
            text + "alert(1)",
            text + "{}",
            "const info={}[]",
            "const info=[],audio=[]",
            "const info={},audio={}",
            "const info={},audio=[",
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                section_data(invalid)

    def test_ranges(self):
        m = {"lo": 3, "hi": 4, "first": 2, "last": 5}
        self.assertEqual(
            coverage([m], 1, 6),
            {"uncovered": [1, 6], "padding_only": [2, 5], "focus_outside_audio": []},
        )

    def test_duplicate_and_collision(self):
        a = {"id": "a", "start": 0, "end": 5, "sha256": "a"}
        out = ownership(
            [
                a,
                dict(a, id="b"),
                dict(a, id="c", sha256="b"),
                dict(a, id="d", start=5, end=10),
            ]
        )
        self.assertEqual(out["duplicates"], [["a", "b"]])
        self.assertEqual(out["conflicts"], [["a", "c", 0, 5]])

    def test_cut(self):
        edits = [[1, 3, 2], [8, 0, 2]]
        self.assertEqual(boundaries(edits, [{"id": "x", "start": 1, "end": 10}]), [])
        self.assertEqual(len(boundaries(edits, [{"id": "x", "start": 2, "end": 5}])), 2)

    def test_shared(self):
        m = {"owners": [1, 2], "start": 10, "end": 20}
        r = compare_shared(
            [m, dict(m, winner=2), dict(m, winner=2, evidence="selection")],
            lambda i, a, b: np.full((b - a, 2), i),
        )
        self.assertEqual(
            [v["state"] for v in r], ["unresolved", "unresolved", "documented"]
        )

    def test_missing(self):
        with tempfile.TemporaryDirectory() as root:
            config = {"bars": [1, 1], "sections": {"1": {"version": "B"}}}
            self.assertTrue(inventory(root, config, {"saved": {}})["issues"])

    def test_reject_truncated_audio_even_before_approval(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "01"
            folder.mkdir()
            (folder / "data.js").write_text(
                'const info={"tracks":[{"key":"A","version":true}]},audio=[]'
            )
            with self.assertRaisesRegex(ValueError, "Track count.*01"):
                check_studio(root, [], {"saved": {}})

    def test_routes(self):
        allow = runpy.run_path(
            str(Path(__file__).resolve().parents[1] / "assets/player/serve_studio.py")
        )["permitted"]
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "index.html").write_text(
                'const project={"ranges":[' + ",".join(["1"] * 101) + "]}"
            )
            (p / "101").mkdir()
            (p / "101/data.js").touch()
            for path in ["/101/data.js", "/index.html?101"]:
                self.assertTrue(allow(p, path))
            for path in [
                "/0101/data.js",
                "/index.html?102",
                "/../101/data.js",
                "/00/data.js",
                "/index.html?1",
            ]:
                self.assertFalse(allow(p, path))

    def test_swapped_and_cancelled(self):
        import base64
        import io
        import json

        from studio import audio_io

        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "01"
            p.mkdir()
            config = {
                "bars": [1, 1],
                "frames_per_bar": 10,
                "sections": {"1": {"version": "A"}},
            }
            decision: dict[str, str | None] = {"approved": "A"}
            state = {"saved": {"1": decision}, "confirmed": {"1": "A"}}
            m = {
                "n": 1,
                "first": 1,
                "lo": 1,
                "hi": 1,
                "frames": 10,
                "rate": 48000,
                "tracks": [{"key": "A", "version": True}],
            }

            def write(level):
                buf = io.BytesIO()
                audio_io.write(buf, np.full(10, level), 48000, subtype="PCM_16")
                (p / "data.js").write_text(
                    "const info="
                    + json.dumps(m)
                    + ",audio="
                    + json.dumps([base64.b64encode(buf.getvalue()).decode()])
                )

            write(0.1)
            result = inventory(root, config, state)
            self.assertFalse(result["issues"])
            config["sections"]["1"]["sha256"] = result["sections"][0]["sha256"]
            write(0.2)
            self.assertIn(
                ["1", "changed_audio"], inventory(root, config, state)["issues"]
            )
            decision["approved"] = None
            self.assertTrue(
                any(
                    t[1] == "approval_mismatch"
                    for t in inventory(root, config, state)["issues"]
                )
            )

    def test_unplanned_gain(self):
        import json

        from dry_report import report
        from studio import audio_io

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            x = np.linspace(-0.4, 0.4, 4800)
            for name, level in [("a", 1), ("b", 1), ("c", 1), ("d", 0.9)]:
                audio_io.write(p / (name + ".wav"), level * x, 48000, subtype="PCM_24")
            spec = {
                "rate": 48000,
                "frames": 4800,
                "start": 0,
                "pairs": [["a.wav", "b.wav"], ["c.wav", "d.wav"]],
                "edits": [],
            }
            (p / "group.json").write_text(json.dumps(spec))
            self.assertEqual(report(p / "group.json", {})["status"], "pcm_mismatch")
