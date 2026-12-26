"""Separate a bleed path from independent performances and quiet unisons."""

import unittest
from dataclasses import replace
from unittest.mock import Mock, patch

import numpy as np

from core import mic_balance
from core.onsets import OnsetEvent, select
from models import drum_bleed


class Mono:
    channels = 1

    def __init__(self, y):
        self.data = y
        self.frames = len(y)

    def seek(self, t):
        self.start = t

    def read(self, n, **kw):
        return self.data[self.start : self.start + n, None]


def kit(rate, *, separate=False, with_hat=False):
    wave = np.zeros((3, 4 * rate), dtype="f")
    t = np.arange(round(0.08 * rate)) / rate

    def tone(hz):
        return np.sin(2 * np.pi * hz * t)

    kick = np.exp(-30 * t) * (0.6 * tone(80) + 0.15 * tone(178) + 0.1 * tone(500))
    snare = 0.3 * np.exp(-50 * t) * (tone(220) + 0.5 * tone(442))
    rows = []

    def mark(at, role, weak=False):
        tag = role + "1"
        rows.append(
            (
                tag,
                OnsetEvent(
                    at,
                    role,
                    0.3 if weak else 0.96,
                    0.92,
                    1.4,
                    (tag,),
                    "ghost" if weak else None,
                    True,
                    not weak,
                    0.001,
                ),
            )
        )

    for i in range(20):
        at = round((0.1 + 0.15 * i) * rate)
        frame = wave[:, at : at + len(t)]
        if i % 2:
            frame[1] += snare
            if not separate:
                frame[0] -= 0.04 * snare
            mark(at, "snare")
        else:
            frame[0] += kick
            mark(at, "kick")
            if not separate:
                frame[1] -= 0.04 * kick
            if i >= 14 or separate:
                # The last three kicks have a spill, an independent quiet drum,
                # then an editable stroke. The filter cannot demote the latter.
                if i == 16:
                    frame[1] += 0.12 * snare
                elif separate:
                    frame[1] += 0.03 * snare
                mark(at, "snare", i != 18)
        if with_hat and i % 2:
            later = at + round(0.09 * rate)
            cymbal = 0.3 * tone(8000) * np.exp(-50 * t)
            wave[2, later : later + len(t)] += cymbal
            if not separate:
                wave[:2, later : later + len(t)] += 0.01 * cymbal
            mark(later, "hat")
    streams = {"kick1": Mono(wave[0]), "snare1": Mono(wave[1])}
    if with_hat:
        streams["hat1"] = Mono(wave[2])
    return rows, streams


