"""Synthetic onset tests without recordings or analysis packs."""

import io
import unittest

import numpy as np

from core.events import detect_interval
from core.guitar_attack import _contacts, hybrid, refine


class GuitarAttack(unittest.TestCase):
    def test_pick_contact_requires_independent_edges_and_an_isolated_note(self):
        for rate in (24000, 44100, 96000):
            mark = rate // 2
            burst = np.random.default_rng(rate).normal(0, 0.1, rate // 10)
            for sign in (-1, 1):
                edge = mark + sign * round(0.004 * rate)
                y = np.zeros(rate)
                y[edge : edge + len(burst)] = burst
                x = np.column_stack((0.05 * y, -y))
                x.flags.writeable = False
                with self.subTest(rate=rate, sign=sign):
                    picked = _contacts(x, rate, [mark], "picked")
                    self.assertAlmostEqual(picked[0], edge, delta=2)
                    self.assertEqual(_contacts(x, rate, [mark], "strum"), [mark])
                    dense = [1, mark, mark + rate // 30, rate - 1]
                    self.assertEqual(_contacts(x, rate, dense, "picked"), dense)

    def test_damping_and_same_pitch_repick_over_a_fading_note(self):
        rate = 48000
        mark = rate // 2
        y = 0.32 * np.cos(2 * np.pi * 200 * np.arange(rate) / rate)
        y[mark:] *= 0.1
        for style in ("picked", "strum"):
            x = np.column_stack((y, -y))
            self.assertEqual(_contacts(x, rate, [mark], style), [])
            # A pick can be softer than the preceding sustain but still
            # excite a brief independent high-frequency component.
            attack = 0.11 * np.sin(2 * np.pi * 5500 * np.arange(240) / rate)
            x[mark : mark + len(attack)] += attack[:, None]
            self.assertEqual(_contacts(x, rate, [mark], style), [mark])

    def test_abrupt_releases_are_not_new_picks(self):
        for rate in (24000, 44100, 48000):
            x = np.zeros(rate)
            t = np.arange(rate // 6) / rate
            starts = [round(s * rate) for s in (0.102, 0.367, 0.767)]
            for start in starts:
                x[start : start + len(t)] = (
                    0.3 * np.sin(2 * np.pi * 220 * t) * np.exp(-24 * t)
                )
            actual = detect_interval(
                x[:, None], rate, 0.125, "picked", instrument="guitar"
            )
            np.testing.assert_allclose(actual, starts, atol=rate * 0.005)

    def test_quick_repick_requires_a_new_attack_over_the_tail(self):
        from unittest.mock import patch

        rate = 48000
        marks = [round(t * rate) for t in (0.2, 0.26, 0.50)]
        first, second, last = marks
        x = np.zeros((rate, 2))
        x[first : first + 500] = (0.5, -0.5)
        x[last : last + 500] = (0.5, -0.5)
        x[first + 500 : last] = (0.02, -0.02)
        with patch("core.guitar_attack._anchors", return_value=[first, last]):
            # A ripple on the ringing string must not create a second note.
            x[second : second + 500] = (0.03, -0.03)
            self.assertEqual(hybrid(x, rate, 0.15, "picked", marks), [first, last])
            x[second : second + 500] = (0.4, -0.4)
            self.assertEqual(hybrid(x, rate, 0.15, "picked", marks), marks)
            self.assertEqual(hybrid(x, rate, 0.15, "strum", marks), [first, last])

    def test_noise_spike_requires_sustained_body(self):
        rate = 48000
        p = rate // 2
        y = np.zeros((rate, 2))
        y[:, 0] = np.random.default_rng(181).normal(0, 0.01, rate)
        y[p, 0] = 0.04
        y[p + 384 :, 0] += 0.3 * np.sin(
            2 * np.pi * 220 * np.arange(rate - p - 384) / rate
        )
        y[:, 1] = -y[:, 0]
        for style in ("picked", "arpeggio"):
            self.assertEqual(refine(y, rate, [p], style), [p + 384])
        for style in ("slide", "legato"):
            self.assertEqual(hybrid(y, rate, 0.15, style, [p]), [p])
        self.assertEqual(refine(y, rate, [p, p + 384], "picked"), [p, p + 384])

    def test_inverted_mics_preserve_shared_coordinates(self):
        rate = 44100
        y = np.zeros(rate)
        times = [4410, 15435, 26460]
        t = np.arange(8100) / rate
        for start in times:
            for j, f in enumerate((110, 220, 330)):
                a = start + round(rate * j * 0.012)
                y[a : a + len(t)] += np.sin(2 * np.pi * f * t) * np.exp(-t * 34)
        before = y.copy()

        def run(x):
            return detect_interval(x, rate, 0.15, "strum", instrument="guitar")

        mono = run(y[:, None])
        self.assertEqual(mono, run(np.column_stack([y, -y])))
        self.assertEqual(len(mono), len(times))
        self.assertTrue(
            all(abs(a - b) < rate * 0.005 for a, b in zip(mono, times, strict=True))
        )
        np.testing.assert_array_equal(y, before)
        self.assertEqual(run(np.zeros((rate, 1))), [])

    def test_clipped_strum_window_keeps_absolute_times(self):
        from performance_analysis import _measure
        from studio import audio_io

        rate = 24000
        starts = [round(t * rate) for t in (0.15, 0.44, 0.77, 1.09, 1.4)]
        x = np.zeros(2 * rate)
        t = np.arange(rate // 5) / rate
        for start in starts:
            for j, f in enumerate((196, 247, 294)):
                a = start + round(rate * j * 0.009)
                x[a : a + len(t)] += 0.25 * np.sin(2 * np.pi * f * t) * np.exp(-t * 34)
        wav = io.BytesIO()
        audio_io.write(wav, x, rate)
        wav.seek(0)
        actual, _, levels = _measure(
            wav,
            100,
            None,
            "guitar",
            "strum",
            start=round(0.301 * rate),
            stop=round(1.27 * rate),
        )
        self.assertEqual(len(levels), 3)
        np.testing.assert_allclose(actual, starts[1:4], atol=round(rate * 0.005))

    def test_level_matched_pick_recovery_is_guitar_only(self):
        rate = 48000
        t = np.arange(rate) / rate
        y = np.where(
            t < 0.5,
            np.sin(2 * np.pi * 200 * t),
            0.8 * np.sin(2 * np.pi * 300 * t) + 0.2 * np.sin(2 * np.pi * 3000 * t),
        )
        x = np.column_stack([y, -y])
        picked = detect_interval(x, rate, 0.15, "picked", instrument="guitar")
        np.testing.assert_allclose(picked, [rate // 2], atol=rate * 0.005)
        for tag in ("bass", None):
            self.assertEqual(
                detect_interval(x, rate, 0.15, "picked", instrument=tag), []
            )

    def test_sparse_strum_keeps_attack_over_sustained_ripple(self):
        from unittest.mock import patch

        rate = 24000
        t = np.arange(rate) / rate
        y = np.sin(2 * np.pi * 220 * t)
        y[: rate // 10] = 0
        x = y[:, None]
        marks = [round(z * rate) for z in (0.1, 0.27, 0.45, 0.63, 0.82)]
        with patch("core.guitar_attack._anchors", return_value=marks[:1]):
            self.assertEqual(hybrid(x, rate, 0.15, "strum", marks), marks[:1])

    def test_dense_strum_requires_spectral_changes(self):
        from unittest.mock import patch

        rate = 24000
        t = np.arange(rate) / rate
        flat = np.sin(2 * np.pi * 200 * t)
        sweep = np.where(
            t < 0.3,
            flat,
            np.where(t < 0.6, np.sin(2 * np.pi * 300 * t), np.sin(2 * np.pi * 400 * t)),
        )
        marks = [round(z * rate) for z in (0.3, 0.6)]
        with patch("core.guitar_attack._anchors", return_value=marks):
            self.assertEqual(
                hybrid(flat[:, None], rate, 0.15, "strum", marks[:1]), marks[:1]
            )
            self.assertEqual(
                hybrid(sweep[:, None], rate, 0.15, "strum", marks[:1]), marks
            )
