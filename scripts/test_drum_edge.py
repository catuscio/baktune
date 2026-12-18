"""Synthetic checks for low-drum timestamps, isolated from peak selection."""

import unittest

import numpy as np
from scipy import signal

from core import drum_edge, envelope


class DrumEdge(unittest.TestCase):
    def test_bandlimited_soft_kick(self):
        for rate in (44100, 48000, 96000):
            with self.subTest(rate=rate):
                start = round(0.035 * rate)
                t = np.arange(rate // 10) / rate
                note = (
                    (1 - np.exp(-t / 0.012))
                    * np.sin(2 * np.pi * (63 * t + 0.6 * (1 - np.exp(-t / 0.01))))
                    * np.exp(-t / 0.092)
                )
                soft = signal.sosfilt(
                    signal.butter(2, 180, fs=rate, output="sos"), note
                )
                mono = np.pad(soft, (start, 0)).astype("f")
                centers = np.array([start + round(0.002 * rate)])
                raw, _ = envelope.renewals(mono, rate, centers)
                result = drum_edge.refine(mono, rate, "kick", raw, centers)
                self.assertLessEqual(abs(result[0] - start), 0.003 * rate)
                self.assertLessEqual(abs(result[0] - start), abs(raw[0] - start))
                for x in (-mono, mono * 0.01, np.column_stack([mono, -mono])):
                    x.setflags(write=False)
                    np.testing.assert_array_equal(
                        drum_edge.refine(x, rate, "kick", raw, centers), result
                    )

    def test_tom_contact_takes_precedence(self):
        rate = 48000
        x = np.zeros(rate, dtype="f")
        x[9600:9630] = 0.8
        x[9700:9800] = 1
        raw = np.array([9600, 9750])
        np.testing.assert_array_equal(
            drum_edge.refine(x, rate, "tom", raw, raw - 96), raw
        )
        # Only revisit a disagreement when the spectral clock confirms the edge.
        np.testing.assert_array_equal(
            drum_edge.refine(x, rate, "tom", [9840], [9600]), [9600]
        )
        np.testing.assert_array_equal(
            drum_edge.refine(x, rate, "kick", [9840], [9250]), [9840]
        )

    def test_no_reliable_rise(self):
        rate = 48000
        t = np.arange(rate) / rate
        tail = np.sin(2 * np.pi * 75 * t) * np.exp(-t * 5)
        for x in (tail, np.zeros_like(tail)):
            for role in ("kick", "tom", "snare"):
                raw = np.array([0, 9600, 19100, rate - 1])
                np.testing.assert_array_equal(
                    drum_edge.refine(x, rate, role, raw, raw - 100), raw
                )
        self.assertEqual(len(drum_edge.refine(tail, rate, "kick", [], [])), 0)
        with self.assertRaises(ValueError):
            drum_edge.refine(tail, rate, "kick", [500], [])


if __name__ == "__main__":
    unittest.main()
