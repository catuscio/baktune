"""Test beat model boundaries without a runtime, checkpoints or network."""

import unittest

import numpy as np

from models.beat_this import WIDTH, analyze, logmel, predict


class Echo:
    def run(self, outputs, feeds):
        return feeds["logmel"][:, :, :2].transpose(2, 0, 1)


class BeatTests(unittest.TestCase):
    def test_fft_slabs_match_full_projection_with_single_row_tail(self):
        from scipy import fft, signal

        from models.beat_this import RATE, _filters

        rng = np.random.default_rng(846)
        weights = signal.windows.hann(1024, sym=False).astype("f")
        for count in (1, 127, 128, 129, 256, 257, WIDTH + 1, 2 * WIDTH + 1):
            x = rng.standard_normal(max(1, (count - 1) * 441), dtype="f")
            rate = RATE * 2 if count > WIDTH + 1 else RATE
            samples = np.repeat(x, 2) if rate != RATE else x
            if rate != RATE:
                x = signal.resample_poly(samples, 1, 2)
            frames = np.lib.stride_tricks.sliding_window_view(
                np.pad(x, 512, mode="reflect"), 1024
            )[::441]
            expected = []
            for i in range(0, count, WIDTH):
                mag = abs(fft.rfft(frames[i : i + WIDTH] * weights, norm="ortho"))
                with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
                    expected.append(np.log1p(1000 * (mag @ _filters())))
            self.assertEqual(
                logmel(samples, rate).tobytes(), np.vstack(expected).tobytes()
            )

    def test_plateaus_preserve_exact_midpoint_and_frame_clock(self):
        from models.beat_this import _peaks

        # Left and right boundary runs, isolated frames and an interior plateau.
        scores = np.full(35, -1.0)
        scores[:2] = scores[8] = scores[16:20] = scores[-3:] = 2
        np.testing.assert_array_equal(_peaks(scores), np.array([0.5, 8, 17.5, 33]) / 50)
        np.testing.assert_array_equal(_peaks(np.ones(4)), [0.03])
        np.testing.assert_array_equal(_peaks(np.zeros(4)), [])

    def test_phase_fit_matches_complex_reference_on_irregular_peaks(self):
        from unittest.mock import patch

        from models.beat_this import _clock_fit

        rng = np.random.default_rng(7193)
        for n in (8, 32, 180):
            times = np.arange(n) * 0.49 + rng.uniform(0, 0.061, n)
            strength = rng.normal(2.4, 1.7, n)
            actual = _clock_fit(times, strength, n * 0.49)
            with (
                patch.object(np, "cos", lambda x: np.exp(1j * x).real),
                patch.object(np, "sin", lambda x: np.exp(1j * x).imag),
            ):
                expected = _clock_fit(times, strength, n * 0.49)
            self.assertIsNotNone(expected)
            np.testing.assert_array_equal(actual, expected)

    def test_discard_borders_preserve_frame_clock(self):
        for n in (1, 1400, 1488, 1489, 3250, 1488 * 4):
            spect = np.random.default_rng(n).random((n, 128), dtype="f")
            np.testing.assert_array_equal(predict(Echo(), spect), spect[:, :2].T)

    def test_resampling_and_silence(self):
        for rate in (24000, 22050, 44100, 48000):
            mel = logmel(np.zeros(rate), rate)
            self.assertEqual(mel.shape, (51, 128))
            self.assertFalse(mel.any())

    def test_downbeat_support_and_time(self):
        class Pulse:
            def run(self, outputs, feeds):
                data = np.zeros((2, 1, WIDTH))
                data[0, 0, 6::25] = 1
                data[1, 0, [7, 16, 107]] = 1
                return data

        result = analyze(Pulse(), np.zeros(3 * 22050), 22050)
        self.assertEqual(
            result, {"bpm": 120, "beats": [0, 0.5, 1, 1.5, 2, 2.5], "downbeats": [0, 2]}
        )

    def test_invalid_output(self):
        class Broken:
            def run(self, outputs, feeds):
                return np.full((2, 1, WIDTH), np.nan)

        with self.assertRaises(ValueError):
            analyze(Broken(), np.zeros(100), 22050)


class BeatIntervalTests(unittest.TestCase):
    def test_frame_quantization_and_dropped_beat_leave_markers_intact(self):
        from models.beat_this import _tempo

        frames = np.rint(np.arange(25) * 50 * 60 / 144)
        times = frames / 50
        self.assertEqual(round(60 / np.median(np.diff(times)), 2), 142.86)
        before = times.copy()
        self.assertEqual(_tempo(times), 144)
        np.testing.assert_array_equal(times, before)
        self.assertAlmostEqual(_tempo(np.delete(times, 12)), 144, delta=0.4)

    def test_sparse_and_unsupported_intervals_retain_median(self):
        from models.beat_this import _tempo

        self.assertIsNone(_tempo([0.0, 0.5, 1.0]))
        self.assertIsNone(_tempo([0.0, 0.1, 0.2, 0.3]))
        self.assertIsNone(_tempo([0.0, 4.0, 8.0, 12.0]))
        sparse = np.cumsum([0.0, 0.42, 0.42, 0.40, 0.42, 0.40, 0.42, 0.42])
        self.assertEqual(_tempo(sparse), 142.86)
        unstable = np.cumsum([0.0] + [0.2] * 5 + [0.5] * 5 + [0.52] * 3 + [0.8] * 5)
        self.assertEqual(_tempo(unstable), 120)

    def test_constant_half_time_is_not_rescaled(self):
        from models.beat_this import _tempo

        for bpm in (72, 144):
            beats = np.arange(16) * 60 / bpm
            self.assertEqual(_tempo(beats), bpm)


