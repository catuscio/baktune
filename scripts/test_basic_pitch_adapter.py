"""No inference runtime or network required."""

import unittest

import numpy as np

from models.basic_pitch import (
    EDGE,
    HOP,
    INPUT,
    NOTES,
    ONSETS,
    RATE,
    SIZE,
    STRIDE,
    analyze,
    evidence,
    matrices,
)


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


class DualSession:
    def __init__(self, heads):
        self.heads = iter(heads)
        self.calls = 0

    def run(self, names, inputs):
        if names not in ([ONSETS], [ONSETS, NOTES]) or inputs[INPUT].shape != (
            1,
            SIZE,
            1,
        ):
            raise AssertionError("Wrong pitch heads")
        self.calls += 1
        return next(self.heads)[: len(names)]


def blank():
    return np.zeros((1, 172, 88), dtype=np.float32)


class DualPitchAdapter(unittest.TestCase):
    def test_both_heads_one_call_and_existing_peaks(self):
        attack, note = blank(), blank()
        for index in (1, 14, 30, 50, 70, 90):
            attack[0, EDGE + index, 24] = 0.75
        # Start padding, fresh pitch, different pitch, held same pitch,
        # transient only, below threshold. No pitch cue changes a landmark.
        note[0, EDGE + 2 : EDGE + 7, 24] = 1
        note[0, EDGE + 15 : EDGE + 20, 24] = 0.5
        note[0, EDGE + 31 : EDGE + 36, 25] = 1
        note[0, EDGE + 44 : EDGE + 56, 24] = 0.8
        note[0, EDGE + 51 : EDGE + 56, 24] = 0.9
        note[0, EDGE + 71 : EDGE + 73, 24] = 1
        note[0, EDGE + 91 : EDGE + 96, 24] = 0.49
        session = DualSession([[attack, note]])
        x = np.ones(2 * STRIDE, dtype=np.float32)
        out = evidence(session, x, 2 * RATE)
        self.assertEqual(session.calls, 1)
        self.assertEqual(out["sustained"], [28 * HOP])
        self.assertEqual(out["onsets"], analyze(DualSession([[attack]]), x, 2 * RATE))
        self.assertEqual(len(out["onsets"]), 6)

    def test_crossing_window_uses_new_lattice_and_valid_future(self):
        heads = [[blank(), blank()] for _ in range(2)]
        heads[1][0][0, EDGE, [2, 7]] = 0.8
        heads[1][1][0, EDGE + 1 : EDGE + 6, 2] = 0.85
        heads[1][1][0, EDGE + 1 : EDGE + 6, 7] = 0.85
        x = np.ones(STRIDE + 5 * HOP)
        expected = {"onsets": [STRIDE], "sustained": []}
        self.assertEqual(evidence(DualSession(heads), x, RATE), expected)
        expected["sustained"] = [STRIDE]
        x = np.ones(len(x) + 1)
        self.assertEqual(evidence(DualSession(heads), x, RATE), expected)
        times, attacks, notes = matrices(DualSession(heads), x, RATE)
        self.assertEqual(times[142], STRIDE)
        self.assertEqual(times[141], 141 * HOP)
        self.assertEqual(attacks.shape, notes.shape)
        self.assertEqual(attacks.shape, (284, 88))
        self.assertEqual(notes.dtype, np.float32)

    def test_silence_and_corrupt_heads(self):
        session = DualSession([])
        self.assertEqual(
            evidence(session, np.zeros(RATE), RATE), {"onsets": [], "sustained": []}
        )
        times, a, n = matrices(session, np.empty(0), RATE)
        self.assertEqual((times.shape, a.shape, n.shape), ((0,), (0, 88), (0, 88)))
        self.assertEqual(session.calls, 0)
        for value in (np.nan, np.inf, -0.1, 1.1):
            for head in (0, 1):
                heads = [blank(), blank()]
                heads[head][0, EDGE, 4] = value
                with self.assertRaises(ValueError):
                    matrices(DualSession([heads]), np.ones(RATE), RATE)
        for heads in ([blank()], [blank(), blank()[0]], [blank(), blank().astype(int)]):
            with self.assertRaises(ValueError):
                evidence(DualSession([heads]), np.ones(RATE), RATE)
