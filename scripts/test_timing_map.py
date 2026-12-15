"""Check sample-accurate timing tables without rendering audio."""

import itertools
import os
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from timing_map import timing_map


class TimingMap(unittest.TestCase):
    def test_changes(self):
        rows = timing_map(
            3, 48000, ["1:120:4/4", "2:120:7/8", "3:60:3/4"], offset=512, frames=324512
        )
        self.assertEqual(len(rows), 14)
        self.assertEqual(rows[4], (2, 1, "120", "7/8", 96512, 108512))
        self.assertEqual(rows[11][-2:], (180512, 228512))
        self.assertEqual(rows[-1][-1], 324512)
        self.assertTrue(all(a[-1] == b[-2] for a, b in itertools.pairwise(rows)))

    def test_fractional_carry(self):
        rows = timing_map(10000, 44100, ["1:177:4/4", "5000:113.25:6/8"])
        expected = 44100 * 60 * (Fraction(4999 * 4, 177) + Fraction(5001 * 3 * 4, 453))
        self.assertEqual(rows[-1][-1], round(expected))
        self.assertEqual(
            rows[4999 * 4][-2], round(Fraction(44100 * 60 * 4999 * 4, 177))
        )

    def test_invalid(self):
        for changes in (
            [],
            ["2:100:4/4"],
            ["1:0:3/4"],
            ["1:nan:3/4"],
            ["1:80:4/3"],
            ["1:120:4/4"] * 2,
            ["1:110:2/4", "3:120:4/4"],
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                timing_map(2, 48000, changes)
        for kwargs in ({"frames": 95999}, {"offset": -1}):
            with self.assertRaises(ValueError):
                timing_map(1, 48000, ["1:120:4/4"], **kwargs)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            cli = Path(__file__).resolve().parents[1] / "baktune"
            cmd = [
                sys.executable,
                str(cli),
                "timing-map",
                "1",
                "--rate",
                "48000",
                "--change",
                "1:120:6/8",
            ]

            def run(*extra):
                return subprocess.run(
                    [*cmd, *extra],
                    cwd=tmp,
                    env={
                        **os.environ,
                        "UV_OFFLINE": "1",
                        "UV_CACHE_DIR": str(Path(tmp) / "cache"),
                    },
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=45,
                )

            result = run()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.splitlines()[-1], "1,6,120,6/8,60000,72000")
            short = run("--frames", "71000")
            self.assertNotEqual(short.returncode, 0)
            self.assertEqual(short.stdout, "")
