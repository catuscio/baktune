"""Metrical alternatives and repeated accents with audible subdivisions."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from core.downbeat import advise
from core.pulse import (
    _band_agreement,
    _comb,
    _novelty,
    alternatives,
    competing,
    flux_pairs,
)
from studio import audio_io
from tempo_estimate import _BPMS, Estimate, _scores, beat_advice, estimate
from track_index import TrackIndex


class SparsePulseTests(unittest.TestCase):
    def test_only_ambiguous_even_for_clean_family(self):
        scores = np.full_like(_BPMS, 0.03)
        scores[_BPMS == 110] = 0.26
        self.assertEqual(alternatives([scores], _BPMS), ())
        scores[_BPMS == 55] = 0.20
        self.assertEqual(alternatives([scores], _BPMS), (110, 55))
        scores[_BPMS == 88] = 0.24
        self.assertEqual(alternatives([scores], _BPMS), ())
        self.assertEqual(alternatives([], _BPMS), ())

    def test_unstable_or_faint_passage(self):
        score = np.full_like(_BPMS, 0.01)
        score[_BPMS == 160] = 0.24
        score[_BPMS == 80] = 0.19
        self.assertEqual(alternatives([score, score], _BPMS), (160, 80))
        other = score.copy()
        other[_BPMS == 121] = 0.3
        self.assertEqual(alternatives([score, score, other], _BPMS), ())
        self.assertEqual(alternatives([score * 0.5], _BPMS), ())

    def test_cross_meter_and_silence(self):
        self.assertIsNone(_scores([]))
        windows = [
            _scores([(t, 1) for t in np.arange(0.2, 16, 60 / b)])
            for b in (84, 111, 135)
        ]
        self.assertEqual(alternatives(windows, _BPMS), ())


class SubdivisionTests(unittest.TestCase):
    def hits(self, period, offbeat=0.25):
        return [
            (
                0.13 + i * 0.25,
                offbeat if i % 2 else 1 if (i // 2) % period == 1 else 0.63,
            )
            for i in range(48)
        ]

    def test_cue_is_observed_after_pickup(self):
        for period in (3, 4):
            with self.subTest(period=period):
                cue = advise([self.hits(period)], (120,))
                self.assertEqual(cue["accent_seconds"], 0.63)
                self.assertEqual(cue["period_beats"], period)
                self.assertEqual(cue["status"], "review")

    def test_conflicting_or_competing_accents_abstain(self):
        hits = self.hits(4)
        self.assertIsNone(advise([hits], (60, 120)))
        self.assertIsNone(advise([self.hits(4, 0.62)], (120,)))
        self.assertIsNone(advise([self.hits(2)], (120,)))
        self.assertIsNone(advise([self.hits(3), hits], (120,)))
        self.assertIsNone(advise([hits[:20]], (120,)))


class DensePulseTests(unittest.TestCase):
    rate = 24000

    def setUp(self):
        self.path = (
            Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
            / "Guitar.wav"
        )

    def phrase(self, bpm):
        t = np.arange(self.rate // 8) / self.rate
        note = np.sin(2 * np.pi * 414 * t) * np.exp(-28 * t)
        x = np.zeros(self.rate * 16)
        for at in np.arange(0.2, 15.85, 60 / bpm):
            start = round(at * self.rate)
            x[start : start + len(note)] = note
        return x

    def probe(self, x, anchors=()):
        audio_io.write(self.path, x, self.rate, subtype="FLOAT")
        return flux_pairs(self.path, audio_io.info(self.path), anchors, _scores, _BPMS)

    def test_band_confirmation_requires_shared_meter(self):
        t = np.arange(1600) * 0.01

        def train(hz):
            return np.maximum(0, np.cos(2 * np.pi * hz * t)) ** 4

        eighths = np.stack([train(4), train(4) * 0.12, train(4) * 3])
        self.assertTrue(_band_agreement(eighths, 0.01, 120))
        self.assertFalse(_band_agreement(eighths, 0.01, 80))
        eighths[1] = train(3)
        self.assertFalse(_band_agreement(eighths, 0.01, 120))
        eighths[1] = 0
        self.assertFalse(_band_agreement(eighths, 0.01, 120))

    def test_competing_clocks_with_similar_weights(self):
        def train(bpm):
            return [(t, 1) for t in np.arange(0.2, 16, 60 / bpm)]

        self.assertTrue(competing([sorted(train(84) + train(113))], 113))
        self.assertFalse(competing([train(120), train(60)], 120))
        self.assertFalse(competing([sorted(train(120) + train(240))], 120))
        self.assertFalse(competing([train(120)[:12]], 120))

    def test_stereo_and_conflicting_anchors(self):
        x = self.phrase(120)
        self.assertEqual(self.probe(np.column_stack((x, -x))), (120, 60))
        unrelated = _scores([(t, 1.0) for t in np.arange(0.2, 16, 60 / 85)])
        self.assertEqual(self.probe(x, [unrelated]), ())

    def test_competition_and_uninformative_audio(self):
        x = self.phrase(120)
        for sample in (
            x + self.phrase(80),
            np.r_[x, self.phrase(97)],
            np.zeros_like(x),
            np.sin(np.arange(x.size) * 2 * np.pi * 465 / self.rate),
            np.random.default_rng(725).normal(size=x.size),
            x[: self.rate * 6],
        ):
            self.assertEqual(self.probe(sample), ())

    def test_retry_uses_same_three_passages_and_only_offers_a_choice(self):
        x = self.phrase(120)
        audio_io.write(self.path, np.tile(x, 5), self.rate, subtype="FLOAT")
        with (
            patch("tempo_estimate.events", return_value=[]),
            patch("tempo_estimate.runtime.beats", return_value=None),
            patch("core.pulse._novelty", wraps=_novelty) as probe,
        ):
            result = estimate(TrackIndex(self.path.parent))
        self.assertEqual([len(c.args[0]) for c in probe.call_args_list], [len(x)] * 3)
        self.assertIsNone(result.bpm)
        self.assertIsNone(result.downbeat)
        self.assertEqual(result.candidates, (120, 60))


class CombTests(unittest.TestCase):
    def setUp(self):
        t = np.arange(1600) * 0.01
        self.bands = np.stack(
            [
                np.maximum(0, np.cos(2 * np.pi * 2 * t + phase)) ** 4
                for phase in (0, 0.2, 0.4)
            ]
        )
        self.times = np.arange(0.2, 16, 0.5)
        self.scores = np.full_like(_BPMS, 0.05)
        self.scores[_BPMS == 120] = 0.18
        self.scores[_BPMS == 60] = 0.12

    def candidate(self, ts):
        hits = [(t, 1) for t in ts]
        return _comb([self.scores], [], _BPMS, [hits], [(self.bands, 0.01)])

    def test_model_matching_one_branch_cannot_pick_the_grid(self):
        choices = self.candidate(self.times)
        self.assertEqual(len(choices), 2)
        for bpm in choices:
            with patch(
                "tempo_estimate.runtime.beats",
                return_value={"status": "agree", "bpm": bpm},
            ):
                evidence = beat_advice(None, 24000, 0, 24000, choices)
            self.assertEqual(evidence["status"], "half_double")
            result = Estimate(choices, evidence=evidence)
            self.assertEqual(result.summary()["status"], "conflicted")
            self.assertIsNone(result.summary()["bpm"])

    def test_soft_pulse_can_only_offer_a_choice(self):
        self.assertEqual(self.candidate(self.times), (120, 60))
        self.scores[_BPMS == 80] = 0.17
        self.assertEqual(self.candidate(self.times), ())

    def test_halfway_shift_or_missing_second_half(self):
        ts = self.times.copy()
        ts[16:] += 0.15
        self.assertEqual(self.candidate(ts), ())
        self.assertEqual(self.candidate(self.times[:10]), ())

    def test_third_harmonic_alone_does_not_choose_meter(self):
        t = np.arange(1600) * 0.01
        self.bands = np.tile(np.maximum(0, np.cos(2 * np.pi * 6 * t)) ** 4, (3, 1))
        self.assertEqual(self.candidate(self.times), ())


class DivisionTests(unittest.TestCase):
    def choose(self, rate, options, *, accents=(), anchor=None, shift=0.0):
        from scipy.ndimage import maximum_filter1d

        from core.pulse import _divisions

        corr = np.full_like(_BPMS, 0.06)
        for i, v in enumerate(options):
            corr[v == _BPMS] = 0.35 - i * 0.03
        spectrum = np.zeros(1601)
        spectrum[rate * 2] = 0.65
        for bpm in accents:
            spectrum[2 * bpm] = 0.35
        times = np.arange(0.2, 16, 60 / rate)
        hits = [(t + shift * (t >= 8), 1.0) for t in times]
        anchors = [] if anchor is None else [np.where(anchor == _BPMS, 0.40, 0.01)]
        return _divisions(
            [corr],
            anchors,
            _BPMS,
            [hits],
            corr,
            spectrum,
            maximum_filter1d(spectrum, size=5),
        )

    def test_grouping_requires_independent_accents(self):
        self.assertEqual(self.choose(300, (150, 100, 75)), ())
        self.assertEqual(self.choose(300, (150, 100, 75), accents=(100, 75)), ())
        self.assertEqual(self.choose(300, (150, 100, 75), accents=(100,)), (100, 150))
        self.assertEqual(self.choose(300, (150, 100, 75), accents=(75,)), (75, 150))

    def test_high_subdivision_requires_both_periods_and_stable_phase(self):
        self.assertEqual(self.choose(300, (150,), accents=(100,)), ())
        self.assertEqual(self.choose(300, (150, 100), accents=(100, 175)), ())
        self.assertEqual(self.choose(480, (160,)), ())
        self.assertEqual(self.choose(300, (150, 100), accents=(100,), anchor=85), ())
        self.assertEqual(self.choose(300, (150, 100), accents=(100,), shift=0.07), ())
        self.assertEqual(self.choose(640, (160, 80)), ())
        self.assertEqual(self.choose(480, (160, 120), accents=(120,)), ())

    def test_non_octave_pair_never_selects_a_grid(self):
        choices = self.choose(300, (150, 100), accents=(100,))
        self.assertEqual(set(choices), {100, 150})
        for evidence in (
            None,
            {"status": "agree", "bpm": 150},
            {"status": "different", "bpm": 95},
        ):
            result = Estimate(choices, evidence=evidence)
            self.assertIn(result.status, ("ambiguous", "conflicted"))
            self.assertIsNone(result.bpm)
            self.assertNotIn("downbeat_advice", result.summary())


class WeakSingletonTests(unittest.TestCase):
    def test_split_beat_and_supported_octave_keep_both_choices(self):
        from core.pulse import metrical_choice

        hits = [(0.1 + 0.25 * i, 0.5 if i % 2 else 1) for i in range(32)]
        corr = np.zeros_like(_BPMS)
        corr[_BPMS == 120] = 0.35
        corr[_BPMS == 60] = 0.25
        self.assertEqual(metrical_choice([corr], [hits], _BPMS, 120), (120, 60))
        steady = hits[::2]
        for cases in ([steady], [hits, steady], [], [hits[:6]]):
            self.assertEqual(metrical_choice([corr], cases, _BPMS, 120), (120,))
        corr[_BPMS == 60] = 0.10
        self.assertEqual(metrical_choice([corr], [hits], _BPMS, 120), (120,))
        corr[_BPMS == 60] = 0.55
        corr[_BPMS == 120] = 0.70
        self.assertEqual(metrical_choice([corr], [hits], _BPMS, 120), (120,))


class DrumSubdivisionTests(unittest.TestCase):
    @staticmethod
    def passage(bpm):
        hits = np.arange(0.1, 15.96, 15 / bpm)
        levels = [[1, 1, 1], [0.02, 0.15, 0.4], [0.10, 0.03, 1], [0.10, 0.2, 0.03]]
        bands = np.zeros((3, 1600))
        for i, t in enumerate(hits):
            p = round(t * 100)
            bands[:, p : p + 2] = np.asarray(levels[i % 4])[:, None]
        return [(t, 1.0) for t in hits], bands, 0.01

    def test_requires_distinct_bands_stable_pulse_and_no_opposing_anchor(self):
        from core.pulse import _drum_pairs

        hits, bands, dt = self.passage(120)
        h, other, _ = self.passage(130)
        self.assertEqual(_drum_pairs([hits], [(bands, dt)], [], _BPMS), (120, 60))
        for invalid in (
            np.zeros_like(bands),
            np.tile(bands[0], (3, 1)),
            np.vstack([bands[:2], other[2]]),
        ):
            self.assertEqual(_drum_pairs([hits], [(invalid, dt)], [], _BPMS), ())
        self.assertEqual(
            _drum_pairs([hits, h], [(bands, dt), (other, dt)], [], _BPMS), ()
        )
        anchors = [np.where(_BPMS == 103, 0.4, 0)]
        self.assertEqual(_drum_pairs([hits], [(bands, dt)], anchors, _BPMS), ())
        self.assertEqual(_drum_pairs([hits[::2]], [(bands, dt)], [], _BPMS), ())

    def test_only_retry_an_unknown_single_drum_and_require_every_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp).resolve() / "drums.wav"
            sr = 24000
            audio_io.write(path, np.zeros(54 * sr), sr, subtype="FLOAT")
            index = TrackIndex(path.parent)
            ok = self.passage(120)
            with (
                patch("tempo_estimate.events", return_value=[]),
                patch("tempo_estimate.runtime.beats", return_value=None),
                patch(
                    "core.pulse._novelty", side_effect=[ok, ok, ok, ok, None, ok]
                ) as probe,
            ):
                proposal = estimate(index)
                self.assertEqual(proposal.candidates, (120, 60))
                self.assertEqual(proposal.status, "ambiguous")
                self.assertIsNone(proposal.bpm)
                self.assertIsNone(proposal.downbeat)
                self.assertEqual(estimate(index).candidates, ())
                self.assertEqual(
                    [len(c.args[0]) for c in probe.call_args_list], [16 * sr] * 6
                )
            with (
                patch("tempo_estimate.events", return_value=[]),
                patch("tempo_estimate.runtime.beats", return_value=None),
                patch("tempo_estimate.flux_pairs") as retry,
                patch("tempo_estimate._candidates", return_value=(105,)),
            ):
                self.assertEqual(estimate(index).candidates, (105,))
                with patch("tempo_estimate.competing", return_value=True):
                    self.assertEqual(estimate(index).candidates, ())
                retry.assert_not_called()

    def test_superposed_broadband_clocks_do_not_count_as_independent_bands(self):
        from core.pulse import _drum_pairs

        sr = 24000
        rng = np.random.default_rng(12941)
        audio = np.zeros(16 * sr, dtype=np.float32)
        n = round(sr * 0.035)
        for bpm in (134.8765, 101.1422):
            for i, at in enumerate(np.arange(0.05, 15.9, 15 / bpm)):
                pos = round(at * sr)
                level = (1, 0.35, 0.6, 0.35)[i % 4]
                audio[pos : pos + n] += (
                    level * rng.standard_normal(n) * np.exp(-np.arange(n) / 150)
                )
        hits, bands, dt = _novelty(audio[:, None], sr)
        self.assertEqual(_drum_pairs([hits], [(bands, dt)], [], _BPMS), ())
