"""Guard against collateral edits hidden between two safe fades."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from delivery import render_performance
from prepare import guard_attacks, prepare
from studio import audio_io


class NeighborSafety(unittest.TestCase):
    def test_song_guards_project_onto_the_actual_section_for_every_retry(self):
        rate = 24000
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        path = root / "kit.wav"
        pcm = np.zeros(6 * rate)
        target = 3 * rate
        pcm[target] = 0.65
        audio_io.write(path, pcm, rate, subtype="FLOAT")
        request = {
            "aligned": True,
            "project": "test",
            "song": "Test",
            "bpm": 120,
            "sources": [{"file": path.name, "name": path.name}],
            "matrix": [[1]],
            "sections": [
                {
                    "first": 2,
                    "last": 2,
                    "beat": 3,
                    "sample": target,
                    "variants": [{"ms": 8}],
                }
            ],
        }
        cfg = root / "config.json"
        cfg.write_text(json.dumps(request))
        start = 2 * rate
        end = 4 * rate
        other = target + round(0.04 * rate)
        quality = {}

        def trial(x, edits, sr, hits, instrument, at, **kwargs):
            self.assertEqual(at, rate)
            self.assertIn(other - start, hits)
            self.assertIn(0, hits)
            self.assertTrue(all(0 <= sample < end - start for sample in hits))
            return (
                edits,
                render_performance(x, edits),
                {
                    "status": "PASS",
                    "warnings": [],
                    "intent": {"source": target, "destination": target + edits[0][1]},
                },
            )

        with patch("prepare.refine", side_effect=trial) as refine:
            prepare(
                cfg,
                root / "preview",
                automatic=True,
                quality_out=quality,
                preview_guards={start - 1, start, other, end},
            )
        self.assertEqual(refine.call_count, 3)
        self.assertEqual(quality["1"]["B"]["status"], "REVIEW")

    def test_source_intervals_and_arrival_radius(self):
        success = {"status": "PASS", "warnings": []}
        rate = 24000
        target = 24000
        radius = round(rate * 0.008)
        for d in (-240, 240):
            edits = [[21600, d, 600, "linear_sum"], [25800, 0, 600, "linear_sum"]]
            for sign in (-1, 1):
                cluster = [target, target + sign * radius]
                self.assertIs(
                    guard_attacks(success, edits, cluster, rate, target=target), success
                )
                hits = [target, target + sign * (radius + 1)]
                self.assertIs(guard_attacks(success, edits, hits, rate), success)
                self.assertEqual(
                    guard_attacks(success, edits, hits, rate, target=target)["status"],
                    "REVIEW",
                )
        self.assertEqual(success, {"status": "PASS", "warnings": []})

    def test_automatic_and_fallback_recheck_actual_mic_attacks(self):
        # All trial maps pass the local fade checks. The first capture has
        # the kick, the second has a distinct attack between the joins.
        rate = 24000
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        first = 3 * rate
        sources = [{"file": name, "name": name} for name in ("kick.wav", "snare.wav")]

        def trial(x, edits, rate, hits, instrument, target, **kwargs):
            self.assertEqual(target, rate)
            ms = edits[0][1]
            return (
                edits,
                render_performance(x, edits),
                {
                    "status": "PASS",
                    "warnings": [],
                    "intent": {"source": first, "destination": first + ms},
                },
            )

        for delta in (-0.04, 0.04):
            x = np.zeros((4 * rate, 2))
            x[first, 0] = 0.68
            x[first + round(delta * rate), 1] = -0.48
            for channel, source in enumerate(sources):
                audio_io.write(
                    root / source["file"], x[:, channel], rate, subtype="FLOAT"
                )
            for automatic in (True, False):
                ms = 8 if delta < 0 else -8
                section = {
                    "first": 2,
                    "last": 2,
                    "beat": 3,
                    "sample": first,
                    "ms": ms,
                    "variants": [{"ms": ms}],
                }
                cfg = {
                    "aligned": True,
                    "project": "test",
                    "bpm": 120,
                    "song": "Test",
                    "sources": sources,
                    "matrix": [[1, 0], [0, 1]],
                    "sections": [section],
                }
                path = root / "config.json"
                path.write_text(json.dumps(cfg))
                quality = {}
                with patch("prepare.refine", side_effect=trial) as refine:
                    prepare(
                        path,
                        root / f"review{ms}{automatic}",
                        quality_out=quality,
                        automatic=automatic,
                    )
                check = quality["1"]["B"]
                self.assertEqual(refine.call_count, 3 if automatic else 1)
                self.assertEqual(check["status"], "REVIEW" if automatic else "PASS")
                self.assertEqual(check["warnings"], ["spacing"] if automatic else [])
