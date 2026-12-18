import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import engine_diagnostics as diag


@unittest.skipUnless(sys.platform == "darwin", "macOS process groups")
class WorkerLifetime(unittest.TestCase):
    def test_requires_own_group_and_actual_parent(self):
        worker = Path(__file__).with_name("desktop_worker.py")
        for parent, group in [(str(os.getpid()), None), ("1", 0)]:
            result = subprocess.run(
                [sys.executable, "-EsB", worker, "--ipc-v1"],
                env={"BAKTUNE_HOST_PID": parent},
                process_group=group,
                check=False,
                input=b"",
                capture_output=True,
                timeout=10,
            )
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, b"")
            self.assertEqual(result.stderr, b"")

    def test_host_exit_during_analysis(self):
        # Both descendants inherit the outer stderr. A leaked process keeps
        # the pipe open past the timeout even though the fake host has exited.
        blocked = """
import runpy, subprocess, sys
from pathlib import Path
sys.argv = sys.argv[1:]
sys.path.insert(0, str(Path(sys.argv[0]).parent))
import projects
def scan(folder):
    analyzer = subprocess.Popen(["/bin/sleep", "15"])
    print("analyzing", file=sys.__stdout__, flush=True)
    analyzer.wait()
projects.scan = scan
runpy.run_path(sys.argv[0], run_name="__main__")
"""
        host = r"""
import os, subprocess, sys
env = dict(os.environ, BAKTUNE_HOST_PID=str(os.getpid()))
p = subprocess.Popen([sys.executable, "-EsB", "-c", *sys.argv[1:], "--ipc-v1"],
    process_group=0, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
assert p.stdout.readline() == b'{"ready":1}\n'
p.stdin.write(b'[1,{"action":"scan","folder":"."}]\n')
p.stdin.flush()
assert p.stdout.readline() == b'analyzing\n'
os._exit(0)
"""
        with tempfile.TemporaryDirectory() as home:
            worker = Path(__file__).with_name("desktop_worker.py").resolve()
            subprocess.run(
                [sys.executable, "-EsB", "-c", host, blocked, worker],
                cwd=home,
                env={"HOME": home, "PATH": "/usr/bin:/bin"},
                timeout=8,
                capture_output=True,
                check=True,
            )


@unittest.skipUnless(sys.platform == "darwin", "macOS diagnostic store")
class Diagnostics(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(Path, "home", return_value=self.home))
        self.path = (
            self.home / "Library/Application Support/BakTune/Diagnostics/engine.sqlite3"
        )

    def test_production_only_and_private(self):
        secret = "/Users/musician/secret.wav"
        args = [
            sys.executable,
            "-EsB",
            Path(__file__).with_name("desktop_worker.py"),
            "--ipc-v1",
        ]
        for diagnostic in [False, True]:
            output = subprocess.run(
                args + (["--diagnostics"] if diagnostic else []),
                cwd=self.home,
                env={"HOME": str(self.home), "PATH": "/usr/bin:/bin"},
                input=f'[1,{{"action":"scan","folder":"{secret}"}}]\n[2,{{"action":"{secret}"}}]\n',
                text=True,
                capture_output=True,
                timeout=15,
                check=True,
            )
            self.assertIn('{"ready":1}', output.stdout)
            self.assertEqual(self.path.exists(), diagnostic)
        self.assertNotIn(secret.encode(), self.path.read_bytes())
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(
                db.execute("SELECT action,outcome FROM events").fetchall(),
                [("scan", "error")],
            )

    def test_expiry_rotation_and_busy_store(self):
        with patch("engine_diagnostics.time.time", return_value=100):
            diag.record("open", True, 1000000)
        diag.record("scan", True, 2000000)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(
                db.execute("SELECT action,elapsed_ms FROM events").fetchall(),
                [("scan", 2)],
            )
            db.execute("BEGIN IMMEDIATE")
            diag.record("open", False, 0)
            db.rollback()
            self.assertEqual(db.execute("SELECT count(*) FROM events").fetchone(), (1,))
            for _ in range(diag.LIMIT):
                diag.record("open", True, 500)
            self.assertEqual(
                db.execute("SELECT count(*) FROM events").fetchone(), (diag.LIMIT,)
            )
            self.assertIsNone(
                db.execute("SELECT 1 FROM events WHERE action='scan'").fetchone()
            )

    def test_untrusted_store(self):
        diag.record([], False, 0)
        self.assertFalse(self.path.exists())
        self.path.parent.mkdir(parents=True, mode=0o700)
        target = self.home / "source"
        target.write_text("keep")
        self.path.symlink_to(target)
        diag.record("open", False, 0)
        self.assertEqual(target.read_text(), "keep")
        self.path.unlink()
        self.path.write_text("broken")
        self.path.chmod(0o600)
        diag.record("open", False, 0)
        self.assertEqual(self.path.read_text(), "broken")
