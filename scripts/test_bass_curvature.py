"""Protect quiet attacks and previously accepted times on finger bass."""

import unittest
from unittest.mock import patch

import numpy as np

from core.bass_contact import _supplement, contacts


def phrase(rate, count=6):
    y = np.zeros(round(rate * (count + 1) / 4))
    t = np.arange(round(0.22 * rate)) / rate
    note = (
        (
            np.sin(2 * np.pi * 66 * t)
            + 0.07 * np.sin(2 * np.pi * 730 * t)
            + 0.02 * np.cos(2 * np.pi * 1935 * t)
        )
        * np.minimum(1, t / 0.008)
        * np.exp(-17 * t)
    )
    starts = np.rint(np.arange(1, count + 1) * rate / 4).astype(int)
    for a in starts:
        y[a : a + len(note)] = note
    return y, starts, (starts + round(0.009 * rate)).tolist()


class BassCurvature(unittest.TestCase):
    def test_unresolved_contacts_need_repeated_actual_lead(self):
        for rate in (8000, 24000, 44100, 48000, 96000, 384000):
            with self.subTest(rate=rate):
                y, starts, p = phrase(rate)
                stereo = np.column_stack((-0.25 * y, y))
                # Isolate the fallback from the first detector.
                with patch("core.bass_contact._locate", return_value=p):
                    found = contacts(stereo, rate, p)
                advance = (np.array(p) - found) * 1000 / rate
                self.assertTrue(np.all((advance > 0) & (advance <= 8)))
                self.assertTrue(np.all(starts < found))
                # Smoothed windows can see ahead into a loud pluck.
                onset = starts.tolist()
                self.assertEqual(_supplement(y, rate, onset, onset), onset)
                y[starts[2] :] = 0
                self.assertEqual(_supplement(y, rate, p, p), p)

    def test_no_override_or_new_neighbor_conflict_across_batches(self):
        rate = 24000
        y, _, p = phrase(rate, 40)
        p.insert(32, p[32] - round(0.121 * rate))
        old = p.copy()
        old[0] -= 24
        found = _supplement(y, rate, p, old)
        self.assertEqual(found[0], old[0])
        self.assertEqual(found[33], p[33])
        self.assertLess(found[34], p[34])
        self.assertEqual(p[0], old[0] + 24)
        self.assertEqual(found, sorted(set(found)))
