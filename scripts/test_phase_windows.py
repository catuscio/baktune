import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from core.audio import render
from dry_report import report
from phase_windows import measure, source_arms, summarize
from studio import audio_io


def fixture(rate):
    # A 6.25 ms move is a half cycle at 80 Hz and one cycle at 160 Hz.
    # The common component fades out at the join, leaving opposite signals.
    t = np.arange(rate) / rate
    common = 0.30 * np.sin(2 * np.pi * 80 * t)
    side = 0.14 * np.sin(2 * np.pi * 160 * t)
    samples = np.column_stack((common + side, common - side))
    edits = [
        [round(rate * pos), round(rate * shift), round(rate * 0.12), "linear_sum"]
        for pos, shift in ((0.25, 0.00625), (0.65, 0))
    ]
    return samples, edits


def inspect(x, z, edits, rate):
    def read(start, end):
        return x[start:end], z[start:end]

    return summarize(measure(rate, edits, read, len(x), x.shape[1]), x.shape[1])


class PairTests(unittest.TestCase):
    def test_actual_linked_fade_can_reduce_summation(self):
        for rate in (32000, 44100, 48000, 96000):
            x, edits = fixture(rate)
            v = inspect(x, render(x, edits), edits, rate)
            warnings = v["warnings"]
            self.assertEqual({w["frame"] for w in warnings}, {e[0] for e in edits})
            self.assertTrue(all(w["pair"] == [0, 1] for w in warnings))
            self.assertTrue(
                all(
                    w["window_ms"] == 60 and w["band_hz"] == [130, 350]
                    for w in warnings
                )
            )
            self.assertEqual(v["measured"] + v["weak"], 12)

    def test_existing_polarity_gain_and_silence(self):
        rate = 48000
        x, _ = fixture(rate)
        edits = [[12000, 0, 600]]
        for signal in (x, x * [1, -1], np.zeros_like(x)):
            self.assertFalse(inspect(signal, signal * 0.4, edits, rate)["warnings"])
        self.assertEqual(inspect(x, x * 0, edits, rate)["weak"], 6)
        self.assertEqual(inspect(x, x, [[120, 0, 20]], rate)["incomplete"], [120])

    def test_mapping_keeps_adjacent_edits(self):
        table = np.array([[0, 0, 2], [30, 3, 3], [33, -1, 3], [40, 0, 3]])
        a, b, f = source_arms(table, np.array([29, 31, 32, 34, 37, 41, 44]))
        np.testing.assert_array_equal(a, [29, 31, 29, 31, 38, 42, 44])
        np.testing.assert_array_equal(b, [29, 28, 29, 35, 38, 41, 44])
        np.testing.assert_allclose(f[:, 0], [1, 0.5, 1, 0.5, 1, 0.5, 1])

    def test_pcm24_file_origin_and_opt_in(self):
        rate = 48000
        x, edits = fixture(rate)
        x = np.rint(x * 2**23) / 2**23
        z = render(x, edits)
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            pairs = []
            for mic in range(2):
                a, b = f"a{mic}.wav", f"b{mic}.wav"
                audio_io.write(
                    p / a, np.pad(x[:, mic], (12345, 0)), rate, subtype="PCM_24"
                )
                audio_io.write(p / b, z[:, mic], rate, subtype="PCM_24")
                pairs.append([a, b])
            path = p / "group.json"
            path.write_text(
                json.dumps(
                    {
                        "start": 12345,
                        "frames": rate,
                        "edits": edits,
                        "rate": rate,
                        "pairs": pairs,
                        "groups": {"tom": [0], "oh": [1], "close": [0]},
                    }
                )
            )
            rules = {"bpm": 120, "lanes": {}}
            default = report(path, rules)
            self.assertNotIn("phase_windows", default)
            self.assertNotIn("decay_context", default)
            self.assertEqual(default["status"], "map_verified")
            extended = report(path, rules, phase_windows=True)
            self.assertEqual(extended["status"], "review")
            self.assertEqual(extended["pcm"], default["pcm"])
            pcm = np.column_stack([audio_io.read(p / name)[0] for _, name in pairs])
            self.assertEqual(
                extended["phase_windows"],
                inspect(x, pcm, edits, rate),
            )
            combined = report(path, rules, phase_windows=True, decay_context=True)
            decay = combined.pop("decay_context")
            self.assertEqual(combined, extended)
            self.assertTrue(decay["warnings"])
            self.assertEqual(decay["worst"]["tom"]["mic"], 0)
            self.assertEqual(
                report(path, rules, decay_context=True)["status"], "review"
            )
