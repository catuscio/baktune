import json
import tempfile
import unittest
from pathlib import Path

from delivery import selection
from demo import make_demo
from desktop_review import status


class Demo(unittest.TestCase):
    def test_cli_and_ai(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            self.assertFalse(status(home)["selections_complete"])
            root = home / "paper-v1"
            make_demo(root)
            hashes = json.loads(Path(__file__).with_name("paper_v1.json").read_bytes())
            path = home / "Paper Lanterns.baktune/decisions/snapshot.json"
            path.parent.mkdir(parents=True)
            saved = {}
            state = {
                "schema": 2,
                "mode": "review",
                "project": "drum-tighten:example:paper-v1",
                "saved": saved,
                "revision": 2,
            }
            for i, v in [("1", "C"), ("2", "A")]:
                wet, dry = hashes[i][v]
                saved[i] = {
                    "approved": v,
                    "sha256": wet,
                    "drySha256": dry,
                    "flag": False,
                }
            path.write_text(json.dumps(state))
            self.assertTrue(status(home)["selections_complete"])
            selection(root / "plan.json", path)
            for key, value in [
                ("flag", True),
                ("sha256", "changed"),
                ("drySha256", "changed"),
            ]:
                old = saved["1"][key]
                saved["1"][key] = value
                path.write_text(json.dumps(state))
                self.assertFalse(status(home)["selections_complete"])
                with self.assertRaises(ValueError):
                    selection(root / "plan.json", path)
                saved["1"][key] = old
