"""Song-aligned RMS landmarks when the requested passage changes."""

import unittest
from contextlib import nullcontext
from unittest.mock import patch

import numpy as np

import performance_analysis as screen
from core.bass_contact import guard


class Capture:
    def __init__(self, samples, rate):
        self.samples = samples
        self.samplerate = rate
        self.reads = []

    def __len__(self):
        return len(self.samples)

    def seek(self, start):
        self.start = start

    def read(self, frames, *, always_2d):
        assert always_2d
        end = self.start + frames
        self.reads.append((self.start, end))
        return self.samples[self.start : end]


class StringWindow(unittest.TestCase):
    def test_delayed_peak_preserves_marker_and_editability(self):
        # A 31.5 ms peak falls in the 30 ms bin on the song clock, but
        # in the 31 ms bin if analysis restarts one millisecond later.
        rate, p = 24000, 7200
        x = np.zeros((rate, 1))
        x[p : p + 24] = 0.2
        x[p + 756 : p + 780] = 0.6
        for instrument, style in (("bass", "finger"), ("guitar", "picked")):
            for start in (0, 24, 3624):
                with (
                    self.subTest(instrument=instrument, start=start),
                    patch.object(
                        screen.audio_io,
                        "reader",
                        return_value=nullcontext(Capture(x, rate)),
                    ),
                    patch.object(screen, "markers", return_value=[p]),
                    patch.object(screen, "contacts", return_value=[p - 48]),
                ):
                    data = screen._measure(
                        "test", 100, None, instrument, style, start=start
                    )
                    self.assertEqual(data[0], [p])
                    rows, _ = screen._measurements(
                        data,
                        [p],
                        instrument,
                        rate,
                        rate,
                        100,
                        None,
                        rate,
                        start=start,
                        style=style,
                    )
                    self.assertTrue(rows[0]["editable"])
                    self.assertIsNone(rows[0]["articulation"])
                    if instrument == "bass":
                        ref = screen._measure(
                            "test",
                            100,
                            None,
                            instrument,
                            style,
                            start=start,
                            as_reference=True,
                            origins={},
                        )
                        self.assertEqual(ref[0], [p])

    def test_blocks_and_read_bounds(self):
        for rate in (8000, 44100, 48000, 96000, 384000):
            step = round(rate * 0.005)
            pad = round(rate * 0.25)
            size = step * min(2400, 576000 // step)
            x = np.random.default_rng(rate).normal(size=(size + rate, 1)).astype("f")
            full = screen.rms_blocks(x, rate)
            for start, stop in (
                (0, len(x)),
                (pad + step - 1, size + pad + step + 1),
                (step - 1, step),
                (1, step - 1),
            ):
                source = Capture(x, rate)
                with (
                    self.subTest(rate=rate, start=start, stop=stop),
                    patch.object(
                        screen.audio_io, "reader", return_value=nullcontext(source)
                    ),
                    patch.object(screen, "markers", return_value=[]),
                ):
                    _, envelope, _ = screen._measure(
                        "test", 100, None, "guitar", "picked", start=start, stop=stop
                    )
                    np.testing.assert_array_equal(
                        envelope, full[start // step : stop // step]
                    )
                    self.assertEqual(
                        source.reads,
                        [
                            (max(0, left - pad), min(stop, left + size + pad))
                            for left in range(start, stop, size)
                        ],
                    )

    def test_refinement_cannot_enter_context(self):
        # 7200 belongs to the first RMS block but precedes the requested sample.
        self.assertEqual(
            guard([7248], [7200], np.ones(100), 24000, 7224, lambda t: 0),
            [7248],
        )
