"""A kick stays in normal view unless its own profile and one peer agree."""

import unittest
from dataclasses import replace
from unittest.mock import patch

import numpy as np

from core import mic_balance as mic
from core.onsets import OnsetEvent
from test_mic_balance import Mono


class LinkedKick(unittest.TestCase):
    def setUp(self):
        self.rate = 48000
        self.keep = np.arange(24)
        self.which = np.repeat([0, 1, 2], [12, 6, 6])
        self.samples = (self.keep + 1) * 4000
        self.samples[12] = self.samples[11] + 240
        self.power = np.full((24, 3, 7), 0.01, dtype="f")
        self.power[6:12, 0, 0] = 0.0001
        self.prior = self.power.copy()
        self.prior[12, 1] *= 0.01
        self.eligible = self.which == 0

    def drops(self):
        return mic._linked_kick(
            self.power,
            self.prior,
            self.which,
            self.samples,
            self.rate,
            self.keep,
            self.eligible,
        ).tolist()

    def test_requires_same_peer_and_stable_profile(self):
        self.assertEqual(self.drops(), [11])
        self.power[11, 1, 0] = 0.0001
        self.assertEqual(self.drops(), [])  # Only hat leads, but only snare rose.
        self.power[11, 1, 0] = 0.01
        self.samples[12] += 150
        self.assertEqual(self.drops(), [])
        self.samples[12] -= 150
        self.keep = self.keep[1:]
        self.assertEqual(self.drops(), [])
        self.keep = np.arange(24)
        self.power[:12, 0, 0] = 0.0001
        self.assertEqual(self.drops(), [])

    def test_protect_strong_rise_colour_and_earlier_decisions(self):
        self.prior[11, 0, 0] = 0.000001
        self.assertEqual(self.drops(), [])
        self.prior[11, 0, 0] = 0.0001
        self.power[11, 0, 1:] = 0.0001
        self.assertEqual(self.drops(), [])
        self.power[11, 0, 1:] = 0.01
        self.eligible[11] = False
        self.assertEqual(self.drops(), [])

    def test_review_preserves_other_markers_and_protects_neighbors(self):
        tags = ("kick1", "snare1", "hat1")
        streams = {tag: Mono(np.zeros(120000, dtype="f")) for tag in tags}
        baseline = []
        for i, t in zip(self.which, self.samples, strict=True):
            tag = tags[i]
            baseline.append(
                (
                    tag,
                    OnsetEvent(
                        int(t), tag[:-1], 0.4, 0.9, 2, (tag,), None, False, False
                    ),
                )
            )
        no = np.zeros(len(baseline), dtype=bool)
        active = np.ones(3, dtype=bool)
        independent = no.copy()
        with (
            patch.object(
                mic,
                "_energy",
                return_value=(self.power, self.prior, np.zeros((24, 3), dtype=bool)),
            ),
            patch.object(mic, "_coupled", return_value=active),
            patch.object(
                mic,
                "_suspect",
                side_effect=lambda p, r, roles, which, *args: no[: len(which)],
            ),
            patch.object(
                mic,
                "_independent",
                side_effect=lambda p, roles, which, *args: independent[: len(which)],
            ),
            patch.object(mic, "_off_axis", return_value=no),
            patch.object(mic, "_model_review"),
        ):
            output = baseline.copy()
            mic.review(output, streams, self.rate)
            expected = baseline.copy()
            tag, hit = baseline[11]
            expected[11] = (
                tag,
                replace(
                    hit,
                    confidence=0.55,
                    articulation="bleed",
                    protected=True,
                    guard_neighbors=True,
                ),
            )
            self.assertEqual(output, expected)
            for mode in (
                "uncoupled",
                "independent",
                "editable",
                "pair",
                "unsupported_rate",
            ):
                active[0] = mode != "uncoupled"
                independent[11] = mode == "independent"
                output = baseline.copy()
                if mode == "editable":
                    output[11] = (tag, replace(hit, editable=True))
                original = output.copy()
                inputs = {
                    k: v for k, v in streams.items() if mode != "pair" or k != "hat1"
                }
                mic.review(
                    output, inputs, 96000 if mode == "unsupported_rate" else self.rate
                )
                self.assertEqual(output, original, mode)
