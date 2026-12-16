"""End-to-end meter changes, fractional beat edits and pickup offsets."""

import contextlib
import csv
import io
import json
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import test_audio_compat as audio
from analyze import analyze
from delivery import build
from final_player import final_player
from project_link import validate
from projects import dispatch
from review_plan import decode
from song_review import _config
from test_delivery import decisions
from timing_map import SongGrid, timing_map

CHANGES = ["1:120:4/4", "2:120:7/8", "3:60:3/4"]
RATE = 48000
OFFSET = 512
TARGET = 96512 + round(5.5 * 12000)
SECOND = 180512 + 48000
FRAMES = 324512


class TempoReview(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (self.root / "raw").mkdir()
        for mic in range(2):
            audio.write_wav(
                self.root / "raw" / f"{mic}.wav",
                RATE,
                audio.pulse_pair(FRAMES, TARGET, SECOND, mic),
            )
        self.request = {
            **audio.AudioCompatibility().request(self.root, 120),
            "tempoChanges": CHANGES,
            "downbeatFrame": OFFSET,
        }
        self.rows = [
            {"first": 1, "last": 2, "bar": 2, "beat": 6.5, "ms": 12},
            {"first": 3, "last": 3, "bar": 3, "beat": 1, "ms": -19},
        ]

    def test_mapped_prepare_and_delivery(self):
        state = dispatch(self.request)
        project = {"project": self.request["project"]}
        self.assertEqual(
            dispatch({**project, "action": "open"})["tempoChanges"], CHANGES
        )
        view = dispatch(
            {
                **project,
                "action": "song_prepare",
                "revision": state["revision"],
                "sections": self.rows,
            }
        )
        self.assertEqual(view["tempoChanges"], CHANGES)
        self.assertEqual(view, dispatch({**project, "action": "song_open"}))
        data = dispatch(
            {**project, "action": "song_data", "section": 2, "review": view["review"]}
        )
        self.assertEqual(data["info"]["sourceStart"], 96512)
        self.assertEqual(data["info"]["beatMap"][7], [84000, 132000, 3, 1, 60, "3/4"])
        cfg = _config(state, {"sections": self.rows})
        cfg.update(project=state["id"], sections=self.rows)
        path = self.root / "input.json"
        path.write_text(json.dumps(cfg))
        review = self.root / "review"
        audio.AudioCompatibility().cli(self.root, "prepare", path, review)
        decisions(review, ("B", "A"))
        out = self.root / "out"
        build(review / "plan.json", review / "snapshot.json", out)
        for mic, row in enumerate(cfg["sources"]):
            with wave.open(str(out / "Drums" / row["name"]), "rb") as stream:
                self.assertTrue(
                    stream.readframes(FRAMES)
                    == audio.pulse_pair(FRAMES, TARGET, SECOND, mic, 576)
                )
        final = self.root / "final"
        final_player(review / "plan.json", out, final)
        self.assertEqual(
            decode(final / "02/data.js", "B")[0]["beatMap"], data["info"]["beatMap"]
        )

    def test_analysis_uses_denominator_and_offset(self):
        config = self.root / "screen.json"
        config.write_text(
            json.dumps(
                {
                    **self.request,
                    "tracks": {"kick": [str(self.root / "raw" / "0.wav")]},
                    "downbeat_sec": 0,
                }
            )
        )
        with (
            patch(
                "analyze.events",
                return_value=[(0, 1), (TARGET / RATE + 0.004, 1), (SECOND / RATE, 1)],
            ),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            analyze(config, self.root / "report")
        with (self.root / "report/hits.csv").open(encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(
            [(r["bar"], r["beat"], r["sub"], r["vs_grid_ms"]) for r in rows],
            [("2", "6", "&", "4.0"), ("3", "2", "1", "0.0")],
        )

    def test_first_slot_uses_the_local_meter_without_moving_the_downbeat(self):
        offset = 24000
        for bpm, meter, radius in [
            (120, "4/4", 3000),
            (120, "7/8", 1500),
            (400, "3/4", 900),
            (133, "5/8", 1353),
        ]:
            with self.subTest(meter=meter, bpm=bpm):
                changes = [f"1:{bpm}:{meter}", "2:80:4/4"]
                grid = SongGrid(changes, RATE, offset, FRAMES)
                config = self.root / "screen.json"
                config.write_text(
                    json.dumps(
                        {
                            **grid.fields,
                            "tracks": {"kick": ["raw/0.wav"], "lead": ["raw/1.wav"]},
                            "downbeat_sec": 0,
                        }
                    )
                )
                with self.assertRaises(ValueError):
                    grid.locate(offset - 1)
                with self.assertRaises(ValueError):
                    grid.window(offset - 1, grid.sample(2))
                # The nearer strike belongs to beat one. The preceding pickup
                # is just one sample beyond the midpoint for this meter.
                near = (offset - radius) / RATE
                pickup = (offset - radius - 1) / RATE
                at = grid.sample(2) / RATE
                ref = (offset - radius // 2) / RATE
                out = self.root / f"report-{bpm}-{radius}"
                with (
                    patch(
                        "analyze.events",
                        side_effect=[[(pickup, 1), (near, 1), (at, 1)], [(ref, 1)]],
                    ),
                    contextlib.redirect_stdout(io.StringIO()),
                ):
                    analyze(config, out)
                with (out / "hits.csv").open(encoding="utf-8-sig") as stream:
                    first, changed = csv.DictReader(stream)
                self.assertEqual(
                    [first[k] for k in ("bar", "beat", "sub", "lead")],
                    ["1", "1", "1", "lead1"],
                )
                self.assertEqual(float(first["seconds"]), round(near, 4))
                self.assertAlmostEqual(
                    float(first["vs_grid_ms"]), -radius / 48, delta=0.051
                )
                self.assertAlmostEqual(
                    float(first["vs_lead_ms"]), (near - ref) * 1000, delta=0.051
                )
                self.assertEqual((changed["bar"], changed["beat"]), ("2", "1"))

    def test_different_map_restarts_decisions(self):
        state = dispatch(self.request)
        req = {
            "project": state["project"],
            "action": "song_prepare",
            "revision": state["revision"],
            "sections": self.rows,
        }
        view = dispatch(req)
        new = dispatch(
            {
                **req,
                "revision": view["projectRevision"],
                "tempoChanges": [*CHANGES[:2], "3:80:3/4"],
            }
        )
        self.assertNotEqual(view["review"], new["review"])
        self.assertEqual(new["pending"], [1, 2])

    def test_invalid_maps_and_meter_bounds(self):
        for changes in [[], ["1:120:4/4", "6:120:6/8"], ["1:120:3/5"]]:
            with self.assertRaises(ValueError):
                dispatch({**self.request, "tempoChanges": changes})
        self.assertEqual(validate(self.rows, CHANGES), self.rows)
        with self.assertRaises(ValueError):
            validate(self.rows)
        state = dispatch(self.request)
        for row in [
            {**self.rows[0], "beat": 8},
            {**self.rows[1], "beat": 4},
            {**self.rows[1], "last": 4},
        ]:
            with self.assertRaises(ValueError):
                _config(state, {"sections": [row]})

    def test_precise_grid(self):
        changes = ["1:177:5/8", "31:113.25:7/8", "73:139.814:3/4"]
        grid = SongGrid(changes, 44100, 31, 99999999)
        for bar, beat, _, _, start, end in timing_map(112, 44100, changes, offset=31):
            self.assertEqual(grid.sample(bar, beat), start)
            self.assertEqual(grid.locate(start), bar)
            self.assertEqual(grid.locate(end - 1), bar)
            self.assertEqual(grid.nearby(start / 44100)[0], (bar, 4 * (beat - 1)))
