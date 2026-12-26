"""Regression fixtures for short cancellations and signed dry reconstruction."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from delivery import build, render_performance, selection
from dry_report import report
from performance_quality import check_joins, verify_move
from phase_windows import _fade_center, measure, summarize
from prepare import prepare
from review_plan import decode
from studio import audio_io
from test_delivery import decisions


def short_join(rate=48000, sign=1):
    # Moving by a half cycle cancels the common tone in the mono mix.
    # A different full-cycle side tone keeps each individual mic active.
    delay = round(0.005 * rate)
    angle = np.pi * np.arange(rate) / delay
    center = (
        0.23 * np.sin(9 * angle)
        + 0.04 * np.sin(2 * angle + 0.3)
        + 0.02 * np.sin(60 * angle)
    )
    side = 0.23 * np.sin(16 * angle + 0.52)
    x = np.column_stack((center + side, center - side))
    x[rate // 2, 0] += 0.3
    edits = [
        [round(rate * t), shift, round(0.025 * rate), "linear_sum"]
        for t, shift in ((0.25, sign * delay), (0.70, 0))
    ]
    return x, edits


class ShortPhase(unittest.TestCase):
    def test_middle_loss_relative_to_both_handles(self):
        for rate in (22050, 44100, 48000, 96000, 192000):
            for sign in (-1, 1):
                with self.subTest(rate=rate, sign=sign):
                    x, edits = short_join(rate, sign)
                    z = render_performance(x, edits)
                    j, d, n, _ = edits[0]
                    left, right = j + n // 4, j + n - n // 4
                    heard = np.mean(z[left:right].sum(axis=1) ** 2)
                    for offset in (0, d):
                        dry = x[left - offset : right - offset]
                        self.assertLess(heard, 0.25 * np.mean(dry.sum(axis=1) ** 2))
                        self.assertTrue(
                            np.all(
                                np.mean(z[left:right] ** 2, axis=0)
                                > 0.25 * np.mean(dry**2, axis=0)
                            )
                        )
                    result = check_joins(
                        x, z, edits, rate, 120, np.array([rate // 2]), {}, "drums"
                    )
                    self.assertEqual(result["integrity"], "PASS")
                    self.assertEqual(result["warnings"], ["phase"])
                    self.assertEqual(result["phase"]["worst"]["pair"], [0, 1])
                    self.assertLess(result["phase"]["worst"]["window_ms"], 13)
                    self.assertEqual(result["phase"]["worst"]["band_hz"], [0, rate / 2])

    def test_weak_or_opposed_sources_preserve_existing_evidence(self):
        x, edits = short_join()
        for y in (x * 1e-5, np.column_stack((x[:, 0], -x[:, 0]))):
            z = render_performance(y, edits)
            result = check_joins(
                y, z, edits, 48000, 120, np.array([24000]), {}, "drums"
            )
            self.assertNotIn("phase", result["warnings"])
            self.assertEqual(result["phase"]["status"], "UNKNOWN")

        def read(a, b):
            return x[a:b], render_performance(x, edits)[a:b]

        rows = measure(48000, edits, read, len(x), 2, bands=[(45, 180)])
        self.assertEqual(summarize(rows, 2)["warnings"], [])

    def test_one_quiet_handle_or_a_common_gain_change_is_insufficient(self):
        dry = np.tile([[0.2, 0.2], [-0.2, -0.2]], (240, 1))
        anti = np.tile([[0.2, -0.2], [-0.2, 0.2]], (240, 1))
        heard = anti + 0.2 * dry

        def warnings(a, b, y):
            row = _fade_center(a, b, y, 48000, np.triu_indices(2, 1))
            return summarize([(1000, [row])], 2)["warnings"]

        self.assertTrue(warnings(dry, dry, heard))
        self.assertFalse(warnings(dry, 0.25 * dry, heard))
        self.assertFalse(warnings(0.25 * dry, dry, heard))
        self.assertFalse(warnings(dry, dry, 0.2 * dry))
        self.assertFalse(warnings(dry, dry, 1.4 * dry))

    def test_parallel_and_serial_agree_on_last_pair(self):
        x, edits = short_join()
        # Block the cue from working only on the first two channels.
        y = np.column_stack((np.zeros((len(x), 10)), x))
        z = render_performance(y, edits)

        def inspect(workers):
            with patch("performance_quality.os.cpu_count", return_value=workers):
                return check_joins(
                    y, z, edits, 48000, 120, np.array([24000]), {}, "drums"
                )

        data = inspect(1)
        self.assertEqual(data["phase"]["worst"]["pair"], [10, 11])
        self.assertEqual(data, inspect(8))

    def test_rerender_checks_quiet_fade_and_single_unmixed_bit(self):
        x, edits = short_join()
        x[:, 1] *= 1e-7
        z = render_performance(x, edits)
        j, _, n, _ = edits[0]
        verify_move(x, z, edits)
        altered = z.copy()
        altered[j + n // 2, 1] += 1e-15
        with self.assertRaisesRegex(ValueError, "crossfade"):
            verify_move(x, altered, edits)
        z[24000, 1] = np.nextafter(z[24000, 1], 1.0)
        with self.assertRaisesRegex(ValueError, "outside"):
            verify_move(x, z, edits)

    def test_synthetic_player_choice_delivery_and_dry_inspection(self):
        x, edits = short_join()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audio_io.write(root / "pair.wav", x, 48000, subtype="PCM_24")
            plan = {
                "project": "render-audit",
                "aligned": True,
                "song": "Test",
                "bpm": 240,
                "sources": [{"file": "pair.wav", "name": "pair.wav"}],
                "matrix": [[0.5], [0.5]],
                "sections": {
                    "1": {"start": 0, "end": len(x), "versions": {"A": [], "B": edits}}
                },
            }
            config = root / "test.json"
            config.write_text(json.dumps(plan))
            dest = root / "review"
            prepare(config, dest, synthetic=True)
            meta, _, _ = decode(dest / "studio/01/data.js", "B")
            self.assertIn("phase", meta["alternatives"]["B"]["warnings"])
            self.assertEqual(meta["quality"]["B"]["phase"]["status"], "REVIEW")
            # Synthetic saved-choice fixture only. Verify both original and edit.
            decisions(dest, ("A",))
            spec, _, _, choices = selection(dest / "plan.json", dest / "snapshot.json")
            self.assertEqual(spec["edits"], [])
            self.assertEqual(choices["1"]["quality"]["status"], "N/A")
            decisions(dest, ("B",))
            result = build(dest / "plan.json", dest / "snapshot.json", root / "out")
            self.assertIn("phase", result["choices"]["1"]["quality"]["warnings"])
            audit = report(
                root / "out/Drums/group.json",
                {"bpm": 240, "lanes": {}},
                phase_windows=True,
            )
            self.assertTrue(audit["pcm"]["map_match"])
            self.assertEqual(audit["phase_windows"]["warnings"][0]["pair"], [0, 1])
