"""Source identity and explicit choices survive unfamiliar recording layouts."""

import contextlib
import csv
import io
import json
import tempfile
import unicodedata
import unittest
from itertools import permutations, product
from pathlib import Path

import numpy as np

from analyze import analyze
from core.tracks import BACKING, channel_groups, monitor_matrix, suggest_role
from projects import _analysis_tracks, scan
from studio import audio_io


class TrackLayout(unittest.TestCase):
    def test_layout_model_bounds(self):
        cases = 0
        for roles, widths, order, mask in product(
            product(("kick", "other"), repeat=3),
            product((1, 2), repeat=3),
            permutations(range(3)),
            range(1, 8),
        ):
            tracks = [
                {
                    "id": str(i),
                    "role": roles[i],
                    "channels": widths[i],
                    "path": str(i),
                    "sha256": str(i),
                }
                for i in range(3)
            ]
            chosen = [i for i in order if mask & (1 << i)]
            state = {
                "tracks": tracks,
                "microphones": [str(i) for i in chosen],
                "reference": None,
            }
            sources, _ = _analysis_tracks(state)
            groups = channel_groups(tracks[i] for i in chosen)
            layout = monitor_matrix([widths[i] for i in chosen])
            actual = {}
            for role, ids in sources.items():
                cols = iter(groups[role])
                for key in ids:
                    for side in range(widths[int(key)]):
                        actual[next(cols)] = (int(key), side)
                self.assertIsNone(next(cols, None))
            expected = [(i, k) for i in chosen for k in range(widths[i])]
            self.assertEqual(actual, dict(enumerate(expected)))
            self.assertEqual(len(layout), len(expected))
            cases += 1
        self.assertEqual(cases, 2688)

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.rate = 44100
        self.tone = np.sin(2 * np.pi * np.arange(self.rate) * 80 / self.rate) * 0.15

    def make(self, name, samples=None):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        audio_io.write(
            path, self.tone if samples is None else samples, self.rate, subtype="PCM_24"
        )
        return str(path)

    def screen(self, tracks, cache=None):
        config = self.root / "input.json"
        config.write_text(json.dumps({"tracks": tracks, "bpm": 120, "downbeat_sec": 0}))
        out = self.root / f"report-{len(list(self.root.glob('report-*')))}"

        def found(_file, role, _stamp):
            return [(0.50 if role in BACKING else 0.54, 1)]

        with contextlib.redirect_stdout(io.StringIO()):
            analyze(config, out, cache=cache or found)
        with (out / "hits.csv").open(encoding="utf-8-sig") as stream:
            return json.loads((out / "summary.json").read_text()), list(
                csv.DictReader(stream)
            )

    def test_filename_hints_can_abstain(self):
        for stem, role in {
            "BASS DRUM 02": "kick",
            "Snare Bottom": "bottom",
            "SNR_T": "snare",
            "SNR_B": "bottom",
            "SNR": "snare",
            "SnrB": "bottom",
            "snare_b": "bottom",
            "Tom B": "tom",
            "Ride": "ride",
            "라이드": "ride",
            "ride guitar": "other",
            "KICK_IN": "kick",
            "KICK_OUT": "kick",
            "Lead Vox": "vocal",
            "Room L": "room",
            "OH-R": "oh",
            "01 Guitar": "guitar",
            "03 리듬 기타": "rhythm",
            "베이스": "bass",
            "1699_β": "other",
            "Kick Snare": "other",
            "🎹": "other",
            "GTR & vox": "other",
            "roommate": "other",
            "brass": "other",
        }.items():
            self.assertEqual(suggest_role(unicodedata.normalize("NFD", stem)), role)

    def test_duplicate_names_are_independent_but_file_aliases_are_rejected(self):
        primary = self.make("01/0001.wav")
        second = self.make("악기/0001.wav", -self.tone)
        rows = scan(self.root)["tracks"]
        self.assertEqual(len({r["id"] for r in rows}), 2)
        self.assertEqual({r["role"] for r in rows}, {"other"})
        summary, _ = self.screen({"kick": [second, primary]})
        self.assertGreater(summary["polarity"][0][4], 20)
        copy = self.root / "alias.wav"
        copy.hardlink_to(primary)
        with self.assertRaisesRegex(ValueError, "Duplicate input"):
            self.screen({"kick": [primary], "backing": [str(copy)]})

    def test_repeated_sources_give_one_vote_per_slot(self):
        tracks = {
            k: [self.make(f"{k}/{i}.wav") for i in range(n)]
            for k, n in {
                "kick": 2,
                "snare": 2,
                "bottom": 2,
                "oh": 1,
                "room": 2,
                "rhythm": 1,
                "lead": 1,
                "bass": 2,
                "vocal": 2,
                "guitar": 2,
                "backing": 1,
            }.items()
        }
        summary, hits = self.screen(tracks)
        self.assertEqual(len(summary["sources"]), sum(map(len, tracks.values())))
        self.assertEqual(
            {h["source"] for h in hits}, {"kick1", "kick2", "snare1", "snare2"}
        )
        self.assertEqual(summary["listen_bars"], [[1, 1]])
        for name in ("guitar", "vocal", "backing"):
            self.assertEqual({h[f"vs_{name}_ms"] for h in hits}, {"40.0"})
        pairs = {tuple(row[:2]) for row in summary["polarity"] if row[3]}
        self.assertEqual(len(pairs), 18)
        self.assertTrue(
            {
                ("kick1", "kick2"),
                ("kick2", "oh1"),
                ("snare2", "room2"),
                ("snare2", "bottom2"),
            }
            <= pairs
        )

    def test_reorder_cannot_hide_a_polarity_warning(self):
        a = self.make("hi.wav")
        b = self.make("низ.wav", -self.tone)

        def one(path, _role, _stamp):
            return [(0.50, 1)] if path.name == "hi.wav" else []

        for files in ([a, b], [b, a]):
            summary, _ = self.screen({"kick": files}, one)
            self.assertEqual(summary["polarity"][0][3::2], [1, 1])

    def test_unnamed_single_and_ambient_only_are_screenable(self):
        track = self.make("사람 이름 🎸.wav")
        for role in ("oh", "room", "bottom", "drum", "tom"):
            summary, hits = self.screen({role: [track]})
            self.assertEqual([h["source"] for h in hits], [role + "1"])
            self.assertEqual(summary["polarity"], [])
            self.assertEqual(list(hits[0])[-1], "flags")

    def test_edit_membership_and_timing_guide_are_independent(self):
        tracks = [
            {"role": role, "path": str(i), "id": i, "sha256": str(i)}
            for i, role in enumerate(
                (
                    "kick",
                    "kick",
                    "kick",
                    "other",
                    "vocal",
                    "vocal",
                    "bass",
                    "bass",
                    "other",
                    "room",
                )
            )
        ]
        state = {"tracks": tracks, "microphones": [2, 0, 3, 9], "reference": 5}
        groups, signatures = _analysis_tracks(state)
        self.assertEqual(
            groups,
            {
                "kick": ["2", "0"],
                "drum": ["3"],
                "vocal": ["5"],
                "bass": ["6", "7"],
                "room": ["9"],
            },
        )
        self.assertEqual(groups, signatures)
        state["reference"] = 6
        groups, _ = _analysis_tracks(state)
        self.assertNotIn("vocal", groups)
        self.assertEqual(groups["bass"], ["6"])
