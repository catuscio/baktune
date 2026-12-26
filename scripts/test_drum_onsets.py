"""Source-clock policies and transient tests across changing decay times."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from analyze import attack_cache, onset_events, revision
from core import envelope, flux, onsets
from core.join_review import attacks
from studio import audio_io


class DrumOnsets(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "snare.wav"
        self.sr = 48000

    def strokes(self, times, decay=42):
        wave = np.zeros(round((times[-1][0] + 0.45) * self.sr))
        rng = np.random.default_rng(2026)
        t = np.arange(round(0.4 * self.sr)) / self.sr
        for at, gain in times:
            i = round(self.sr * at)
            wave[i : i + len(t)] += (
                gain * rng.normal(0, 0.1, len(t)) * np.exp(-decay * t)
            )
        pair = np.column_stack((wave, -wave))
        audio_io.write(self.path, pair, self.sr, subtype="PCM_24")
        return pair

    def test_protect_grace_notes_and_roll_without_automatic_anchors(self):
        x = self.strokes(
            [
                (0.2, 1.0),
                (0.225, 1.0),
                (0.47, 0.09),
                (0.75, 1.0),
                (0.81, 1.0),
                (0.87, 1.0),
                (1.25, 1.0),
            ]
        )
        hits = onset_events(self.path, "snare")
        self.assertEqual(
            [e.articulation for e in hits],
            ["flam", "flam", "ghost", "roll", "roll", "roll", None],
        )
        self.assertEqual(onsets.select(hits, "protect"), hits)
        for policy in ("edit", "tempo"):
            self.assertEqual(onsets.select(hits, policy), hits[-1:])
        markers = attacks(x, self.sr, 120)
        for e in hits:
            self.assertLessEqual(min(abs(markers - e.sample)), 0.01 * self.sr)

    def test_decay_and_inverse_polarity(self):
        times = [(0.2 + i * 0.0625, 1) for i in range(28)]
        for decay in (42, 20, 14):
            with self.subTest(decay=decay):
                self.strokes(times, decay)
                hits = onset_events(self.path, "snare")
                self.assertEqual(len(hits), len(times))
                for hit, (at, _) in zip(hits, times, strict=True):
                    self.assertAlmostEqual(hit.sample / self.sr, at, delta=0.005)

    def test_quantized_decay_keeps_splice_protection_without_a_new_vote(self):
        primary = flux.Peak(1200, 1, 0.98, power=0.1)
        silence = flux.Peak(22000, 0.012, 0.99, power=1.2e-10)
        # A strong jump from zero alone is not a sufficient snare attack.
        for role in ("drum", "snare"):
            observed = flux.candidates([primary, silence], self.sr, role, "top")
            self.assertEqual(observed[1].articulation, "tail")
            self.assertEqual(onsets.select(observed, "protect"), observed)
            for purpose in ("normal", "tempo", "edit"):
                self.assertEqual(onsets.select(observed, purpose), observed[:1])
            missing = silence._replace(power=0)
            detail = flux.candidates([primary, missing], self.sr, role, "top")
            self.assertEqual(len(onsets.select(detail, "normal")), 2)

    def test_confirmed_faint_renewal_cannot_create_an_anchor(self):
        primary = flux.Peak(1200, 1, 0.99, power=0.1)
        soft = flux.Peak(18000, 0.11, 0.84, power=0.0003, confirmed=True)
        detected = flux.candidates([primary, soft], self.sr, "snare", "top")
        self.assertEqual(onsets.select(detected, "normal"), detected)
        self.assertEqual(len(detected), 2)
        self.assertEqual(detected[1].articulation, "ghost")
        self.assertTrue(detected[1].protected)
        self.assertEqual(onsets.select(detected, "edit"), detected[:1])
        self.assertEqual(onsets.select(detected, "tempo"), detected[:1])
        weak = soft._replace(confirmed=False)
        self.assertEqual(
            flux.candidates([primary, weak], self.sr, "snare", "top"), detected[:1]
        )

    def test_quiet_head_under_continuous_wires_keeps_the_primary_clock(self):
        for rate in (24000, 44100, 48000):
            at = round(rate * 0.1)
            gap = round(rate * 0.060)
            x = np.random.default_rng(80).normal(0, 0.01, round(0.52 * rate))
            t = np.arange(len(x) - at) / rate
            wire = np.random.default_rng(481).normal(size=len(t))
            x[at:] += 0.4 * np.sin(2 * np.pi * 190 * t) * np.exp(-45 * t)
            x[at:] += 0.025 * np.exp(-9 * t) * wire

            def observe(wave, rate=rate):
                pair = np.column_stack((wave, -wave)).astype("f")
                pair.flags.writeable = False
                peaks = list(flux.detect(pair, rate, "snare"))
                return flux.candidates(peaks, rate, "snare", "top")

            solo = onsets.select(observe(x), "normal")
            self.assertEqual(len(solo), 1)
            u = t[: len(t) - gap]
            wire = np.random.default_rng(778).normal(size=len(u))
            x[at + gap :] += (
                0.15 * (np.sin(2 * np.pi * 180 * u) + 0.08 * wire) * np.exp(-25 * u)
            )
            hits = onsets.select(observe(x), "normal")
            self.assertEqual(len(hits), 2)
            self.assertAlmostEqual(hits[1].sample, at + gap, delta=0.002 * rate)
            self.assertEqual(hits[1].articulation, "ghost")
            self.assertTrue(hits[1].protected)
            for purpose in ("edit", "tempo"):
                self.assertEqual(
                    [e.sample for e in onsets.select(hits, purpose)], [solo[0].sample]
                )

    def test_secondary_head_does_not_shift_an_anchor_or_split_a_cluster(self):
        def event(ms, confidence, head=False):
            return flux.Peak(48 * ms, 0.22 if head else 1, confidence, head=head)

        def stamps(*peaks):
            events = flux.candidates(peaks, self.sr, "snare", "top")
            return [e.sample // 48 for e in events]

        head = event(160, onsets.NORMAL_CONFIDENCE, True)
        self.assertEqual(stamps(head), [])
        self.assertEqual(stamps(head, event(167, 0.79)), [160])
        self.assertEqual(stamps(head, event(165, 0.79)), [165])
        self.assertEqual(stamps(head, event(167, 0.80)), [167])
        self.assertEqual(stamps(head, event(167, 0.70), event(230, 0.9)), [167, 230])
        self.assertEqual(stamps(event(151, 0.7), head, event(167, 0.7)), [151, 167])

    def test_resonant_shell_detects_a_sustained_renewal_with_inverted_channels(self):
        for rate in (24000, 44100, 96000):
            u = round(rate * 0.001)
            t = np.arange(45 * u) / rate
            at = 22 * u
            ring = 0.04 * np.sin(2 * np.pi * 190 * (t - t[at]))
            y = np.column_stack((ring, -ring))
            self.assertIsNone(envelope.shell_edge(y, rate, at))
            y[at:] *= 6
            y.flags.writeable = False
            edge = envelope.shell_edge(y, rate, at + 2 * u)
            self.assertIsNotNone(edge)
            self.assertAlmostEqual(edge, at, delta=u)
            for index in (3 * u, len(y) - 3 * u):
                self.assertIsNone(envelope.shell_edge(y, rate, index))
                self.assertFalse(envelope.fluctuation(y, rate, index))

    def test_modulated_noise_has_no_edit_or_tempo_anchor(self):
        t = np.arange(4 * self.sr) / self.sr
        y = np.random.default_rng(611).normal(0, 0.02, len(t))
        y *= 0.75 + 0.25 * np.sin(2 * np.pi * 27 * t)
        audio_io.write(self.path, y, self.sr, subtype="PCM_24")
        hits = onset_events(self.path, "snare")
        self.assertTrue(onsets.select(hits, "protect"))
        for purpose in ("normal", "edit", "tempo"):
            self.assertEqual(onsets.select(hits, purpose), [])

    def test_long_decay_recovery_preserves_the_primary_flam_stamp(self):
        self.strokes([(0.2, 1), (0.22, 1)], decay=10)
        with patch("core.envelope.confirms", return_value=False):
            before = onsets.select(onset_events(self.path, "snare"), "normal")
        self.assertEqual(len(before), 1)
        hits = onset_events(self.path, "snare")
        pair = onsets.select(hits, "normal")
        self.assertEqual([e.articulation for e in pair], ["flam", "flam"])
        self.assertEqual(pair[0].sample, before[0].sample)
        self.assertAlmostEqual(pair[1].sample / self.sr, 0.22, delta=0.002)
        self.assertTrue(all(e.protected for e in pair))
        self.assertEqual(onsets.select(hits, "edit"), [])

    def test_ringing_tail_does_not_create_a_normal_or_editable_attack(self):
        t = np.arange(self.sr // 2) / self.sr
        ring = (
            0.45 * np.random.default_rng(2026).normal(size=len(t))
            + np.sin(2 * np.pi * 170 * t)
            + 0.28 * np.sin(2 * np.pi * 250 * t + 0.5)
        )
        ring *= 0.1 * (1 + 0.2 * np.cos(2 * np.pi * 41 * t)) * np.exp(-10 * t)
        start = self.sr // 5
        audio_io.write(self.path, np.pad(ring, (start, 0)), self.sr, subtype="PCM_24")
        hits = onset_events(self.path, "snare")
        for policy in ("normal", "edit"):
            chosen = onsets.select(hits, policy)
            self.assertEqual(len(chosen), 1)
            self.assertAlmostEqual(chosen[0].sample / self.sr, 0.2, delta=0.002)

    def test_window_does_not_separate_a_flam_across_block_boundary(self):
        self.strokes([(11.99, 1), (12.015, 1)])
        hits = onset_events(self.path, "snare")
        self.assertEqual(len(hits), 2)
        window = (12 * self.sr, round(12.2 * self.sr))
        self.assertEqual(onset_events(self.path, "snare", window=window), hits[1:])

    def test_version_invalidates_shared_measurement(self):
        self.strokes([(0.2, 1)])
        cache = attack_cache()
        key = (self.path, "snare", revision(self.path))
        with patch("analyze.onset_events", wraps=onset_events) as detect:
            cache(*key)
            cache.candidates(*key)
            self.assertEqual(detect.call_count, 1)
            with patch.object(onsets, "DETECTOR_VERSION", "next"):
                cache(*key)
                self.assertEqual(detect.call_count, 2)
