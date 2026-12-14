"""Static checks for the standalone player. Run browser checks for behavior."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).parent


class InterfaceTests(unittest.TestCase):
    def test_style_contract(self):
        css = "\n".join(
            (ROOT / name).read_text() for name in ("studio.css", "waves.css")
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

    def test_playheads(self):
        waves = (ROOT / "waves.js").read_text()
        for name in ("needle", "miniHead"):
            self.assertIn(f"{name}.style.transform", waves)
            self.assertNotIn(f"{name}.style.left", waves)
