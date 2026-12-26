"""Synthetic checks for the finger-bass timing and body clocks."""

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import performance_analysis as screen
from core import quantize
from core.bass_contact import contacts, guard
from studio import audio_io


def passage(rate):
    x = np.zeros(4 * rate)
    t = np.arange(round(0.7 * rate)) / rate
    for i in range(1, 11):
        a = round(0.3 * i * rate)
        phase = 2 * np.pi * (55, 82, 92)[i % 3] * t
        x[a : a + len(t)] += (
            0.6
            * (np.sin(phase) + 0.04 * np.sin(30 * phase))
            * np.exp(-8 * t)
            * np.minimum(1, t / 0.02)
            * np.minimum(1, (0.7 - t) / 0.1)
        )
    return x


class BassContact(unittest.TestCase):
    def test_repeated_innovation_midpoint_and_silence(self):
        for rate in (8000, 16000, 24000, 44100, 48000, 96000, 192000, 384000):
            with self.subTest(rate=rate):
                x = np.zeros(2 * rate)
                starts = np.arange(1, 6) * round(0.3 * rate)
                body = starts + round(0.012 * rate)
                t = np.arange(round(0.2 * rate)) / rate
                for i in starts:
                    x[i : i + len(t)] = np.sin(2 * np.pi * 94 * t) * np.exp(-10 * t)
                q = contacts(np.column_stack((-0.25 * x, x)), rate, body.tolist())
                np.testing.assert_allclose((q - starts) * 1000 / rate, 6, atol=0.15)
                self.assertEqual(
                    contacts(x[:, None], rate, body[:2].tolist()), body[:2].tolist()
                )
                self.assertEqual(
                    contacts(np.zeros_like(x[:, None]), rate, body.tolist()),
                    body.tolist(),
                )

    def test_keep_slow_short_competing_and_edge_cases(self):
        r = 24000
        p = r
        q = p - 120
        env = np.ones(400)

        def run(pos, alt, slot=lambda t: False):
            return guard(pos, alt, env, r, 0, slot)

        self.assertEqual(run([p], [q]), [q])
        self.assertEqual(run([p], [q], lambda t: t < p), [p])
        self.assertEqual(run([p, p + 1250], [q, p + 1250]), [p, p + 1250])
        self.assertEqual(run([p - 2400, p], [p - 2400, q]), [p - 2400, p])
        self.assertEqual(run([2 * r - 240], [2 * r - 360]), [2 * r - 240])
        env[206] = 2  # Peak 30 ms after the body but 35 ms after the contact.
        self.assertEqual(run([p], [q]), [p])

    def test_shared_absolute_origin_map_and_no_public_fields(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        rate = 24000
        signal = passage(rate)
        for name in ("a.wav", "b.wav"):
            audio_io.write(root / name, signal, rate, subtype="PCM_24")
        args = (root / "a.wav", 100, None, "bass", "finger")
        body = screen._measure(*args, as_reference=True)[0]
        origins = {}
        p, en, v = screen._measure(*args, origins=origins)
        self.assertEqual(len(p), len(body))
        self.assertTrue(origins)
        self.assertEqual(body, [origins.get(i, i) for i in p])
        self.assertTrue(all(0 < j - i <= rate * 0.008 for i, j in origins.items()))
        self.assertLess(
            np.mean(abs(np.array(p) - np.arange(1, 11) * 7200)),
            np.mean(abs(np.array(body) - np.arange(1, 11) * 7200)),
        )
        old = (body, en, v)
        new = (p, en, v)

        def decisions(data):
            rows, _ = screen._measurements(
                data,
                [],
                "bass",
                rate,
                len(signal),
                100,
                None,
                len(signal),
                start=0,
                style="finger",
            )
            return [(r["editable"], r["flags"], r["articulation"]) for r in rows]

        self.assertEqual(decisions(old), decisions(new))
        config = root / "config.json"
        config.write_text(
            json.dumps(
                {
                    "instrument": "bass",
                    "tracks": {"bass": ["a.wav"], "reference": ["b.wav"]},
                    "bpm": 100,
                }
            )
        )
        with (
            patch.object(quantize, "plan", wraps=quantize.plan) as plan,
            patch("models.registry.active", return_value={}),
        ):
            screen.analyze(config, root / "out")
        self.assertEqual(plan.call_args.kwargs["origins"], origins)
        self.assertEqual(plan.call_args.kwargs["ref_origins"], origins)
        with (root / "out/hits.csv").open(encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual([int(row["sample"]) for row in rows], p)
        self.assertTrue(all(int(row["suggested_samples"]) == 0 for row in rows))
        self.assertFalse(any("origin" in key for key in rows[0]))

    def test_window_boundary_owned_by_body_once(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        rate = 24000
        boundary = 12 * rate
        offset = 3 * rate
        signal = np.ones(offset + boundary + rate) * 0.2
        path = root / "note.wav"
        audio_io.write(path, signal, rate, subtype="PCM_24")
        mark = offset + boundary + 24

        def marker(x, *args, start, **kwargs):
            return [mark - start]

        def earlier(x, r, points):
            return [points[0] - 96]

        with (
            patch.object(screen, "markers", marker),
            patch.object(screen, "contacts", earlier),
        ):
            origins = {}
            p, _, _ = screen._measure(
                path, 100, None, "bass", "finger", start=offset, origins=origins
            )
        self.assertEqual(p, [mark - 96])
        self.assertEqual(origins, {mark - 96: mark})
