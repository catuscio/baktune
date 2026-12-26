"""Recurrent shell leakage must not promote a joint or quiet hat to an edit."""

import unittest
from dataclasses import replace

import numpy as np

from core import fusion
from core.onsets import OnsetEvent, select


class Mono:
    channels = 1

    def __init__(self, x):
        self.x = x
        self.frames = len(x)

    def seek(self, t):
        self.t = t

    def read(self, n, *, always_2d):
        assert always_2d
        return self.x[self.t : self.t + n, None]


class ShellTests(unittest.TestCase):
    def check(self, rate=44100, *, delay=None, weak=False, short=False, other=False):
        x = np.zeros(rate)
        contacts = []
        for i in range(3):
            t = round(rate * (0.1 + 0.2 * i))
            u = np.arange(round(0.060 * rate)) / rate
            x[t : t + len(u)] = np.sin(2 * np.pi * 160 * u) * np.exp(-24 * u)
            contacts.append(
                (
                    "hat1",
                    OnsetEvent(t, "hat", 0.9, 0.94, 1, ("hat1",), None, False, True),
                )
            )
        peer = x.copy()
        if delay is not None:
            start = contacts[2][1].sample + round(delay * rate)
            x[start : start + len(u)] += 0.2 * np.sin(2 * np.pi * 11000 * u)
        if weak:
            tag, e = contacts[0]
            contacts[0] = (
                tag,
                replace(e, editable=False, protected=True, articulation="ghost"),
            )
        before = contacts.copy()
        streams = {
            "hat1": Mono(x),
            "snare1": Mono(peer[: rate // 3] if short else peer),
        }
        if other:
            streams["tom1"] = Mono(peer)
            streams["snare1"].x[rate // 3 :] = 0
        fusion._shells(contacts, streams, rate)
        if delay is not None or weak or short or other or rate < 24000:
            self.assertEqual(contacts, before)
        else:
            for (_, e), (_, old) in zip(contacts, before, strict=True):
                self.assertEqual(e.sample, old.sample)
                self.assertEqual(e.sources, old.sources)
                self.assertEqual(e.articulation, "bleed")
                self.assertEqual(select([e], "normal"), [])
                self.assertEqual(select([e], "protect"), [e])
                self.assertFalse(e.editable)

    def test_repeated_shell_contacts_are_protected(self):
        for rate in (24000, 44100, 48000):
            self.check(rate)

    def test_independent_bright_attack_vetoes_recurrence(self):
        for delay in (0, 0.030):
            self.check(delay=delay)

    def test_require_three_eligible_observations_on_same_path(self):
        self.check(weak=True)
        self.check(short=True)
        self.check(other=True)
        self.check(rate=22050)
