"""Keep stereo channels visible and only reuse unchanged measurements."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from scipy import fft, signal

from analyze import _phase_peers, analyze, attack_cache, events, phase, phase_rows
from studio import audio_io


class Screening(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.rate = 44100
        self.tone = np.sin(2 * np.pi * np.arange(self.rate) * 80 / self.rate) * 0.2
        self.main = self.root / "kick.wav"
        self.other = self.root / "pair.wav"
        audio_io.write(self.main, self.tone, self.rate)
        audio_io.write(self.other, np.column_stack([self.tone, -self.tone]), self.rate)

    def test_strength_is_bit_exact_against_full_spectrum(self):
        # Compare the signal before peak thresholds or output rounding. Include
        # bin-aligned band edges and stereo channels with different energy.
        rng = np.random.default_rng(848)
        # Include single batches, partial batches, and a stereo transform
        # split in the middle of a frame by the two FFT workers.
        for rate, channels, frames in [
            (44100, 1, 493),
            (48000, 2, 493),
            (44100, 2, 5091),
            (48000, 1, 4096),
            (48000, 1, 4097),
            (48000, 2, 4097),
            (16000, 1, 2057),
            (96000, 2, 17),
        ]:
            hop = round(rate * 0.002)
            width = 8 * hop
            size = (frames - 1) * hop + width
            data = rng.uniform(-0.2, 0.2, size=(size, channels))
            audio_io.write(self.main, data, rate, subtype="PCM_24")
            x = audio_io.read(self.main, dtype="float32", always_2d=True)[0]
            windows = np.lib.stride_tricks.sliding_window_view(x, width, axis=0)[::hop]
            spectrum = np.abs(
                fft.rfft(windows * np.hanning(width).astype("f"), workers=2)
            ).mean(axis=1)
            freq = np.fft.rfftfreq(width, 1 / rate)
            for role, low, high in [
                ("kick", 40, 4200),
                ("snare", 500, 8500),
                ("oh", 7500, 16000),
            ]:
                band = np.sqrt(spectrum[:, (freq >= low) & (freq <= high)])
                strength = np.maximum(band[3:] - band[:-3], 0).sum(1)
                with (
                    self.subTest(
                        rate=rate, role=role, channels=channels, frames=frames
                    ),
                    patch(
                        "analyze.signal.find_peaks", wraps=signal.find_peaks
                    ) as peaks,
                ):
                    events(self.main, role)
                    peaks.assert_called_once()
                    actual = peaks.call_args.args[0]
                    self.assertEqual(actual.dtype, strength.dtype)
                    self.assertEqual(actual.tobytes(), strength.tobytes())

    def test_short_spectrum_matches_unpruned_peaks(self):
        from core.flux import _retained_jumps, evidence

        rng = np.random.default_rng(663)
        for rate in (22050, 32000, 44100, 48000, 96000):
            step = round(0.002 * rate)
            for channels in (1, 2):
                x = rng.normal(size=(rate, channels)).astype("f")
                for count in (7, 90, 167, 293):
                    peaks = np.arange(count)
                    floor = rng.uniform(size=count).astype("f")
                    keep = floor > 0.8
                    keep[-1] = True
                    _contrast, jumps = evidence(x, step, rate, 500, 8500, floor, peaks)
                    actual = _retained_jumps(x, step, rate, 500, 8500, peaks, keep)
                    np.testing.assert_array_equal(actual, jumps[keep])

    def test_grouped_polarity_matches_per_pair_before_rounding(self):
        rng = np.random.default_rng(931)
        third = self.root / "stereo.wav"
        audio_io.write(
            third, rng.normal(0, 0.1, (self.rate, 2)), self.rate, subtype="FLOAT"
        )
        band = [45, 115]
        times = np.linspace(-0.12, 1.05, 39)
        for p, peers in (
            (self.main, ((self.other, "oh1"), (third, "room1"))),
            (self.other, ((third, "oh1"), (self.main, "room1"))),
        ):
            with patch("analyze.phase_stats", side_effect=lambda values: [values]):
                data = _phase_peers(p, peers, times, band, self.rate, "kick1")
                sequential = {}
                for q, name in peers:
                    for row in phase_rows(p, q, times, band, self.rate, "kick1", name):
                        sequential.setdefault(tuple(row[:2]), row)
                self.assertEqual(data, list(sequential.values()))

    def test_stereo_cancellation(self):
        band = [45, 115]
        rows = phase_rows(
            self.main, self.other, [0, 0.2, 0.9], band, self.rate, "kick1", "oh1"
        )
        self.assertEqual(
            [r[:2] for r in rows],
            [["kick1", "oh1.L"], ["kick1", "oh1.R"], ["oh1.L", "oh1.R"]],
        )
        self.assertEqual([r[-1] for r in rows], [0, 2, 2])
        self.assertLess(rows[0][-2], -20)
        self.assertGreater(rows[1][-2], 20)
        self.assertEqual(
            phase(self.main, self.main, [0.2, 0.9], band, self.rate), rows[0][3:]
        )
        self.assertEqual(phase(self.main, self.main, [], band, self.rate), [0, None, 0])

    def test_per_connection_cache_and_changed_input(self):
        cache = attack_cache()
        cfg = self.root / "drums.json"

        def screen(index, bpm, measure):
            cfg.write_text(
                json.dumps(
                    {
                        "tracks": {"kick": [self.main.name], "lead": [self.other.name]},
                        "downbeat_sec": 0,
                        "bpm": bpm,
                    }
                )
            )
            out = self.root / str(index)
            analyze(cfg, out, cache=measure)
            return (out / "hits.csv").read_text()

        with (
            patch("analyze.events", return_value=[(0.5, 1.0)]) as detect,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertNotEqual(screen(1, 120, cache), screen(2, 60, cache))
            self.assertEqual(detect.call_count, 2)
            audio_io.write(self.other, self.tone, self.rate)
            screen(3, 60, cache)
            self.assertEqual(detect.call_count, 3)
            screen(4, 60, attack_cache())
            self.assertEqual(detect.call_count, 5)

    def test_polarity_reused_only_for_same_probes_and_recordings(self):
        cache = attack_cache()
        cfg = self.root / "drums.json"

        def run(name, bpm, *, measure=cache, window=None, **settings):
            cfg.write_text(
                json.dumps(
                    {
                        "tracks": {"kick": [self.main.name], "oh": [self.other.name]},
                        "bpm": bpm,
                        "downbeat_sec": 0,
                        **settings,
                    }
                )
            )
            out = self.root / name
            analyze(cfg, out, cache=measure, window=window, announce=False)
            return json.loads((out / "summary.json").read_text())["polarity"]

        with (
            patch("analyze.events", return_value=[(0.15, 1.0), (0.55, 1.0)]),
            patch("analyze.phase_rows", wraps=phase_rows) as compare,
        ):
            whole = run("first", 72)
            self.assertEqual(whole[0][3], 2)
            self.assertEqual(run("second", 144), whole)
            self.assertEqual(compare.call_count, 1)
            mapped = run(
                "offset", 72, tempoChanges=["1:72:4/4"], downbeatFrame=self.rate // 2
            )
            self.assertEqual(mapped[0][3], 1)
            self.assertEqual(run("window", 72, window=(0, self.rate)), whole)
            self.assertEqual(run("new", 72, measure=attack_cache()), whole)
            self.assertEqual(compare.call_count, 4)
            replacement = self.root / "replacement.wav"
            audio_io.write(
                replacement, np.column_stack([-self.tone, self.tone]), self.rate
            )
            replacement.replace(self.other)
            self.assertNotEqual(run("changed", 144), whole)
            self.assertEqual(compare.call_count, 5)
            audio_io.write(replacement, -self.tone, self.rate)
            replacement.replace(self.main)
            self.assertEqual(run("restored", 144), whole)
            self.assertEqual(compare.call_count, 6)

    def test_polarity_batches_preserve_independent_hit_boundaries(self):
        band = [45, 115]
        hits = [0.0, 0.9, 0.2, 0.6, 0.4, 0.99]
        single = phase_rows(
            self.main, self.other, hits, band, self.rate, "kick1", "oh1"
        )
        many = phase_rows(
            self.main, self.other, hits * 13, band, self.rate, "kick1", "oh1"
        )
        for row, repeated in zip(single, many, strict=True):
            self.assertEqual(repeated, [*row[:3], row[3] * 13, row[4], row[5] * 13])

    def test_polarity_before_rounding_matches_individual_probes(self):
        rng = np.random.default_rng(941)
        stereo = rng.uniform(-0.2, 0.2, size=(self.rate, 2))
        audio_io.write(self.other, stereo, self.rate, subtype="FLOAT")
        times = np.linspace(0.025, 0.88, 35)

        def raw(hits):
            return phase_rows(
                self.main, self.other, hits, [45, 115], self.rate, "kick1", "oh1"
            )

        with patch("analyze.phase_stats", side_effect=lambda values: [values]):
            singles = [raw([t]) for t in times]
            batch = raw(times)
        for i, row in enumerate(batch):
            expected = np.array([single[i][3][0] for single in singles])
            self.assertEqual(np.asarray(row[3]).tobytes(), expected.tobytes())
