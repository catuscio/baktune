import base64
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from portable_demo import build


class Portable(unittest.TestCase):
    def test_both_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "demo.html"
            build(output)
            page = output.read_text()
            self.assertNotIn("/data.js", page)
            self.assertNotIn(str(Path.home()), page)
            self.assertIn("default-src 'none'", page)
            sections = json.JSONDecoder().raw_decode(
                page.split("const [info,audio]=")[1]
            )[0]
            self.assertEqual(len(sections), 2)
            for info, layers in sections:
                self.assertEqual(len(layers), 5)
                for track, encoded in zip(info["tracks"], layers, strict=True):
                    digest = hashlib.sha256(
                        base64.b64decode(encoded, validate=True)
                    ).hexdigest()
                    self.assertEqual(track["sha256"], digest)
