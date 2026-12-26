"""Synthetic protocol checks. No playback, engine, real answers or network."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import listening as study


class Study(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.session = self.home / "study"
        self.desk = self.session / "desk"
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(patch.dict(study.STIMULI))
        self.paths = []
        for arm, build in enumerate([study.BASE, study.FINAL]):
            root = self.home / str(arm)
            root.mkdir()
            self.paths.append(root)
            cases = []
            for i in range(24):
                files = {}
                for letter in "RY":
                    label = arm if letter == "Y" and i != 12 else 0
                    data = study.encode([i, label, letter])
                    files[letter] = study.digest(data)
                    (root / f"{i}-{letter}.wav").write_bytes(data)
                cases.append(
                    {
                        "files": files,
                        "spec": [i],
                        "source": str(i),
                        "status": "REVIEW" if arm and i == 2 else "PASS",
                        "warnings": [],
                    }
                )
            study.STIMULI[build] = study.digest(study.encode(cases))
            study.save(
                root / "render.jsonl",
                {
                    "build": build,
                    "protocol": study.protocol(),
                    "fixture": study.FIXTURE,
                    "cases": cases,
                },
            )
        study.pack(*self.paths, self.session)

    def test_hash_observer_without_answers(self):
        study.audit(self.session)
        self.assertFalse((self.desk / "answers.jsonl").exists())
        key = study.load(self.session / "private.jsonl")
        self.assertEqual(key["excluded"], {"2": "non-pass", "12": "identical"})
        plan, _ = study.verify(self.session)
        self.assertEqual(len(plan), 22)
        for n, (i, arm, x) in enumerate(plan):
            selected = (self.desk / f"{n:02d}-{arm}.wav").read_bytes()
            self.assertEqual(selected, (self.paths[1] / f"{i}-Y.wav").read_bytes())
            self.assertEqual(
                (self.desk / f"{n:02d}-X.wav").read_bytes(),
                (self.desk / f"{n:02d}-{x}.wav").read_bytes(),
            )

    def test_reproducible_and_independent(self):
        plan = study.schedule(range(100), "fixed")
        self.assertEqual(plan, study.schedule(reversed(range(100)), "fixed"))
        self.assertEqual(
            {(a, x) for _, a, x in plan},
            {("A", "A"), ("A", "B"), ("B", "A"), ("B", "B")},
        )

    def test_changed_wav(self):
        (self.desk / "00-X.wav").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "stimulus"):
            study.verify(self.session)

    def test_swapped_key(self):
        other = self.home / "other"
        study.pack(*self.paths, other)
        (other / "private.jsonl").replace(self.session / "private.jsonl")
        with self.assertRaisesRegex(ValueError, "commitment"):
            study.verify(self.session)

    def test_ineligible_manifest(self):
        path = self.paths[0] / "render.jsonl"
        data = study.load(path)
        data["cases"][0]["source"] = "altered"
        path.write_bytes(study.encode(data))
        with self.assertRaisesRegex(ValueError, "stimulus"):
            study.pack(*self.paths, self.home / "other")

    def test_preference_locked_before_x_and_single_attempt(self):
        # Premature choices and hearing X before preference must be impossible.
        inputs = ["1", "X", "A", "1", "B", "0", "1", "X", "2"] * 22
        with (
            patch("builtins.input", side_effect=inputs),
            patch("subprocess.run") as play,
        ):
            study.listen(self.desk)
            self.assertEqual(play.call_count, 66)
            with self.assertRaises(FileExistsError):
                study.listen(self.desk)
        rows = [
            json.loads(row)
            for row in (self.desk / "answers.jsonl").read_bytes().splitlines()
        ]
        plan, commit = study.verify(self.session)
        result = study.stats(plan, commit, rows)
        self.assertEqual((result["ties"], result["preference_holm"]), (22, 1))
        for bad in (
            rows[:-1],
            rows * 2,
            rows[2:] + rows[:2],
            [{**rows[0], "pref": "3"}, *rows[1:]],
        ):
            with self.assertRaises(ValueError):
                study.stats(plan, commit, bad)
        with self.assertRaises(ValueError):
            study.stats(plan, "wrong", rows)

    def test_exact_tests_include_misses_and_exclude_ties(self):
        plan = [(i, "A", "B") for i in range(10)]
        rows = []
        for i in range(10):
            rows.extend(
                [
                    {"index": i, "commit": "s", "pref": "0" if i == 9 else "1"},
                    {"index": i, "guess": "1" if i == 0 else "2"},
                ]
            )
        result = study.stats(plan, "s", rows)
        self.assertEqual(
            (result["new"], result["old"], result["ties"], result["abx_correct"]),
            (9, 0, 1, 9),
        )
        self.assertAlmostEqual(result["abx_holm"], 11 / 1024)
        self.assertAlmostEqual(result["preference_holm"], 4 / 512)
