"""Compare the spill shortcuts with the original full calculations."""

import unittest
from unittest.mock import patch

import numpy as np

from core import fusion, spill


def full_test(target, source, rate, profile):
    taps = min(20, max(3, round(rate * 0.00025)))
    n = min(
        len(target), len(source), round(rate * (0.018 if profile is None else 0.024))
    )
    y = target[taps - 2 : n - 1]
    table = np.lib.stride_tricks.sliding_window_view(source[:n], taps).copy()
    r = y - table @ np.linalg.lstsq(table, y, rcond=None)[0]
    fraction = (r @ r) / (y @ y)
    dy, dr = np.diff(y), np.diff(r)
    edge = (dr @ dr) / (dy @ dy + 1e-15)
    if profile is None:
        return fraction < 0.022 or (fraction < 0.18 and edge < 0.035)
    mag = abs(np.fft.rfft(r * np.hanning(len(y)), round(0.024 * rate)))
    if mag @ profile > 0.56 * np.linalg.norm(mag):
        return fraction < 0.009
    return fraction < 0.48 or (edge < 0.09 and fraction < 0.75)


class SpillCost(unittest.TestCase):
    def test_residual_shortcuts_match_complete_profile_and_edge_checks(self):
        rng = np.random.default_rng(4526)
        for rate in (24000, 44100, 48000, 96000):
            n = round(0.024 * rate)
            source, rattle = rng.normal(size=(n, 2)).T
            for noise in (rattle, np.cumsum(rattle) / np.sqrt(n)):
                mag = abs(np.fft.rfft(noise * np.hanning(n)))
                for profile in (None, np.zeros_like(mag), mag / np.linalg.norm(mag)):
                    for gain in (0.01, 0.1, 0.25, 0.6, 1, 2, 10):
                        target = -source + gain * noise
                        self.assertEqual(
                            spill.explained(target, source, rate, profile),
                            full_test(target, source, rate, profile),
                        )

    def test_causal_fit_is_unchanged_with_strided_and_repeated_sources(self):
        rng = np.random.default_rng(218)
        for taps in (3, 11, 20):
            y, a, b = rng.normal(size=(1117, 3)).T
            sources = [(a, 2), (b[::-1], 61), (a, 2)]
            ref = np.hstack(
                [
                    np.lib.stride_tricks.sliding_window_view(
                        np.pad(x, (delay + taps - 2, 0)), taps
                    )[: len(y)]
                    for x, delay in sources
                ]
            )
            matrix = ref.T @ ref
            diag = np.diag_indices_from(matrix)
            matrix[diag] += 1e-7 * matrix[diag] + 1e-15
            expected = y - ref @ np.linalg.solve(matrix, ref.T @ y)
            residual, ratio = spill._residual(y, sources, taps)
            np.testing.assert_array_equal(residual, expected)
            self.assertEqual(ratio, (expected @ expected) / (1e-12 + y @ y))
            self.assertFalse(spill._windows(a, taps).flags.writeable)

    def test_lag_retains_first_peak_in_clipped_search(self):
        for n in (1, 127, 1024):
            x = np.zeros(n)
            x[0] = 1
            y = np.zeros(n + 7)
            y[0], y[4] = 1, -1
            for limit in (0, 2, 6, n + 8):
                c = abs(spill.correlate(y, x))
                a = max(0, n - 1 - limit)
                i = a + int(np.argmax(c[a : n + limit]))
                expected = float(c[i] / (1e-12 + np.linalg.norm(x) * np.linalg.norm(y)))
                self.assertEqual(fusion.lag(x, y, limit), (i - n + 1, expected))

    def test_recurring_reuses_only_the_local_template(self):
        pairs = [
            (
                spill._Strike(0, "kick1", t, "kick"),
                spill._Strike(-14, "snare1", t + 32, "snare"),
            )
            for t in range(0, 70000, 1000)
        ]
        with patch.object(
            spill, "_spectrum", return_value=np.array([1.0, 0.0])
        ) as read:
            profile = np.array([0.0, 1.0])
            for count in (1, 2):
                self.assertEqual(
                    list(spill._recurring(pairs, None, 44100, profile)), pairs
                )
                self.assertEqual(read.call_count, count * len(pairs))
