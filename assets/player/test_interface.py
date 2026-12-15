"""Static checks for the standalone player. Run browser checks for behavior."""

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).parent


class InterfaceTests(unittest.TestCase):
    def test_style_contract(self):
        css = "\n".join(
            (ROOT / name).read_text()
            for name in ("theme.css", "studio.css", "waves.css")
        )
        self.assertNotRegex(
            css, r"letter-spacing:|gradient\(|\b100vh\b|transition:\s*all"
        )
        self.assertIn("tabular-nums", css)
        self.assertIn("safe-area-inset-bottom", css)
        for layer in re.findall(r"z-index:\s*([^;]+);", css):
            self.assertRegex(layer, r"^var\(--z-[a-z-]+\)$")
            self.assertIn(layer[4:-1] + ":", css)
        waves = (ROOT / "waves.js").read_text()
        for token in re.findall(r'\bcolor\("([a-z0-9-]+)"\)', waves):
            self.assertRegex(css, rf"--{token}:\s*#[a-fA-F0-9]{{6}};")

    def test_semantic_tokens(self):
        theme = (ROOT / "theme.css").read_text()
        for role in (
            "card",
            "popover",
            "primary",
            "secondary",
            "muted",
            "accent",
            "sidebar",
        ):
            self.assertIn(f"--{role}:", theme)
            self.assertIn(f"--{role}-foreground:", theme)
        sheets = [
            theme,
            (ROOT / "studio.css").read_text(),
            (ROOT / "waves.css").read_text(),
        ]
        css = "\n".join(sheets)
        declared = set(re.findall(r"(--[a-z0-9-]+):", css))
        used = set(re.findall(r"var\((--[a-z0-9-]+)\)", css))
        self.assertEqual(used - declared, set())

    def test_playheads(self):
        waves = (ROOT / "waves.js").read_text()
        for name in ("needle", "miniHead"):
            self.assertIn(f"{name}.style.transform", waves)
            self.assertNotIn(f"{name}.style.left", waves)

    def test_astryx_token_parity(self):
        theme = (ROOT / "theme.css").read_text()
        light = theme.split(':root[data-theme="light"] {')[1].split("}")[0]
        dark = theme.split(":root {")[1].split("}")[0]
        self.assertEqual(
            set(re.findall(r"--([a-z0-9-]+):", light)),
            set(re.findall(r"--([a-z0-9-]+):", dark)),
        )
        self.assertIn("--color-accent: #1b1b1b;", light)
        self.assertIn("--color-accent: #f1f1f1;", dark)
        self.assertNotIn("@import", theme)

    @unittest.skipUnless(shutil.which("node"), "Node required for JS regression")
    def test_deferred_frame_comparison(self):
        # Run the actual selection reducer without any animation frame callbacks.
        waves = (ROOT / "waves.js").read_text()
        sync = waves[
            waves.index("  function syncVersion()") : waves.index("  function mount()")
        ]
        self.assertIn("scope.syncVersion();", (ROOT / "engine.js").read_text())
        subprocess.run(
            [
                "node",
                "-e",
                """
            const assert=require("node:assert/strict");
            const mounted=true, mode="kit", viewPair=()=>null, isFinal=false;
            const info={}, steps=[], originalDemo=[], supported=false;
            const baselineCuts=[[1.39,0.04,-26],[1.61,0.04,0]];
            const alternatives={C:{cuts:[[1.39,0.04,-13],[1.61,0.04,0]]}};
            const events=[{a:1.526,d:26,shift:-26}], $=()=>({});
            let demo,cuts,focusKey="",version="B",lastComparison="B",renders=[];
            function paint(){renders.push([comparison(),events[0].shift,cuts[0][2]])}
        """
                + sync
                + """
            syncVersion();
            version=lastComparison="C";
            syncVersion();
            assert.equal(events[0].d + events[0].shift, 13);
            version="A";
            syncVersion();
            assert.equal(comparison(),"C");
            version=lastComparison="B";
            syncVersion();
            assert.deepEqual(renders,[["B",-26,-26],["C",-13,-13],["B",-26,-26]]);
        """,
            ],
            check=True,
        )
