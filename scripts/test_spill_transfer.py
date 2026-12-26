"""Exercise role-level decisions separately from raw event extraction."""

import unittest
from dataclasses import replace

import numpy as np

from core.fusion import _review
from core.onsets import OnsetEvent, select

RATE = 24000


def event(t, role, power=1.0):
    return OnsetEvent(t, role, 0.9, 0.95, 0.5, (role + "1",), None, False, True, power)


class Mono:
    def __init__(self, data):
        self.data = data

    def seek(self, frame):
        self.frame = frame

    def read(self, count, *, always_2d):
        assert always_2d
        return self.data[self.frame : self.frame + count, None]


class TransferTests(unittest.TestCase):
    def test_hat_ambiguity_recurrence_and_true_simultaneous(self):
        x = np.zeros(RATE)
        y = np.zeros(RATE)
        rows = []
        at = [2400, 4800, 7200, 9600]
        t = np.arange(720) / RATE
        for i, n in enumerate(at):
            x[n : n + 720] = 0.5 * np.sin(2 * np.pi * 160 * t)
            y[n : n + 720] = 0.8 * x[n : n + 720]
            if i == 2:
                y[n : n + 720] += 0.15 * np.sin(2 * np.pi * 8000 * t)
            rows.extend(
                [("snare1", event(n, "snare")), ("hat1", event(n, "hat", 0.64))]
            )
        a, b = Mono(x), Mono(y)
        streams = {"snare1": a, "hat1": b}
        one = rows[:2]
        _review(one, streams, RATE, 216)
        ambiguous = one[1][1]
        self.assertTrue(ambiguous.protected)
        self.assertFalse(ambiguous.editable)
        self.assertEqual(select([ambiguous], "normal"), [ambiguous])
        _review(rows, streams, RATE, 216)
        hats = [e for tag, e in rows if tag == "hat1"]
        self.assertEqual([e.sample for e in hats], at)
        self.assertEqual([e.sample for e in select(hats, "edit")], [at[2]])
        self.assertEqual([e.sample for e in select(hats, "normal")], [at[2]])
        self.assertEqual([e.sample for e in select(hats, "protect")], at[:2] + at[3:])

    def test_kick_decay_needs_prior_pair_and_no_new_attack(self):
        first = event(2400, "kick")
        late = replace(event(3000, "kick", 0.2), protected=True, editable=False)
        for witnessed, attack in [(True, False), (False, False), (True, True)]:
            with self.subTest(witnessed=witnessed, attack=attack):
                t = np.arange(RATE) / RATE
                x = 0.1 * np.sin(2 * np.pi * 90 * t)
                if attack:
                    x[3000:3450] += 0.4 * np.sin(2 * np.pi * 800 * t[:450])
                early = (
                    replace(first, sources=("kick1", "kick2")) if witnessed else first
                )
                rows = [("kick1", early), ("kick1", late)]
                _review(rows, {"kick1": Mono(x)}, RATE, 216)
                after = rows[-1][1]
                self.assertEqual(after.sample, late.sample)
                self.assertTrue(after.protected)
                if witnessed and not attack:
                    self.assertEqual(after.articulation, "tail")
                    self.assertFalse(select([after], "normal"))
                else:
                    self.assertEqual(after, late)

    def test_quiet_double_kick_outside_early_decay_survives(self):
        first = replace(event(2400, "kick"), sources=("kick1", "kick2"))
        for ms in (36, 37.5, 52, 63):
            with self.subTest(ms=ms):
                late = replace(
                    event(2400 + round(ms * RATE / 1000), "kick", 0.2),
                    protected=True,
                    editable=False,
                    articulation="roll",
                )
                rows = [("kick1", first), ("kick1", late)]
                x = 0.1 * np.sin(2 * np.pi * 90 * np.arange(RATE) / RATE)
                _review(rows, {"kick1": Mono(x)}, RATE, 216)
                self.assertEqual(rows[-1][1], late)

    def test_distant_copies_need_recurrence_and_source_dynamics(self):
        t = np.arange(720) / RATE
        for role, gain in (("hat", 0.10), ("tom", 0.02)):
            for dynamic in (False, True):
                with self.subTest(role=role, dynamic=dynamic):
                    x = np.zeros(RATE)
                    y = np.zeros(RATE)
                    rows = []
                    frames = [2400, 4800, 7200, 9600]
                    for i, n in enumerate(frames):
                        amplitude = 0.4 if i != 1 or not dynamic else 0.9
                        source = amplitude * np.sin(2 * np.pi * 165 * t)
                        x[n : n + 720] = source
                        received = gain * source
                        if i == 3:
                            received += 0.12 * np.sin(
                                2 * np.pi * (8200 if role == "hat" else 310) * t
                            )
                        y[n : n + 720] = received
                        rows.append(("snare1", event(n, "snare", amplitude**2)))
                        rows.append(
                            (
                                role + "1",
                                event(n, role, float(received @ received / len(t))),
                            )
                        )
                    _review(rows, {"snare1": Mono(x), role + "1": Mono(y)}, RATE, 216)
                    events = [e for _, e in rows if e.instrument == role]
                    self.assertEqual(
                        [e.sample for e in select(events, "normal")],
                        frames[-1:] if dynamic else frames,
                    )
                    self.assertTrue(events[-1].editable)
                    if dynamic:
                        self.assertTrue(
                            all(e.protected and not e.editable for e in events[:-1])
                        )
