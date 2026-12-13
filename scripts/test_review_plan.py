import runpy
import tempfile
import unittest
from pathlib import Path

import numpy as np
from review_plan import boundaries, compare_shared, coverage, inventory, ownership


class TestPlan(unittest.TestCase):
    def test_ranges(self):
        m = dict(lo=3, hi=4, first=2, last=5)
        self.assertEqual(
            coverage([m], 1, 6),
            dict(uncovered=[1, 6], padding_only=[2, 5], focus_outside_audio=[]),
        )

    def test_duplicate_and_collision(self):
        a = dict(id="a", start=0, end=5, sha256="a")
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
        self.assertEqual(boundaries(edits, [dict(id="x", start=1, end=10)]), [])
        self.assertEqual(len(boundaries(edits, [dict(id="x", start=2, end=5)])), 2)

    def test_shared(self):
        m = dict(owners=[1, 2], start=10, end=20)
        r = compare_shared(
            [m, dict(m, winner=2), dict(m, winner=2, evidence="selection")],
            lambda i, a, b: np.full((b - a, 2), i),
        )
        self.assertEqual(
            [v["state"] for v in r], ["unresolved", "unresolved", "documented"]
        )

    def test_missing(self):
        with tempfile.TemporaryDirectory() as root:
            config = dict(bars=[1, 1], sections={"1": dict(version="B")})
            self.assertTrue(inventory(root, config, dict(saved={}))["issues"])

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

        import soundfile as sf

        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "01"
            p.mkdir()
            config = dict(
                bars=[1, 1], frames_per_bar=10, sections={"1": dict(version="A")}
            )
            state = dict(saved={"1": dict(approved="A")}, confirmed={"1": "A"})
            m = dict(
                n=1,
                first=1,
                lo=1,
                hi=1,
                frames=10,
                rate=48000,
                tracks=[dict(key="A", version=True)],
            )

            def write(level):
                buf = io.BytesIO()
                sf.write(buf, np.full(10, level), 48000, format="WAV", subtype="PCM_16")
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
            state["saved"]["1"]["approved"] = None
            self.assertTrue(
                any(
                    t[1] == "approval_mismatch"
                    for t in inventory(root, config, state)["issues"]
                )
            )

    def test_unplanned_gain(self):
        import json

        import soundfile as sf
        from dry_report import report

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            x = np.linspace(-0.4, 0.4, 4800)
            for name, level in [("a", 1), ("b", 1), ("c", 1), ("d", 0.9)]:
                sf.write(p / (name + ".wav"), level * x, 48000, subtype="PCM_24")
            spec = dict(
                rate=48000,
                frames=4800,
                start=0,
                pairs=[["a.wav", "b.wav"], ["c.wav", "d.wav"]],
                edits=[],
            )
            (p / "group.json").write_text(json.dumps(spec))
            self.assertEqual(report(p / "group.json", {})["status"], "pcm_mismatch")
