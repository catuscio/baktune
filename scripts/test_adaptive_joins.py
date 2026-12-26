"""Synthetic attacks only. The musician's choices never enter placement."""

import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import numpy as np

import projects
from adaptive_joins import (
    _candidates,
    _deviation,
    _fade_power,
    _joint,
    _low_changes,
    _prefer,
    join_risk,
    refine,
)
from core.audio import envelope
from delivery import render_performance
from group_edits import sections
from performance_quality import check_joins
from prepare import guard_attacks, planned_sections
from studio import audio_io
from test_song_review import SongOperations

RATE = 24000
TARGET = RATE
HITS = np.array([TARGET - 1920, TARGET, TARGET + 1920])
REQUEST = {"first": 1, "last": 1, "beat": 3, "sample": TARGET, "ms": 12}


def pulse_train():
    rng = np.random.default_rng(33)
    mono = rng.normal(0, 0.003, 2 * RATE)
    for frame in HITS:
        mono[frame : frame + 360] += 0.7 * np.exp(-np.arange(360) / 95)
    return np.column_stack([mono, -np.roll(mono, 4) * 0.65])


def layout(request=REQUEST):
    return sections([request], 120, RATE, RATE * 2, "en")["1"]["versions"]["B"]


class Placement(unittest.TestCase):
    def test_backup_requires_a_complete_pass_and_returns_the_reviewed_audio(self):
        original = layout()
        a, b = deepcopy(original), deepcopy(original)
        a[0][0] -= 12
        b[0][0] += 12
        x = pulse_train()
        evidence = check_joins(
            x, render_performance(x, original), original, RATE, 120, HITS, {}, "drums"
        )
        review = {**evidence, "status": "REVIEW", "warnings": ["tail"]}
        unknown = {**evidence, "status": "UNKNOWN", "warnings": []}
        passed = {**evidence, "status": "PASS", "warnings": []}

        def propose(*args):
            args[-1].extend([a, b])
            return original

        for first in (unknown, review):
            for last in (unknown, review, passed):
                reports = [first, review, last]
                with (
                    patch("adaptive_joins._placement", side_effect=propose),
                    patch("adaptive_joins.check_joins", side_effect=reports) as check,
                ):
                    selected, audio, report = refine(
                        x, original, RATE, HITS, "drums", TARGET, with_audio=True
                    )
                self.assertEqual(check.call_count, 3)
                self.assertEqual(selected, b if last is passed else original)
                self.assertIs(report, passed if last is passed else first)
                np.testing.assert_array_equal(audio, render_performance(x, selected))

    def test_unmeasurable_first_choice_retries_only_a_verified_near_tie(self):
        original = layout()
        first, backup = deepcopy(original), deepcopy(original)
        first[0][0] += 12
        backup[0][0] += 48
        x = pulse_train()
        checked = check_joins(
            x, render_performance(x, original), original, RATE, 120, HITS, {}, "drums"
        )
        passed = {**checked, "status": "PASS", "warnings": []}
        unknown = {**checked, "status": "UNKNOWN", "warnings": []}
        review = {**checked, "status": "REVIEW", "warnings": ["decay"]}

        def propose(*args):
            args[-1].append(backup)
            return first

        for last in (unknown, review, passed):
            with (
                patch("adaptive_joins._placement", side_effect=propose),
                patch(
                    "adaptive_joins.check_joins", side_effect=[passed, unknown, last]
                ) as check,
            ):
                chosen, y, report = refine(
                    x, original, RATE, HITS, "drums", TARGET, with_audio=True
                )
            self.assertEqual(check.call_count, 3)
            self.assertEqual(chosen, backup if last is passed else original)
            self.assertIs(report, passed)
            np.testing.assert_array_equal(y, render_performance(x, chosen))

    def test_subsampled_curve_ranking_matches_the_actual_render(self):
        for size in (2, 125, 576, 2205):
            points = np.linspace(-21, size + 27, 67, dtype=int)
            idx = np.clip(points, 0, size - 1)
            weight, power = _fade_power(idx / (size - 1))
            for gains, curve in zip(
                power, ("linear_sum", "half", "power"), strict=True
            ):
                left, right = envelope(size, curve)
                np.testing.assert_allclose(
                    (1 - weight) * np.sqrt(gains), left[idx, 0], atol=1e-14
                )
                np.testing.assert_allclose(
                    weight * np.sqrt(gains), right[idx, 0], atol=1e-14
                )
        self.assertGreater(_deviation(2.0, 1.0), _deviation(0.5, 1.0))
        self.assertEqual(_deviation(0.0, 0.0), 0.0)

    def test_filter_after_fade_counts_coherent_amplification_and_nulls(self):
        for rate in (22050, 44100, 48000, 96000, 192000):
            context = round(rate * 0.035)
            length = round(rate * 0.012)
            pos = np.array([0, length])
            t = np.arange(2 * (length + context)) / rate
            x = np.stack(
                (np.sin(2 * np.pi * 95 * t), np.cos(2 * np.pi * 595 * t)), axis=1
            )
            agree = _low_changes(rate, pos, context, length, x, x)
            oppose = _low_changes(rate, pos, context, length, x, -x)
            np.testing.assert_allclose(agree[0], 0, atol=1e-12)
            self.assertTrue(np.all(agree[2] > agree[1]))
            self.assertTrue(np.all(oppose[0] > 0.1))

    def test_packed_lows_match_each_independent_window_and_channel(self):
        rng = np.random.default_rng(18027)
        for rate in (44100, 48000):
            length = round(0.013 * rate)
            context = round(0.035 * rate)
            n = 2 * (context + length)
            a, b = rng.normal(size=(2, n, 17))
            starts = np.array([0, 31, length])
            reference = np.empty((a.shape[1], 3, len(starts)))
            for i in range(a.shape[1]):
                arms = a[:, i : i + 1], b[:, i : i + 1]
                for j, pos in enumerate(starts):
                    reference[i, :, j] = _low_changes(
                        rate, np.array([pos]), context, length, *arms
                    )[:, 0]
            for count in (1, 3, 7, 13, 16, 17):
                actual = _low_changes(
                    rate, starts, context, length, a[:, :count], b[:, :count]
                )
                np.testing.assert_allclose(
                    actual, np.maximum.reduce(reference[:count]), rtol=1e-12, atol=1e-12
                )

    def test_clipped_banks_accept_readonly_sources_and_cache_no_signal(self):
        rng = np.random.default_rng(571)
        x = rng.normal(0, 0.1, (RATE, 4)).astype("f")[:, ::2]
        dry = x.copy()
        x.flags.writeable = False
        delay = round(0.12 * RATE)
        width = round(0.008 * RATE)
        for bounds, edit, old in (
            ((delay, delay + 600), [delay, delay, width, "linear_sum"], 0),
            ((RATE - 600, RATE), [RATE - width, 0, width, "linear_sum"], delay),
        ):
            args = RATE, bounds, edit, old, "bass"
            before = _candidates(x, *args)
            self.assertGreater(len(before), 1)
            self.assertEqual(_candidates(np.zeros_like(x), *args), [(0.0, edit)])
            self.assertEqual(_candidates(x, *args), before)
            np.testing.assert_array_equal(x, dry)

    def test_backups_must_sample_new_material_inside_the_cost_bound(self):
        enter = [1100, 30, 144, "half"]
        leave = [5000, 0, 144, "power"]
        near = [1102, 30, 144, "power"]
        left = [850, 30, 144, "linear_sum"]
        right = [5260, 0, 144, "half"]
        backups = []
        best = _joint(
            [(0, enter), (0.01, near), (0.05, left)],
            [(0, leave), (0.1, right), (0.4, [5500, 0, 108, "half"])],
            RATE,
            backups,
        )
        self.assertEqual(best, [enter, leave])
        self.assertEqual(backups, [[left, leave], [enter, right], [left, right]])

    def test_risk_includes_both_handles_and_protects_neighbors(self):
        for d in (288, -288):
            self.assertEqual(join_risk(TARGET, d, [TARGET], RATE, 2 * RATE), 0)
            self.assertAlmostEqual(
                join_risk(TARGET, d, HITS, RATE, 2 * RATE),
                join_risk(
                    TARGET,
                    d,
                    np.append(HITS[:2], [TARGET + 10, HITS[-1]]),
                    RATE,
                    2 * RATE,
                ),
                delta=0.01,
            )
            self.assertTrue(np.isinf(join_risk(100, d, [], RATE, 2 * RATE)))
            self.assertTrue(np.isinf(join_risk(2 * RATE - 100, d, [], RATE, 2 * RATE)))
            for near in (TARGET - 700, TARGET + 700):
                self.assertTrue(
                    np.isinf(
                        join_risk(TARGET, d, sorted([near, TARGET]), RATE, 2 * RATE)
                    )
                )
        self.assertEqual(join_risk(100, 0, [], RATE, 200), 0)

    def test_curve_selection_and_exact_shared_render(self):
        # Three whole cycles of delay. Equal power would amplify this tone.
        tone = 0.25 * np.sin(2 * np.pi * 250 * np.arange(2 * RATE)[:, None] / RATE)
        noise = np.random.default_rng(52).normal(0, 0.07, (2 * RATE, 2))
        for x in (tone, noise):
            edits, rendered, report = refine(
                x, layout(), RATE, HITS, "drums", TARGET, with_audio=True
            )
            self.assertEqual(report["integrity"], "PASS")
            np.testing.assert_array_equal(rendered, render_performance(x, edits))
            self.assertEqual(all(e[3] == "linear_sum" for e in edits), x is tone)

    def test_quiet_cymbal_null_not_hidden_by_coherent_body(self):
        t = np.arange(RATE)[:, None] / RATE
        body = 0.5 * np.sin(2 * np.pi * 250 * t)
        # A 12 ms delay is exactly three body cycles but 76.5 cymbal cycles.
        cymbal = 0.015 * np.sin(2 * np.pi * 6375 * t)
        edit = [3000, 288, 600, "linear_sum"]

        def score(x):
            return min(_candidates(x, RATE, (3000, 5000), edit, 0, "drums"))[0]

        self.assertGreater(score(body + cymbal), score(body) + 0.2)

    def test_overloading_curves_are_excluded_before_render(self):
        x = np.full((RATE, 1), 0.99)
        edit = [3000, 288, 600, "linear_sum"]
        options = _candidates(x, RATE, (2000, 5000), edit, 0, "drums")
        self.assertTrue(options)
        self.assertEqual({e[3] for _, e in options}, {"linear_sum"})

    def test_joint_prefers_longer_dry_sustain_when_individual_scores_close(self):
        short = [2000, 10, 300, "linear_sum"]
        long = [1200, 10, 300, "linear_sum"]
        end = [2700, 0, 300, "linear_sum"]
        pair = _joint([(0, short), (0.01, long)], [(0, end)], RATE)
        self.assertEqual(pair, [long, end])

    def test_transient_tails_and_leads_on_both_arms_of_both_fades(self):
        report = {"status": "PASS", "warnings": [], "integrity": "PASS"}
        for rate in (44100, 48000, 96000):
            pre, post = round(rate * 0.002), round(rate * 0.012)
            for delay in (rate // 40, -rate // 40):
                edits = [(rate, delay, 101, "linear_sum"), (2 * rate, 0, 101, "half")]
                self.assertIs(guard_attacks(report, edits, [], rate), report)
                for frame, _, n, _ in edits:
                    for edge in (frame, frame - delay):
                        with self.subTest(rate=rate, frame=frame, edge=edge):
                            outside = [edge - post, edge + n + pre]
                            self.assertIs(
                                guard_attacks(report, edits, outside, rate), report
                            )
                            for hit in (outside[0] + 1, outside[1] - 1):
                                cue = guard_attacks(report, edits, [hit], rate)
                                self.assertEqual(cue["warnings"], ["attack"])
                                self.assertEqual(cue["status"], "REVIEW")
                                self.assertEqual(cue["integrity"], "PASS")
                                self.assertIs(
                                    guard_attacks(cue, edits, [hit], rate), cue
                                )
        self.assertEqual(report["warnings"], [])

    def test_transient_warning_retains_weak_evidence(self):
        report = {"status": "UNKNOWN", "warnings": [], "phase": {"status": "UNKNOWN"}}
        edits = [[5000, 288, 1200, "linear_sum"], [12000, 0, 1200, "linear_sum"]]
        # Only the incoming arm touches the end of the previous attack.
        cue = guard_attacks(report, edits, [5000 - 672], 48000)
        self.assertEqual(cue["status"], "REVIEW")
        self.assertEqual(cue["phase"]["status"], "UNKNOWN")
        self.assertEqual(report["status"], "UNKNOWN")

    def test_both_directions_preserve_neighboring_attacks_on_all_channels(self):
        x = pulse_train()
        before = x.copy()
        for ms in (12, -12):
            original = layout({**REQUEST, "ms": ms})
            nominal = deepcopy(original)
            delta = round(ms * RATE / 1000)
            old = render_performance(x, original)
            for inst in ("drums", "guitar", "bass"):
                with self.subTest(instrument=inst, ms=ms):
                    edits, y, report = refine(
                        x,
                        original,
                        RATE,
                        HITS,
                        inst,
                        TARGET,
                        start=500,
                        with_audio=True,
                    )
                    self.assertEqual(original, nominal)
                    self.assertNotEqual(edits, nominal)
                    self.assertGreaterEqual(edits[0][0], original[0][0])
                    self.assertLessEqual(sum(edits[-1][:3]), sum(original[-1][:3]))
                    self.assertEqual([e[1] for e in edits], [delta, 0])
                    self.assertEqual(report["integrity"], "PASS")
                    self.assertEqual(
                        report["intent"],
                        {"source": 500 + TARGET, "destination": 500 + TARGET + delta},
                    )
                    np.testing.assert_array_equal(y, render_performance(x, edits))
                    for hit in HITS:
                        a, b = hit - 48, hit + 288
                        offset = delta if hit == TARGET else 0
                        np.testing.assert_array_equal(
                            y[a + offset : b + offset], x[a:b]
                        )
                        if not offset:
                            self.assertFalse(np.array_equal(old[a:b], x[a:b]))
        np.testing.assert_array_equal(x, before)

    def test_weak_or_absent_evidence_does_not_move_the_join(self):
        original = layout()
        for hits in (HITS, []):
            x = np.zeros((2 * RATE, 2))
            edits, y, report = refine(
                x, original, RATE, hits, "guitar", TARGET, with_audio=True
            )
            self.assertEqual(edits, original)
            self.assertNotEqual(report["status"], "PASS")
            np.testing.assert_array_equal(y, x)
        self.assertEqual(
            refine(pulse_train(), original, RATE, [], "bass", TARGET), original
        )

    def test_refuse_added_risks_and_invalid_intent(self):
        x = pulse_train()
        edits = layout()
        original = check_joins(
            x, render_performance(x, edits), edits, RATE, 120, HITS, {}, "drums"
        )
        for change in (
            {"warnings": ["peak"]},
            {"status": "UNKNOWN"},
            {"newFullScale": 1},
            {"phase": {"status": "UNKNOWN", "flags": 0}},
            {"decay": {"status": "REVIEW", "flags": original["decay"]["flags"] + 1}},
        ):
            self.assertFalse(_prefer({**original, **change}, original))
        with self.assertRaises(ValueError):
            refine(x, edits, RATE, HITS, "bass", edits[0][0])
        with self.assertRaises(ValueError):
            refine(x, edits[:1], RATE, HITS, "drums", TARGET)

    def test_only_sample_addressed_movements_request_placement(self):
        grid = {k: v for k, v in REQUEST.items() if k != "sample"}
        custom = {
            **grid,
            "variants": [{"edits": layout()}, {"ms": 9, "sample": TARGET}],
        }

        def plan(row):
            return planned_sections([row], 120, RATE, RATE * 2, "en")["1"]

        self.assertNotIn("placeJoins", plan(grid))
        self.assertEqual(plan(REQUEST)["placeJoins"], ["B", "C"])
        self.assertEqual(plan(custom)["placeJoins"], ["C"])
        self.assertEqual(plan(custom)["versions"]["B"], layout())


class StoredPlacement(SongOperations, unittest.TestCase):
    def test_incoming_arm_warning_reaches_player_reopen_and_receipt(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        folder = home / "raw"
        folder.mkdir()
        t = np.arange(2 * RATE)[:, None] / RATE
        x = 0.08 * np.sin(2 * np.pi * t * [100, 200])
        for hit in HITS:
            x[hit : hit + 100] += 0.4 * np.exp(-np.arange(100)[:, None] / 20)
        audio_io.write(folder / "take.wav", x, RATE, subtype="PCM_24")
        track = projects.scan(folder)["tracks"][0]["id"]
        # The outgoing arm begins 19 ms after the first attack, the incoming
        # arm 9 ms after it. The 10 ms shift is a whole cycle of both tones.
        edits = [
            [int(HITS[0]) + 456, 240, 288, "linear_sum"],
            [TARGET + 720, 0, 288, "linear_sum"],
        ]
        row = {"first": 1, "last": 1, "variants": [{"edits": edits}]}
        cue = {"status": "REVIEW", "warnings": ["attack"]}
        for instrument in ("drums", "guitar", "bass"):
            with self.subTest(instrument=instrument):
                self.project = str(home / (instrument + ".baktune"))
                state = self.call(
                    "create",
                    instrument=instrument,
                    folder=str(folder),
                    microphones=[track],
                    roles={track: "other"},
                    bpm=120,
                )
                # Isolate the warning path from the three onset estimators.
                known = {"candidates": HITS.tolist()}
                with patch("prepare.window_evidence", return_value=(known, [])):
                    view = self.call(
                        "song_prepare", revision=state["revision"], sections=[row]
                    )
                info = self.call("song_data", review=view["review"], section=1)["info"]
                self.assertEqual(info["quality"]["A"]["status"], "N/A")
                self.assertEqual(info["quality"]["B"]["integrity"], "PASS")
                self.assertEqual(info["alternatives"]["B"]["warnings"], ["attack"])
                self.assertTrue(info["alternatives"]["B"]["review"])
                self.assertEqual(self.call("song_open")["quality"]["1"]["B"], cue)
                self.assertFalse(view["complete"])
                result = self.export(self.save(view, 1, "B"))
                receipt = Path(result["export"]) / "receipt.json"
                self.assertEqual(
                    json.loads(receipt.read_bytes())["choices"]["1"]["quality"], cue
                )

    def test_reopen_approve_and_render_use_the_listened_map(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        folder = home / "raw"
        folder.mkdir()
        audio_io.write(folder / "take.wav", pulse_train(), RATE, subtype="PCM_24")
        track = projects.scan(folder)["tracks"][0]["id"]
        self.project = str(home / "song.baktune")
        state = self.call(
            "create",
            instrument="guitar",
            folder=str(folder),
            microphones=[track],
            roles={track: "guitar"},
            bpm=120,
        )
        args = {"sections": [REQUEST], "locale": "en", "revision": state["revision"]}
        view = self.call("song_prepare", **args)
        review = view["review"]
        stored = Path(self.project) / "versions" / review / "plan.json"
        section = json.loads(stored.read_bytes())["sections"]["1"]
        self.assertNotIn("placeJoins", section)
        chosen = section["versions"]["B"]
        self.assertNotEqual(chosen, layout())
        with patch("prepare.refine", side_effect=AssertionError("recomputed a choice")):
            self.assertEqual(self.call("song_prepare", **args)["review"], review)
            current = self.call("song_open")
            self.assertFalse(current["complete"])
            approved = self.save(current, 1, "B")
            final = self.export(approved)
            group = Path(final["export"]) / "Guitar" / "group.json"
            self.assertEqual(json.loads(group.read_bytes())["edits"], chosen)
            delivered = self.call(
                "song_data", review=review, release=final["release"], section=1
            )
            self.assertNotIn("evidence", delivered["info"])
            self.assertEqual(delivered["player"]["mode"], "final")
