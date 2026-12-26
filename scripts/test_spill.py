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

    def test_joint_leakage_requires_causal_edges_and_quiet_residual(self):
        from unittest.mock import patch

        rng = np.random.default_rng(473)
        rate = 24000
        n = round(rate * 0.024)
        first, second, independent = rng.normal(size=(3, n))
        first[:96] = second[:96] = independent[:168] = 0
        mixed = np.zeros(n)
        mixed[72:] += 0.13 * first[:-72]
        mixed[48:] -= 0.11 * second[:-48]
        levels = dict.fromkeys(("kick1", "tom1", "snare1"), 1.0)
        profiles = dict.fromkeys(levels)

        def check(*, gain=0, offset=48, rejected=False, editable=False, frames=n):
            def strike(t, role, power):
                return (
                    t,
                    role + "1",
                    OnsetEvent(
                        t, role, 0.2, 0.92, 1, (), "ghost", True, editable, power=power
                    ),
                )

            cluster = [
                strike(96, "kick", 1),
                strike(96, "tom", 1),
                strike(96 + offset, "snare", 0.03),
            ]
            streams = {
                "kick1": first,
                "tom1": second,
                "snare1": mixed + gain * independent,
            }
            result = {("snare1", 96 + offset): "kick1"} if rejected else {}
            with patch.object(
                spill,
                "_contact",
                side_effect=lambda stream, start, rate: stream[:frames],
            ):
                spill._delayed(cluster, rate, streams, result, profiles, levels)
            return result

        self.assertEqual(check(), {("snare1", 144): "kick1"})
        self.assertEqual(check(gain=0.04), {})
        self.assertEqual(check(offset=0), {})
        self.assertEqual(check(frames=200), {})
        self.assertEqual(check(gain=0.04, rejected=True), {})
        self.assertTrue(check(gain=0.04, rejected=True, editable=True))

    def test_foreign_timbre_with_no_copy_keeps_marker_for_listening(self):
        rate = 24000
        hop = rate // 10
        n = round(0.024 * rate)
        clock = np.arange(n) / rate
        rng = np.random.default_rng(710)
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        paths = {}
        groups = {}
        for tag in ("kick1", "snare1"):
            audio = np.zeros(16 * hop)
            events = []
            for i in range(1, 15):
                frame = i * hop
                if tag == "kick1":
                    note = 0.3 * np.sin(2 * np.pi * 65 * clock)
                    if i == 13:
                        note = 0.09 * np.sin(2 * np.pi * 415 * clock)
                    if i == 14:
                        note *= 0.3
                else:
                    note = rng.normal(0, 0.12, n)
                audio[frame : frame + n] = note
                events.append(
                    OnsetEvent(
                        frame,
                        tag[:-1],
                        1,
                        0.94,
                        1,
                        (),
                        None,
                        True,
                        True,
                        power=float(np.mean(note**2)),
                    )
                )
            path = base / (tag + ".wav")
            audio_io.write(path, audio, rate, subtype="PCM_24")
            paths[tag] = path
            groups[tag] = events
        fused = fusion.fuse(groups, paths, rate)
        final = [e for tag, e in fused if tag == "kick1"][-2:]
        self.assertEqual(
            [e.sample for e in select(final, "normal")], [13 * hop, 14 * hop]
        )
        self.assertEqual([e.sample for e in select(final, "edit")], [14 * hop])
        self.assertEqual(select(final, "protect"), final)

    def test_repeated_spill_can_dominate_a_sparse_toms_calibration(self):
        rate = 24000
        hop = rate // 10
        delay = round(0.002 * rate)
        rng = np.random.default_rng(403)
        n = round(0.024 * rate)
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        paths = {}
        groups = {}
        strikes = rng.normal(0, 0.12, (13, n))
        for tag in ("snare1", "tom1"):
            audio = np.zeros(15 * hop)
            events = []
            for i, strike in enumerate(strikes, 1):
                x = strike
                frame = i * hop
                if tag == "tom1":
                    frame += delay
                    x = -0.12 * x
                    if i == 13:
                        # Independent low drum arrives on this same delay.
                        x = x + rng.normal(0, 0.06, n)
                audio[frame : frame + n] = x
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
                        power=float(np.mean(x**2)),
                    )
                )
            path = base / (tag + ".wav")
            audio_io.write(path, audio, rate, subtype="PCM_24")
            groups[tag] = events
            paths[tag] = path
        toms = [e for tag, e in fusion.fuse(groups, paths, rate) if tag == "tom1"]
        self.assertEqual(
            [e.sample for e in select(toms, "protect")],
            [e.sample for e in groups["tom1"]],
        )
        self.assertEqual([e.sample for e in select(toms, "edit")], [13 * hop + delay])
        self.assertTrue(all(e.articulation == "bleed" for e in toms[:12]))
