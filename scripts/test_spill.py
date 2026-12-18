"""Delayed acoustic copies must not become independent timing anchors."""

import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy import signal

from core import fusion, spill
from core.onsets import OnsetEvent, select
from studio import audio_io


class SpillTests(unittest.TestCase):
    def test_mono_correlation_matches_linear_fft_on_strided_input(self):
        rng = np.random.default_rng(708)
        for n, m in ((1, 1), (2, 5), (97, 31), (336, 336), (617, 823), (1440, 1440)):
            with self.subTest(n=n, m=m):
                x = rng.normal(size=(n, 2))[:, 1]
                y = rng.normal(size=(m, 2))[:, 0]
                expected = signal.correlate(y, x, mode="full", method="fft")
                np.testing.assert_allclose(
                    spill.correlate(y, x), expected, rtol=1e-12, atol=1e-12
                )
        np.testing.assert_array_equal(
            spill.correlate(np.zeros(6), np.ones(8)), np.zeros(13)
        )

    def test_silence_and_short_contacts_are_inconclusive(self):
        rate = 24000
        contact = np.random.default_rng(711).normal(size=576)
        for x in (contact[:0], contact[:210], np.zeros_like(contact)):
            for a, b in ((x, contact), (contact, x)):
                self.assertFalse(spill.explained(a, b, rate))
                self.assertFalse(spill._copy(a, b, rate, None, "tom"))
        # Exactly 14 ms provides one derivative sample too few for lag search.
        self.assertFalse(spill._copy(contact[:336], contact, rate, None, "tom"))

    def test_inverted_delayed_edge_in_both_lag_directions(self):
        rate = 48000
        x = np.random.default_rng(56).normal(size=720)
        for offset in (-119, 0, 119):
            a = np.pad(x, (144, 144))
            b = -0.17 * np.pad(x, (144 + offset, 144 - offset))
            self.assertTrue(spill._copy(a, b, rate, None, "snare"))
            self.assertEqual(fusion.lag(a, b, 240)[0], offset)

    def test_calibrated_copy_and_simultaneous_tom_keep_their_clocks(self):
        rate = 24000
        hop = rate // 10
        delay = round(0.0025 * rate)
        t = np.arange(round(0.024 * rate)) / rate
        snare = np.random.default_rng(701).normal(0, 0.16, len(t)) * np.exp(-70 * t)
        tom = 0.25 * np.sin(2 * np.pi * 178 * t) * np.exp(-35 * t)
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        paths = {}
        groups = {}
        for tag, strike in (("snare1", snare), ("tom1", tom)):
            wave = np.zeros(16 * hop)
            events = []
            for i in range(1, 15):
                frame = i * hop
                contact = strike
                # Learn each mic's own accents. Last two probes have the
                # same inverted spill, with a real quiet tom in the last one.
                if tag == "tom1" and i >= 13:
                    frame += delay
                    contact = -0.17 * snare
                    if i == 14:
                        contact += 0.04 * tom
                wave[frame : frame + len(t)] = contact
                events.append(
                    OnsetEvent(
                        frame,
                        tag[:-1],
                        1,
                        0.95,
                        1,
                        (),
                        None,
                        True,
                        True,
                        power=float(np.mean(contact**2)),
                    )
                )
            path = base / (tag + ".wav")
            audio_io.write(path, wave, rate, subtype="PCM_24")
            paths[tag] = path
            groups[tag] = events

        fused = fusion.fuse(groups, paths, rate)
        for tag, original in groups.items():
            observed = [e for name, e in fused if name == tag]
            self.assertEqual([e.sample for e in observed], [e.sample for e in original])
        probes = [e for tag, e in fused if tag == "tom1"][-2:]
        copy, independent = probes
        self.assertEqual(copy.sources, ("tom1", "snare1"))
        self.assertEqual(copy.articulation, "bleed")
        self.assertFalse(copy.editable)
        self.assertEqual(independent.sources, ("tom1",))
        self.assertEqual(select(probes, "protect"), probes)
        for purpose in ("normal", "edit", "tempo"):
            self.assertEqual(select(probes, purpose), [independent])
