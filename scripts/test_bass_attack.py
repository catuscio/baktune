"""Regression probes for bass spectral markers that fall in silence."""

import unittest

import numpy as np

from core.bass_contact import _later, contacts, guard


def pulse(rate, n=8):
    hop = round(rate * 0.002)
    centers = hop * 120 * np.arange(1, n + 1) + 7
    samples = np.zeros(centers[-1] + rate)
    step = round(rate * 0.001)
    t = np.arange(80 * step) / rate
    for i, p in enumerate(centers):
        a = p + ((i % 4) + 7) * step
        samples[a : a + len(t)] = (
            (0.1 + 0.2 * (i % 3))
            * (np.cos(400 * t) + 0.2 * np.cos(2900 * t))
            * np.exp(-t * 12)
        )
    return samples, centers.tolist()


class BassAttack(unittest.TestCase):
    def test_anticipation_across_rates_and_lattice_phase(self):
        for r in (8000, 24000, 44100, 48000, 96000, 384000):
            with self.subTest(rate=r):
                x, p = pulse(r)
                q = contacts(np.column_stack((0.1 * x, -x)), r, p)
                delay = (np.array(q) - p) * 1000 / r
                self.assertTrue(np.all((delay >= 4) & (delay <= 8)))
                self.assertEqual(q, contacts(x[:, None], r, p))
                self.assertEqual(
                    q,
                    [
                        i - 83
                        for i in contacts(
                            np.pad(x, (83, 0))[:, None], r, [i + 83 for i in p]
                        )
                    ],
                )
                self.assertEqual(p, contacts(np.zeros_like(x[:, None]), r, p))

    def test_keep_existing_times_and_reject_incidental_alignment(self):
        r = 48000
        x, p = pulse(r, 36)
        old = p.copy()
        old[0] -= 48
        self.assertEqual(_later(x, r, p, old)[0], old[0])
        shifted = [a + i for i, a in enumerate(p)]
        self.assertEqual(contacts(x[:, None], r, shifted), shifted)
        x[:] = 0
        x[np.array(p) + 384] = 0.5
        self.assertEqual(_later(x, r, p, p), p)
        y, p = pulse(r)
        y += 0.1 * np.sin(np.arange(len(y)) * 2 * np.pi * 60 / r)
        self.assertEqual(_later(y, r, p, p), p)

    def test_veto_when_next_early_contact_is_too_close(self):
        rate = 48000
        p = [rate, rate + round(rate * 0.13)]
        alt = [p[0] + 384, p[1] - 384]
        result = guard(p, alt, np.ones(500), rate, 0, lambda t: 0)
        self.assertEqual(result, [p[0], alt[1]])

    def test_truncated_tail_cannot_confirm_later_timing(self):
        r = 48000
        env = np.linspace(0, 1, 220)
        self.assertEqual(guard([r], [r + 384], env, r, 0, lambda t: 0), [r])
