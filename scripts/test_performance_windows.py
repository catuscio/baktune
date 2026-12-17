"""Use the same song clock through inspection, listening and isolated export."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from band import rank
from note_window import note_window
from performance_analysis import markers, window_evidence
from review_plan import decode
from strings_export import export, prepare
from strings_review import review
from studio import audio_io
from timing_map import SongGrid


class PerformanceWindows(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.rate = 24000
        self.grid = SongGrid(
            ["1:120:4/4", "2:120:7/8", "3:90:3/4"], self.rate, 317, 150000
        )
        self.start = self.grid.sample(2)
        self.end = self.grid.sample(4)
        self.onsets = [self.grid.sample(2, 6.5) + 96, self.grid.sample(3, 2) - 144]
        self.x = np.zeros((150000, 2))
        for pos in self.onsets:
            self.x[pos] = [0.4, -0.4]
        self.ref = np.roll(self.x, -240, axis=0)

    def test_whole_song_and_window_agree_on_estimated_notes(self):
        for instrument in ("guitar", "bass"):
            events = markers(self.x, self.rate, 120, instrument, grid=self.grid)
            self.assertEqual(len(events), 2)
            evidence, rows = window_evidence(
                self.x[self.start : self.end],
                self.rate,
                120,
                instrument,
                grid=self.grid,
                start=self.start,
                reference=self.ref[self.start : self.end],
                label="Guide",
            )
            self.assertEqual(evidence["candidates"], [t - self.start for t in events])
            self.assertEqual([row[0] for row in rows], [2, 3])
            for note, row in zip(evidence["notes"], rows, strict=True):
                self.assertEqual(note["delta"], 10)
                # The player displays the grid offset to 0.001 ms.
                self.assertAlmostEqual(row[3] - row[5], note["delta"], places=3)
                absolute = self.start + note["sample"]
                self.assertAlmostEqual(
                    self.grid.nearby(absolute / self.rate)[1] + row[3] / 1000,
                    absolute / self.rate,
                    places=6,
                )

    def test_silence_sustain_and_triples(self):
        n = self.end - self.start
        offsets = [2000, 4000]
        for level in (0.0, 0.2):
            audio = np.full((n, 1), level)
            evidence, rows = window_evidence(
                audio,
                self.rate,
                120,
                "guitar",
                "strum",
                grid=self.grid,
                start=self.start,
                annotations={
                    "division": 12,
                    "marker_samples": offsets,
                    "expected_notes": 3,
                },
            )
            self.assertTrue(evidence["reviewed"])
            self.assertEqual(evidence["expected"], 3)
            self.assertFalse(evidence["pitch"])
            self.assertEqual([row[1] for row in rows], [4 / 3, 8 / 3])
            for note in evidence["notes"]:
                self.assertIsNone(note["release"])
                self.assertIsNone(note["gap_ms"])
                self.assertIsNone(note["delta"])
                self.assertEqual(note["grid_ms"], 0)

    def spec(self, instrument):
        target = self.root / "01.wav"
        reference = self.root / "02.wav"
        audio_io.write(target, self.x, self.rate, subtype="PCM_24")
        audio_io.write(reference, self.ref, self.rate, subtype="PCM_24")
        marks = [p - self.start for p in self.onsets]
        return {
            **self.grid.fields,
            "instrument": instrument,
            "song": "Meters",
            "storage": "example",
            "same_performance": True,
            "sections": [
                {
                    "target": str(target),
                    "backing": {"Guide": str(reference)},
                    "reference": "Guide",
                    "title": "Change",
                    "first": 2,
                    "last": 3,
                    "marker_samples": marks,
                    "reference_samples": [t - 240 for t in marks],
                    "ms": 12,
                }
            ],
        }

    def test_mapped_notes_and_dry_approval_use_one_clock(self):
        for instrument in ("bass", "guitar"):
            config = self.spec(instrument)
            manifest = self.root / f"{instrument}.json"
            manifest.write_text(json.dumps(config))
            studio = self.root / instrument
            prepare(manifest, studio)
            (report,) = json.loads((studio / "analysis.json").read_bytes())
            self.assertEqual(report["start"], self.start)
            self.assertEqual(report["frames"], self.end - self.start)
            self.assertEqual(
                [r[1:3] for r in note_window(report)["rows"]], [[4, 10], [-6, 10]]
            )
            self.assertEqual(
                [row["song_seconds"] for row in rank([report])],
                [round(t / self.rate, 4) for t in self.onsets],
            )
            info, _, digest = decode(studio / "01/data.js", "B")
            self.assertEqual(info["sourceStart"], self.start)
            self.assertEqual(info["beatMap"], self.grid.window(self.start, self.end)[2])
            self.assertEqual([r[:2] for r in info["localRows"]], [[2, 22], [3, 4]])
            header = (studio / "index.html").read_text().split("const project=", 1)[1]
            snapshot = {
                "project": json.JSONDecoder().raw_decode(header)[0]["storage"],
                "schema": 2,
                "mode": "review",
                "saved": {
                    "1": {
                        "approved": "B",
                        "flag": False,
                        "sha256": digest,
                        "drySha256": info["dryHashes"]["B"],
                    }
                },
            }
            decision = self.root / "snapshot.json"
            decision.write_text(json.dumps(snapshot))
            output = self.root / (instrument + "-export")
            export(manifest, studio, decision, output)
            actual, _ = audio_io.read(output / f"{instrument}-01.wav", dtype="int32")
            original, _ = audio_io.read(config["sections"][0]["target"], dtype="int32")
            expected = original.copy()
            expected[self.start : self.end] = np.roll(
                original[self.start : self.end], 288, axis=0
            )
            np.testing.assert_array_equal(actual, expected)

    def test_reject_inconsistent_map_or_positions(self):
        with self.assertRaises(ValueError):
            self.grid.nearby(1, 0)
        for i, change in enumerate(
            [
                {"source_first": 2},
                {"first": False},
                {"division": 11},
                {"marker_samples": [100, 100]},
                {"marker_samples": [self.end - self.start]},
            ]
        ):
            spec = self.spec("guitar")
            spec["sections"][0].update(change)
            with self.assertRaises(ValueError):
                review(spec, self.root / str(i), "guitar", True)
