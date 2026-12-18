"""No inference runtime or network required."""

import unittest

import numpy as np

from models.basic_pitch import EDGE, HOP, INPUT, ONSETS, RATE, SIZE, STRIDE, analyze


class Session:
    def __init__(self, value=0.75):
        self.calls = 0
        self.value = value

    def run(self, names, inputs):
        if (
            names != [ONSETS]
            or inputs[INPUT].shape != (1, SIZE, 1)
            or inputs[INPUT].dtype != np.float32
        ):
            raise ValueError("Wrong adapter contract")
        self.calls += 1
        out = np.zeros((1, 172, 88), np.float32)
        out[0, [3, EDGE + 8, -2], 8] = self.value
        return [out]


class PitchAdapter(unittest.TestCase):
    def test_exact_stride_stereo_rejection_and_padding(self):
        session = Session()
        rate = 48000
        x = np.ones(round((4 * STRIDE + HOP) * rate / RATE))
        result = analyze(session, x, rate)
        self.assertEqual(
            result, [round((i * STRIDE + 8 * HOP) * rate / RATE) for i in range(4)]
        )
        self.assertEqual(session.calls, 5)
        with self.assertRaises(ValueError):
            analyze(session, x[:, None], rate)

    def test_silence_and_invalid_outputs(self):
        session = Session()
        self.assertEqual(analyze(session, np.zeros(48000), 48000), [])
        self.assertEqual(session.calls, 0)
        self.assertEqual(analyze(Session(0.3), np.ones(4000), RATE), [])
        for value in (np.nan, -0.1, 1.1, np.inf):
            with self.assertRaises(ValueError):
                analyze(Session(value), np.ones(4000), RATE)