class EnsembleTests(unittest.TestCase):
    def test_recover_only_supported_pulses_and_never_move_a_peak(self):
        from models.beat_this import _paired_markers

        # One weak peak supported by just one network, one jointly absent
        # peak, one isolated extra and a real slightly late note.
        small = np.full((2, 801), -9.0, dtype="f")
        small[0, ::25] = 6
        small[1, ::100] = 7
        small[0, 100] = -9
        small[0, 102] = 6
        small[0, 313] = 1
        full = small.copy()
        small[0, 225] = 1
        full[0, 225] = -2
        small[0, 375] = full[0, 375] = -0.5
        beats, downbeats = _paired_markers(small, full, 16)
        expected = np.arange(32) / 2
        expected[4] = 2.04
        np.testing.assert_array_equal(beats, expected[expected != 7.5])
        self.assertEqual(downbeats, [0, 2.04, 4, 6, 8, 10, 12, 14])

    def test_blank_heads_cannot_create_bar_or_beat_evidence(self):
        from models.beat_this import _paired_markers

        scores = np.zeros((2, 801), dtype="f")
        beats, downs = _paired_markers(scores, scores, 16)
        self.assertEqual((beats.tolist(), downs), ([], []))
        scores[0, ::25] = 8
        beats, downs = _paired_markers(scores, scores, 16)
        self.assertEqual((len(beats), downs), (32, []))

    def test_short_passage_preserves_merged_peaks_and_rejects_endpoint(self):
        from models.beat_this import _paired_markers

        scores = np.full((2, 101), -7.0, dtype="f")
        scores[0, ::25] = 4
        scores[1, [1, 99]] = 6
        beats, downs = _paired_markers(scores, scores, 2)
        self.assertEqual((beats.tolist(), downs), ([0, 0.5, 1, 1.5], [0]))

    def test_sequential_sessions_share_features_and_fail_together(self):
        from unittest.mock import patch

        from models import beat_this

        audio = np.zeros(3 * 22050, dtype="f")
        with (
            patch.object(beat_this, "logmel", wraps=beat_this.logmel) as front,
            patch.object(beat_this, "predict", wraps=predict) as passes,
        ):
            keys = []

            def open_session(key):
                keys.append(key)
                return Echo()

            out = beat_this.ensemble(open_session, audio, 22050)
            self.assertEqual(keys, ["small", "full"])
            self.assertEqual(out, {"beats": [], "bpm": None, "downbeats": []})
            front.assert_called_once()
            self.assertIs(
                passes.call_args_list[0].args[1], passes.call_args_list[1].args[1]
            )

            def unavailable(key):
                if key == "full":
                    raise ValueError("Missing second model")
                return Echo()

            with self.assertRaisesRegex(ValueError, "Missing second model"):
                beat_this.ensemble(unavailable, audio, 22050)

    def test_worker_rechecks_ensemble_consent_between_sessions(self):
        import os
        import sys
        from pathlib import Path
        from unittest.mock import Mock, patch

        import model_inference as worker
        from models import beat_this, registry

        runtime = Mock()
        runtime.InferenceSession.return_value = Echo()

        def module(name):
            if name == "models.beat_this":
                return beat_this
            self.assertEqual(name, "onnxruntime")
            runtime.__file__ = str(Path(sys.path[0]) / "__init__.py")
            return runtime

        enabled = {"ensemble": "verified"}
        with (
            patch.dict(os.environ),
            patch.object(sys, "path", sys.path.copy()),
            patch.object(registry, "active", side_effect=[enabled, enabled, {}]),
            patch.object(registry, "supported", return_value=True),
            patch.object(registry, "location", return_value=Path("test-only")),
            patch.object(registry, "verified", return_value=b"test") as read,
            patch.object(worker, "unpack"),
            patch.object(worker, "import_module", side_effect=module),
            self.assertRaisesRegex(ValueError, "Unavailable"),
        ):
            worker.run("ensemble", 22050, np.zeros(22050))
        self.assertEqual(runtime.InferenceSession.call_count, 1)
        self.assertEqual(
            [c.args[1] for c in read.call_args_list],
            [registry.PACKS[k] for k in ("runtime", "small")],
        )


class EnsembleTempoTests(unittest.TestCase):
    def test_steady_frame_clock_with_missing_beats_and_pickup(self):
        from models.beat_this import _tempo, steady_tempo

        beats = np.rint(np.arange(0.16, 16, 60 / 117) * 50) / 50
        beats = np.delete(beats, 6)
        before = beats.copy()
        bpm = _tempo(beats)
        self.assertAlmostEqual(steady_tempo(beats, bpm), 117, places=2)
        self.assertNotEqual(steady_tempo(beats, bpm), bpm)
        np.testing.assert_array_equal(beats, before)

    def test_no_new_rate_or_large_change_on_sparse_free_or_offbeat_playing(self):
        from models.beat_this import steady_tempo

        regular = np.arange(32) * 0.5
        self.assertIsNone(steady_tempo(regular, None))
        for markers in (
            regular[:11],
            regular / 4,
            np.cumsum(np.linspace(0.48, 0.52, 32)),
            regular + np.resize([0, 0.11, 0, -0.08], 32),
            regular * 1.02,
            np.r_[regular[:16], 8 + np.arange(16) * 0.42],
        ):
            self.assertEqual(steady_tempo(markers, 119.8), 119.8)
