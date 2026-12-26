"""Bounded close-mic reads must preserve attack, body and pre-hit windows."""

import unittest
from unittest.mock import Mock

import numpy as np

from core import mic_balance
from test_mic_balance import Mono


class BalanceReads(unittest.TestCase):
    def test_overlaps_repeats_reversals_and_long_gaps(self):
        for rate in (44100, 48000, 96000):
            size = round(0.024 * rate)
            data = np.random.default_rng(23).normal(size=size * 100).astype("f")
            points = np.array(
                [size, size + 12, size + 12, 3 * size, 2 * size, 99 * size]
            )
            self.compare(data, points, rate, 3)

    def test_bounded_reads_across_batch_boundary(self):
        size = round(0.024 * 48000)
        data = np.random.default_rng(31).normal(size=80 * size).astype("f")
        points = np.arange(1, 80) * size
        self.compare(data, points, 48000, 5)

    def compare(self, data, points, rate, reads):
        mic = Mono(data)
        mic.read = Mock(wraps=mic.read)

        def result(reader, batch):
            shell = np.empty((len(batch), 1, 2), dtype="f")
            return (*mic_balance._energy([reader], batch, rate, shell), shell)

        actual = result(mic, points)
        self.assertEqual(mic.read.call_count, reads)
        self.assertLessEqual(
            max(call.args[0] for call in mic.read.call_args_list),
            18 * round(0.024 * rate),
        )
        # Preserve the FFT batch shape to avoid SIMD rounding differences.
        # Put the same isolated windows five lengths apart so each requires
        # an independent read.
        size = round(0.024 * rate)
        spaced = (np.arange(len(points)) * 5 + 1) * size
        reference = np.zeros(spaced[-1] + size, dtype="f")
        for src, dst in zip(points, spaced, strict=True):
            reference[dst - size : dst + size] = data[src - size : src + size]
        for got, expected in zip(actual, result(Mono(reference), spaced), strict=True):
            np.testing.assert_array_equal(got, expected)
