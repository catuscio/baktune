import unittest
from unittest.mock import patch

import numpy as np
from scipy.signal import butter, sosfilt

from fill_audit import _attack_levels, match, peaks, sequences
from patterns import describe
from seam_audit import runs


class Test(unittest.TestCase):
    def test_streamed_filter_matches_whole_stereo_take(self):
        band = (75, 2500)
        for rate in (22050, 44100, 48000, 96000):
            data = np.random.default_rng(rate).normal(size=(rate + 19, 2)).astype("f")

            def read(_path, start, frames, dtype, data=data, rate=rate):
                return data[start : start + frames], rate

            for origin in (0, 13):
                hop = round(rate / 1000)
                whole = sosfilt(
                    butter(3, band, fs=rate, btype="bandpass", output="sos"),
                    data[origin:, 1],
                )
                signal = whole[(-origin) % hop :]
                expected = np.sqrt(
                    np.mean(
                        signal[: len(signal) // hop * hop].reshape(-1, hop) ** 2, axis=1
                    )
                )
                with patch("fill_audit.audio_io.read", side_effect=read):
                    actual = _attack_levels(
                        None, band, rate, origin, len(whole), origin, 1, bins=7
                    )
                    np.testing.assert_array_equal(actual, expected)

    def test_excerpt_uses_song_bins(self):
        role = {"band": [1200, 8000]}
        for rate in (44100, 48000, 96000):
            x = np.zeros(rate)
            x[rate // 2 : rate // 2 + 400] = np.random.default_rng(8).normal(size=400)
            with patch("fill_audit.audio_io.read", return_value=(x, rate)):
                full, ref = peaks(None, role, rate, 0, len(x))
            self.assertTrue(full)
            for start in (1, 16, 79, rate // 4):
                with patch("fill_audit.audio_io.read", return_value=(x[start:], rate)):
                    clip, _ = peaks(
                        None, role, rate, 0, len(x) - start, ref, song_start=start
                    )
                self.assertEqual(len(clip), len(full))
                for (a, u), (b, v) in zip(full, clip, strict=True):
                    self.assertAlmostEqual(a, b + start * 1000 / rate, delta=0.0011)
                    self.assertEqual(u, v)

    def test_missing_extra(self):
        p, z = match([(0, 1), (90, 1), (180, 1)], [(0, 1), (181, 1), (190, 1)], [])
        self.assertIsNone(p[1][1])
        self.assertEqual(z, [(190, 1)])

    def test_previous_fill(self):
        for gap, late in [(117, 160), (103, 140)]:
            self.assertEqual(
                len(
                    sequences([[0, 0, "T"], [gap, late, "F"]], {"bpm": 72})[
                        "interval_flags"
                    ]
                ),
                1,
            )

    def test_sizes(self):
        for n in [3, 4, 5, 6, 7, 9, 11, 17, 32]:
            s = sequences(
                [[100 * i, 100 * i + 30, str(i % 5)] for i in range(n)], {"bpm": 96}
            )
            self.assertEqual(len(s["events"]), n)
            self.assertEqual(len(s["runs"]), 1)
            self.assertFalse(s["interval_flags"])

    def test_tempo_triplet_flam(self):
        r = {
            "bpm": 100,
            "tempo_ms": [[0, 100], [300, 200]],
            "motifs": [
                {
                    "name": "test",
                    "lanes": ["tom", "*", "floor"],
                    "beats": [1 / 6, 1 / 6],
                }
            ],
        }
        v = sequences(
            [
                [t, t, k]
                for t, k in [
                    (0, "tom"),
                    (5, "kick"),
                    (100, "snare"),
                    (200, "floor"),
                    (300, "tom"),
                    (350, "tom"),
                    (375, "snare"),
                ]
            ],
            r,
        )
        d = describe(v["events"], v["runs"], r)[0]
        self.assertIn(["test", 0], d["tags"])
        self.assertEqual([i[0] for i in d["steps"]], ["16T"] * 4 + ["close"])

    def test_clipping(self):
        self.assertEqual(runs(np.array([-1.0, -1.0, 0.0, 1.0])), [[0, 2], [3, 1]])


if __name__ == "__main__":
    unittest.main()
