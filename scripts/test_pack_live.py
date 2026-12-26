"""Offline optional integration test against real pinned files in a fresh home."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from demo import make_demo
from models import registry


@unittest.skipUnless(
    os.environ.get("BAKTUNE_TEST_PACKS") and registry.supported(),
    "requires local pinned packs on supported macOS",
)
class LivePackTest(unittest.TestCase):
    def test_switch_while_player_engine_stays_open(self):
        folder = Path(os.environ["BAKTUNE_TEST_PACKS"]).resolve(strict=True)
        scripts = Path(__file__).resolve().parent
        home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        make_demo(home / "seed")
        env = {
            "HOME": str(home),
            "PATH": "/usr/bin:/bin",
            "LANG": "en_US.UTF-8",
            "CFFIXED_USER_HOME": str(home),
        }

        def manage(op, key):
            cmd = [sys.executable, "-EsB", str(scripts / "model_packs.py"), op, key]
            if op == "import":
                cmd.append(str(folder / registry.PACKS[key].filename))
            subprocess.run(
                cmd, env=env, stdout=subprocess.DEVNULL, check=True, timeout=30
            )

        with subprocess.Popen(
            [sys.executable, "-EsB", str(scripts / "desktop_worker.py"), "--ipc-v1"],
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        ) as worker:
            assert worker.stdin and worker.stdout
            writer, reader = worker.stdin, worker.stdout
            self.assertEqual(json.loads(reader.readline()), {"ready": 1})
            project = str(home / "Test.baktune")

            def call(action, **args):
                print(
                    json.dumps(
                        [1, dict(action=action, project=project, locale="en", **args)]
                    ),
                    file=writer,
                    flush=True,
                )
                seq, value = json.loads(reader.readline())
                self.assertEqual(seq, 1)
                self.assertNotIn("error", value)
                return value

            raw = str(home / "seed/raw")
            ids = [t["id"] for t in call("scan", folder=raw)["tracks"]]
            state = call(
                "create",
                folder=raw,
                bpm=120,
                confirmed=True,
                microphones=ids,
                roles=dict(zip(ids, ["kick", "snare", "oh", "oh"], strict=True)),
            )
            dsp = call("analyze")
            self.assertFalse(dsp["cached"])
            self.assertFalse(dsp.get("model_evidence"))
            self.assertFalse(
                (home / "Library/Application Support/BakTune/AnalysisPacks").exists()
            )
            for key in ("runtime", "small", "full"):
                manage("import", key)

            def replay(expected):
                self.assertEqual(call("analyze"), dict(expected, cached=True))

            replay(dsp)

            def enable(key):
                manage("enable", key)
                analysis = call("analyze")
                self.assertFalse(analysis["cached"])
                evidence = analysis["model_evidence"]["beats"]
                self.assertEqual(evidence["pack"], key)
                self.assertIn(
                    evidence["status"], ("agree", "different", "unknown", "half_double")
                )
                replay(analysis)
                return analysis

            small = enable("small")
            enable("ensemble")
            enable("full")
            manage("disable", "full")
            replay(dsp)
            manage("enable", "small")
            replay(small)
            manage("remove", "runtime")
            replay(dsp)
            self.assertEqual(call("open")["revision"], state["revision"])
            writer.close()
            self.assertEqual(worker.wait(timeout=10), 0)