class MicBalance(unittest.TestCase):
    def test_post_onset_resonance_reuses_spectrum_and_keeps_model_bands(self):
        for rate in (44100, 48000):
            rows, streams = kit(rate, with_hat=True)
            samples = np.array([e.sample for _, e in rows] * 3)
            mics = list(streams.values())
            before = mic_balance._energy(mics, samples, rate)
            shell = np.empty((len(samples), 3, 2), dtype="f")
            with patch.object(
                mic_balance.fft, "rfft", wraps=mic_balance.fft.rfft
            ) as fft:
                after = mic_balance._energy(mics, samples, rate, shell)
                self.assertEqual(fft.call_count, 3 * 3 * 2)
            for a, b in zip(before, after, strict=True):
                np.testing.assert_array_equal(a, b)
            self.assertTrue(np.isfinite(shell).all())
            self.assertTrue(np.all(shell[:, :, 1] >= shell[:, :, 0] - 1e-8))
            np.testing.assert_array_equal(shell[0], shell[2 * len(rows)])

    def test_dim_body_needs_one_louder_witness_and_relative_loss(self):
        which = np.tile(np.arange(3), 10)
        power = np.full((30, 3, 7), 0.001, dtype="f")
        shell = np.full((30, 3, 2), 0.001, dtype="f")
        shell[:, :, 1] = 0.007
        eligible = np.arange(30) < 3
        # Low end, shell, air are all missing on their own quiet mics.
        power[0, 0] *= 0.01
        power[1, 1] *= 0.01
        power[1, 1, 1:3] *= 0.1
        shell[1, 1] = [0.000001, 0.0001]
        power[2, 2] *= 0.01
        power[2, 2, -1] = 1e-7

        def vote():
            return np.flatnonzero(
                mic_balance._off_axis(power, shell, which, eligible)
            ).tolist()

        self.assertEqual(vote(), [0, 1, 2])
        # Different witnesses for bass and full-band level do not count.
        power[0, 1] = 0
        power[0, 1, 0] = 0.00005
        power[0, 2, 0] = 0.000001
        self.assertEqual(vote(), [1, 2])
        # Uniform gain loss cannot establish a missing shell resonance.
        shell[:, 1, 0] = 0.000001
        self.assertEqual(vote(), [2])
        # A quiet foot closure can still be the brightest source.
        power[2, :2, -1] = 3e-7
        self.assertEqual(vote(), [])

    def test_off_axis_runs_after_vote_and_cannot_veto_unisons_or_edits(self):
        rows, streams = kit(44100, with_hat=True)
        for i in (0, 1, 2, 4):
            tag, e = rows[i]
            rows[i] = (tag, replace(e, editable=False))
        old = rows.copy()

        def model(*args):
            mask = args[-2]
            self.assertEqual(np.flatnonzero(mask).tolist(), [0])
            mask[1] = True

        def screen(power, shell, which, eligible):
            # The first DSP exclusion is absent. Model decisions do not
            # change the reference population, only the allowed targets.
            self.assertEqual(len(power), len(rows) - 1)
            self.assertEqual(eligible[:4].tolist(), [False, False, False, True])
            return eligible

        idx = np.arange(len(rows))
        with (
            patch.object(mic_balance, "_coupled", return_value=np.ones(3, dtype=bool)),
            patch.object(mic_balance, "_suspect", return_value=idx == 0),
            patch.object(mic_balance, "_independent", return_value=idx == 2),
            patch.object(mic_balance, "_model_review", side_effect=model),
            patch.object(mic_balance, "_off_axis", side_effect=screen) as extra,
        ):
            mic_balance.review(rows, streams, 44100)
        extra.assert_called_once()
        self.assertEqual(rows[2:4], old[2:4])
        for i in (0, 1, 4):
            e = rows[i][1]
            self.assertEqual(e.sample, old[i][1].sample)
            self.assertTrue(e.guard_neighbors and e.protected)
            self.assertFalse(e.editable)
            self.assertEqual(e.articulation, "bleed")

    def test_a_gated_mic_cannot_be_assumed_to_receive_continuous_spill(self):
        rate = 44100
        rows, streams = kit(rate)
        start = rows[0][1].sample
        streams["snare1"].data[start : start + round(0.08 * rate)] = 0
        before = rows.copy()
        mic_balance.review(rows, streams, rate)
        self.assertEqual(rows, before)

    def test_large_take_keeps_dsp_and_reports_skipped_model(self):
        rows, streams = kit(44100, with_hat=True)
        dsp = rows.copy()
        with patch("models.registry.active", return_value={}):
            mic_balance.review(dsp, streams, 44100)
        evidence = {}
        with (
            patch("models.registry.active", return_value={"drums": "pin"}),
            patch.object(drum_bleed, "MAX_ROWS", 3),
            patch("models.runtime.infer") as infer,
        ):
            mic_balance.review(rows, streams, 44100, evidence)
        self.assertEqual(rows, dsp)
        self.assertEqual(evidence["drums"]["status"], "dsp_fallback")
        infer.assert_not_called()

    def test_only_spill_demoted_and_all_frames_still_protected(self):
        for rate in (32000, 32021, 44100, 48000, 96000):
            for gain in (0.25, -1.5):
                with self.subTest(rate=rate, gain=gain):
                    rows, streams = kit(rate)
                    streams["snare1"].data *= gain
                    before = [e for _, e in rows]
                    mic_balance.review(rows, streams, rate)
                    after = [e for _, e in rows]
                    self.assertEqual(len(select(after, "normal")), len(before) - 1)
                    self.assertEqual(
                        [e.sample for e in after if e.articulation == "bleed"],
                        [round(2.2 * rate)],
                    )
                    self.assertEqual(
                        [e.sample for e in select(after, "protect")],
                        [e.sample for e in before],
                    )
                    self.assertEqual(select(after, "edit"), select(before, "edit"))
                    self.assertEqual(
                        [e.sample for e in after if e.articulation == "ghost"],
                        [round(2.5 * rate)],
                    )
                    self.assertEqual(
                        [e.sources for e in after], [e.sources for e in before]
                    )

    def test_no_implicit_runtime_or_veto_on_isolation_or_short_paths(self):
        for mode in ("isolated", "short", "duplicate", "stereo", "low_rate"):
            rate = 24000 if mode == "low_rate" else 44100
            rows, streams = kit(rate, separate=mode == "isolated")
            if mode == "short":
                rows = rows[-8:]
            if mode == "duplicate":
                streams["kick2"] = streams["kick1"]
            if mode == "stereo":
                streams["kick1"].channels = 2
            with self.subTest(mode=mode), patch("models.runtime.infer") as infer:
                old = rows.copy()
                mic_balance.review(rows, streams, rate)
                self.assertEqual(rows, old)
                infer.assert_not_called()

    def test_no_pack_ever_vetoes_an_editable_or_confirmed_unison(self):
        for enabled in (False, True):
            rows, streams = kit(44100, with_hat=True)
            before = [e for _, e in rows]
            evidence = {}
            with (
                patch(
                    "models.registry.active",
                    return_value={"drums": "pin"} if enabled else {},
                ),
                patch("models.runtime.infer") as infer,
            ):
                infer.side_effect = lambda _, matrix, rate: list(range(len(matrix)))
                mic_balance.review(rows, streams, 44100, evidence)
                self.assertEqual(infer.call_count, int(enabled))
            after = [e for _, e in rows]
            self.assertEqual(select(after, "edit"), select(before, "edit"))
            self.assertEqual(
                [e.sample for e in after if e.articulation == "ghost"],
                [round(2.5 * 44100)],
            )
            if enabled:
                self.assertEqual(
                    evidence, {"drums": {"pack": "drums", "status": "evidence"}}
                )
            else:
                self.assertFalse(evidence)

    def test_drum_model_uses_strict_consensus_and_rejects_invalid_tensors(self):
        rows = np.zeros((4, drum_bleed.WIDTH), dtype="f")
        session = Mock()
        session.run.return_value = [np.array([[-3.01], [-3.0], [-2.99], [5.0]])]
        self.assertEqual(drum_bleed.analyze(session, rows.ravel(), 44100), [0])
        for invalid in [np.zeros(4), np.ones((3, 1)), np.full((4, 1), np.nan)]:
            session.run.return_value = [invalid]
            with self.assertRaises(ValueError):
                drum_bleed.analyze(session, rows.ravel(), 44100)
        with self.assertRaises(ValueError):
            drum_bleed.analyze(session, rows.ravel()[1:], 44100)


if __name__ == "__main__":
    unittest.main()
