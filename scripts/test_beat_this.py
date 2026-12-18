"""Test beat model boundaries without a runtime, checkpoints or network."""

import unittest

import numpy as np

from models.beat_this import WIDTH, analyze, logmel, predict


class Echo:
    def run(self, outputs, feeds):
        return feeds["logmel"][:, :, :2].transpose(2, 0, 1)


class BeatTests(unittest.TestCase):
    def test_discard_borders_preserve_frame_clock(self):
        for n in (1, 1400, 1488, 1489, 3250, 1488 * 4):
            spect = np.random.default_rng(n).random((n, 128), dtype="f")
            np.testing.assert_array_equal(predict(Echo(), spect), spect[:, :2].T)

    def test_resampling_and_silence(self):
        for rate in (24000, 22050, 44100, 48000):
            mel = logmel(np.zeros(rate), rate)
            self.assertEqual(mel.shape, (51, 128))
            self.assertFalse(mel.any())

    def test_downbeat_support_and_time(self):
        class Pulse:
            def run(self, outputs, feeds):
                data = np.zeros((2, 1, WIDTH))
                data[0, 0, 6::25] = 1
                data[1, 0, [7, 16, 107]] = 1
                return data

        result = analyze(Pulse(), np.zeros(3 * 22050), 22050)
        self.assertEqual(
            result, {"bpm": 120, "beats": [0, 0.5, 1, 1.5, 2, 2.5], "downbeats": [0, 2]}
        )

    def test_invalid_output(self):
        class Broken:
            def run(self, outputs, feeds):
                return np.full((2, 1, WIDTH), np.nan)

        with self.assertRaises(ValueError):
            analyze(Broken(), np.zeros(100), 22050)
