"""Synthetic pulse checks for a single stem and for aligned multitracks."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from analyze import events
from studio import audio_io
from tempo_estimate import estimate
from track_index import TrackIndex, identity

RATE = 24000


def phrase(times, hz=440, duration=16):
    signal = np.zeros(duration * RATE, dtype="float32")
    t = np.arange(RATE // 8) / RATE
    note = 0.5 * np.sin(2 * np.pi * hz * t) * np.exp(-32 * t)
    for at in times:
        frame = round(at * RATE)
        if 0 <= frame <= len(signal) - len(note):
            signal[frame : frame + len(note)] += note
    return signal


class TempoTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.rng = np.random.default_rng(507)

    def write(self, name, samples):
        path = self.root / (name + ".wav")
        audio_io.write(path, samples, RATE, subtype="FLOAT")
        return path

    def test_model_double_time_never_resolves_metrical_choice(self):
        self.write("Drums", phrase(np.arange(0.31, 16, 60 / 72)))
        with (
            patch("models.registry.active", return_value={"small": "digest"}),
            patch(
                "models.runtime.infer",
                return_value={"bpm": 142.86, "beats": [0.5], "downbeats": [0.5]},
            ),
        ):
            result = estimate(TrackIndex(self.root))
        self.assertIsNone(result.bpm)
        self.assertCountEqual(result.candidates, [72, 144])
        self.assertEqual(
            result.summary()["model_evidence"]["beats"]["status"], "half_double"
        )

    def test_single_instrument_and_opposite_polarity_stereo(self):
        for name, tempo, hz in [("Guitar DI", 97.5, 330), ("Bass", 120, 82)]:
            with self.subTest(name):
                signal = phrase(np.arange(0.31, 16, 60 / tempo), hz)
                if name == "Guitar DI":
                    signal = np.column_stack([signal, -signal])
                path = self.write(name, signal)
                guess = estimate(TrackIndex(self.root))
                self.assertEqual(guess.sources, (identity(path),))
                self.assertEqual(guess.summary()["status"], "suggested")
                self.assertEqual(guess.bpm, tempo)
                path.unlink()

    def test_kit_and_band_with_eighth_notes_duplicate_mics_and_loose_starts(self):
        beats = np.arange(0.33, 16, 0.5)
        kick = phrase(beats[::2] + self.rng.normal(0, 0.009, len(beats) // 2), 120)
        snare = phrase(beats[1::2] + self.rng.normal(0, 0.01, len(beats) // 2), 1000)
        self.write("Kick In", kick)
        self.write("Kick Out", np.roll(kick, 36))
        self.write("Snare", snare)
        self.write("Hat", phrase(np.arange(0.33, 16, 0.25), 8900))
        self.assertEqual(estimate(TrackIndex(self.root)).bpm, 120)
        self.write("Bass", phrase(beats + 0.02, 90))
        self.write("Gtr DI", phrase(np.arange(0.31, 16, 0.25), 440))
        self.assertEqual(estimate(TrackIndex(self.root)).bpm, 120)

    def test_long_intro_checks_three_bounded_passages_and_reports_half_time(self):
        track = phrase(np.arange(56, 440, 60 / 72), duration=440)
        self.write("Drums", track)
        with patch("tempo_estimate.events", wraps=events) as detector:
            result = estimate(TrackIndex(self.root))
        self.assertEqual(result.summary()["status"], "ambiguous")
        self.assertIsNone(result.bpm)
        self.assertCountEqual(result.candidates, [72, 144])
        spans = [call.kwargs["window"] for call in detector.call_args_list]
        self.assertEqual(len(spans), 3)
        self.assertTrue(all(end - start <= 16 * RATE for start, end in spans))
        self.assertGreater(spans[-1][0], 300 * RATE)
        self.write("Drums", phrase(np.arange(0.3, 16, 60 / 144)))
        self.assertCountEqual(estimate(TrackIndex(self.root)).candidates, [72, 144])

    def test_missing_evidence_and_conflicting_sections_need_user_tempo(self):
        (self.root / "bad.wav").write_bytes(b"not a WAV")
        for samples in (
            np.zeros(RATE * 9),
            phrase([1, 2, 3]),
            phrase(np.arange(0.05, 3, 0.25), duration=3),
            self.rng.normal(0, 0.02, RATE * 16),
            np.sin(2 * np.pi * 440 * np.arange(16 * RATE) / RATE),
            np.concatenate([phrase(np.arange(0.1, 16, 60 / b)) for b in (90, 120, 98)]),
        ):
            self.write("Unknown", samples)
            self.assertEqual(
                estimate(TrackIndex(self.root)).summary(),
                {"status": "unknown", "bpm": None, "candidates": []},
            )

    def test_past_the_first_inventory_page_reads_at_most_six_tracks(self):
        for n in range(36):
            self.write(f"{n:02} channel", np.zeros(6 * RATE))
        drum = self.write("Snare", phrase(np.arange(0.1, 16, 0.5), 940))
        index = TrackIndex(self.root)
        self.assertEqual(index.compact()["next"], 32)
        result = estimate(index)
        self.assertEqual(len(result.sources), 6)
        self.assertIn(identity(drum), result.sources)
        self.assertEqual(result.bpm, 120)

    def test_replacement_while_sampling_invalidates_tempo(self):
        track = self.write("Guitar", phrase(np.arange(0.1, 16, 0.5)))

        def replace(*args, **kwargs):
            hits = events(*args, **kwargs)
            track.write_bytes(b"another take")
            return hits

        with patch("tempo_estimate.events", side_effect=replace):
            self.assertEqual(estimate(TrackIndex(self.root)).candidates, ())
