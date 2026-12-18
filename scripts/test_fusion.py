"""Concurrent performances must keep independent observations and source clocks."""

import tempfile
import unittest
from pathlib import Path

import numpy as np

from core.fusion import fuse, lag
from core.onsets import OnsetEvent
from studio import audio_io


class FusionTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.rate = 24000
        self.pos = 500
        self.groups = {}
        self.paths = {}
        rng = np.random.default_rng(732)
        self.snare = rng.normal(0, 0.12, 480)
        self.kick = 0.25 * np.sin(2 * np.pi * 80 * np.arange(480) / self.rate)

    def add(self, tag, x, offset=0, strength=1):
        path = self.base / (tag + ".wav")
        data = np.zeros(self.rate)
        pos = self.pos + offset
        data[pos : pos + len(x)] = x
        audio_io.write(path, data, self.rate, subtype="PCM_24")
        self.paths[tag] = path
        role = "snare" if tag.startswith("bottom") else tag.rstrip("0123456789")
        self.groups[tag] = [
            OnsetEvent(
                pos,
                role,
                strength,
                0.9,
                1,
                (),
                "ghost" if strength < 0.42 else None,
                True,
                strength >= 0.42,
            )
        ]

    def result(self):
        before = [path.read_bytes() for path in self.paths.values()]
        events = fuse(self.groups, self.paths, self.rate)
        self.assertEqual(before, [path.read_bytes() for path in self.paths.values()])
        for tag, e in events:
            self.assertEqual(e.sample, self.groups[tag][0].sample)
            self.assertTrue(e.protected)
        return dict(events)

    def test_polarity_and_delay(self):
        a = np.pad(self.snare, (50, 50))
        for dt in (-47, 0, 23):
            delay, r = lag(a, -0.14 * np.roll(a, dt), 60)
            self.assertEqual(delay, dt)
            self.assertAlmostEqual(r, 1)
        self.assertEqual(lag(a, np.zeros_like(a), 60)[1], 0)

    def test_bottom_and_tom_follow_the_correct_simultaneous_hit(self):
        self.add("kick1", self.kick)
        self.add("snare1", self.snare, strength=0.9)
        self.add("bottom1", -0.6 * self.snare, 40)
        self.add("tom1", 0.08 * self.snare, 50, 0.23)
        output = self.result()
        self.assertEqual(output["kick1"].sources, ("kick1",))
        self.assertEqual(output["snare1"].sources, ("snare1", "bottom1"))
        self.assertEqual(output["tom1"].sources, ("tom1", "snare1"))
        self.assertEqual(output["tom1"].articulation, "bleed")
        self.assertFalse(output["tom1"].editable)

    def test_ghost_survives_shared_low_end(self):
        self.add("kick1", self.kick)
        self.add("snare1", 0.07 * self.snare + 0.18 * self.kick, 24, 0.23)
        ghost = self.result()["snare1"]
        self.assertEqual(ghost.articulation, "ghost")
        self.assertFalse(ghost.editable)

    def test_ambient_evidence_requires_consistency(self):
        self.add("snare1", self.snare)
        self.add("room1", -0.25 * self.snare, 188)
        self.add("oh1", np.random.default_rng(33).normal(0, 0.11, 480), 28)
        output = self.result()
        self.assertEqual(output["snare1"].sources, ("snare1", "room1"))
        self.assertEqual(output["oh1"].sources, ("oh1",))

    def test_different_toms_are_not_a_single_attack(self):
        self.add("tom1", self.kick)
        self.add("tom2", np.sin(2 * np.pi * 192 * np.arange(480) / self.rate) * 0.3, 36)
        self.assertEqual(set(self.result()), {"tom1", "tom2"})

    def test_tom_delayed_spill_uses_original_first_clock(self):
        # Track strengths are independently normalized. A later capture can
        # look more salient despite a much weaker absolute level.
        contact = self.snare + self.kick
        self.add("tom2", contact, strength=0.7)
        spill = np.convolve(contact, [0.25, 0.5, 0.25], mode="same")
        self.add("tom1", -0.23 * spill, round(0.007 * self.rate))
        output = self.result()
        self.assertEqual(set(output), {"tom2"})
        self.assertEqual(output["tom2"].sources, ("tom2", "tom1"))

    def test_similar_tuning_with_independent_contacts_stays_separate(self):
        other = np.random.default_rng(603).normal(0, 0.05, 480)
        self.add("tom1", self.kick + 0.4 * self.snare)
        self.add("tom2", self.kick + other, 12)
        self.assertEqual(set(self.result()), {"tom1", "tom2"})

    def test_tom_does_not_relabel_simultaneous_other_head(self):
        same = self.kick + self.snare
        self.add("tom1", same, strength=0.65)
        self.add("tom2", 0.17 * same, 144)
        self.add("tom3", self.kick, 70)
        output = self.result()
        self.assertEqual(set(output), {"tom1", "tom3"})
        self.assertEqual(output["tom1"].sources, ("tom1", "tom2"))
