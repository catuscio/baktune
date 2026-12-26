"""Keep input PCM immutable and preserve reductions across scratch blocks."""

import unittest

import numpy as np

from core.events import detect_interval, rms_blocks


class StringFFT(unittest.TestCase):
    def test_stereo_views_and_partial_last_frame(self):
        rng = np.random.default_rng(742311)
        for rate in (44100, 96000):
            data = 0.001 * rng.normal(size=(rate + 41, 4))
            x = data[:, ::2]
            for start in (100, 359, 705, 920):
                i = round(start * rate / 1000)
                x[i : i + rate // 25] *= (300, 120)
            original = x.copy()
            step = round(rate * 0.005)
            for view in (x, np.asfortranarray(x), original.copy()):
                view.flags.writeable = False
                blocks = view[: len(view) // step * step].reshape(-1, step, 2)
                expected = np.sqrt(np.mean(blocks**2, axis=(1, 2)))
                np.testing.assert_array_equal(rms_blocks(view, rate), expected)
                for style in ("finger", "strum", "picked"):

                    def markers(y, rate=rate, style=style):
                        return detect_interval(
                            y,
                            rate,
                            0.15,
                            style,
                            instrument="bass" if style == "finger" else "guitar",
                        )

                    reference = markers(original)
                    self.assertGreaterEqual(len(reference), 2)
                    self.assertEqual(markers(view), reference)
            np.testing.assert_array_equal(x, original)
