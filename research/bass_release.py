"""Ablate bass release gates. Report matched and unmatched editable markers."""

import argparse
import io
import json
from contextlib import contextmanager
from pathlib import Path
from time import process_time
from unittest.mock import patch

import bass_next_proposals as proposals
import numpy as np
from bass_next import recorded, synthetic
from bass_next_contact import CONFIRM, FIRST, FRESH, yamaha
from bass_next_decay import quiet
from bass_next_proposals import trial

from core import bass_overlap
from core.events import detect, rms_blocks
from evaluate_onsets import pair
from performance_analysis import _measure, _measurements
from studio import audio_io

HOLDOUT = (
    "Nows-the-time",
    "Four",
    "Pennies-from-Heaven",
    "Tangerine",
    "Bye-Bye-Blackbird",
    "Have-You-Met-Miss-Jones",
    "Star-Eyes",
    "Dolphin-dance",
)
RETEST = (
    "Doxy",
    "Oleo",
    "Ladybird",
    "Parisian-Thoroughfare",
    "In-Your-Own-Sweet-Way",
    "Blues-By-Five",
    "The-Rainbow-People",
    "Out-of-the-Night",
    "Gone-with-the-wind",
    "For-Regulars-Only",
    "Just-Friends",
)
TOLS = (5, 10, 30, 50)
BASE = bass_overlap.select_bass


def reject(y, rate, p, rule):
    b = round(0.01 * rate)
    if p < 6 * b or p + 7 * b > len(y):
        return False
    tail = y[p + 2 * b : p + 7 * b]
    head = y[p - b : p + 2 * b]
    before = y[p - 6 * b : p - b]
    t = tail @ tail
    if rule in ("fade", "novelty", "steady", "same", "timbre", "slope", "damped"):
        if 4 * t >= before @ before or 4 * t >= head @ head:
            return False
        # A quiet subsequent note can follow a brief dip or introduce
        # partials even though its overall energy falls.
        if rule == "fade":
            return True
        lead = y[p - b : p]
        if 20 * (lead @ lead) < before @ before:
            return False
        a, z = abs(np.fft.rfft(np.stack((before, tail)) * np.hanning(len(tail))))
        new = np.maximum(z - a, 0)
        if 16 * (new @ new) >= z @ z:
            return False
        if rule == "slope" and np.std(np.diff(head)) >= np.std(np.diff(before)):
            return False
        # Avoid fully muted tones and isolated sharp edges.
        if rule == "damped" and (
            100 * t <= before @ before
            or np.max(abs(np.diff(head))) > np.max(abs(np.diff(before)))
        ):
            return False
        if rule in ("steady", "same", "timbre"):
            if rule != "timbre" and np.max(abs(head)) > np.max(abs(before)):
                return False
            if rule in ("same", "timbre"):
                ref, attack = abs(
                    np.fft.rfft(
                        np.stack((before[-len(head) :], head)) * np.hanning(len(head))
                    )
                )
                excess = np.maximum(attack - ref, 0)
                if 16 * (excess @ excess) >= attack @ attack:
                    return False
        prior = np.diff(before)
        peak = np.diff(head)
        return np.max(abs(peak)) < 2 * np.max(abs(prior))
    if 16 * t >= head @ head or 16 * t >= before @ before:
        return False
    if rule == "collapse":
        return True
    prev = np.diff(before)
    current = np.diff(tail)
    return 4 * (current @ current) < prev @ prev


def filtered(x, rate, centers, refined, rule):
    positions = BASE(x, rate, centers, refined)
    y = x[:, 0] if x.shape[1] == 1 else x[:, np.argmax(np.sum(x * x, axis=0))]
    return [p for p in positions if not reject(y, rate, p, rule)]


def stops(soft=False):
    """Pair short muted attacks with equal-duration releases without a new note."""
    for seed in range(96):
        rate = (24000, 44100, 48000)[seed % 3]
        rng = np.random.default_rng((87555 if soft else 69421) + seed)
        t = np.arange(rate) / rate
        start = rate // 5
        stop = rate // 2
        u = t[: stop - start]
        f = rng.uniform(45, 120)
        note = sum(
            np.sin(2 * np.pi * h * f * u + rng.uniform(-np.pi, np.pi)) / h**1.5
            for h in range(1, 7)
        )
        x = np.zeros_like(t)
        x[start:stop] = note * np.minimum(u / 0.003, 1) * np.exp(-3 * u)
        t0 = t[: rate - stop]
        for duration in (0, 0.015, 0.025, 0.045, 0.080):
            y = x.copy()
            y[stop:] = x[stop - 1] * np.exp(-t0 / 0.003)
            truth = [start / rate]
            if duration:
                truth.append(stop / rate)
                pitch = f if soft and seed % 2 else rng.uniform(50, 160)
                wave = sum(
                    np.sin(2 * np.pi * h * pitch * t0) / h**1.4 for h in range(1, 8)
                )
                y[stop:] += (
                    np.minimum(t0 / 0.001, 1)
                    * np.clip((duration - t0) / 0.003, 0, 1)
                    * (rng.uniform(0.1, 0.5) if soft else 1.0)
                    * wave
                    * np.exp(-28 * t0)
                )
            yield (
                ("softstop" if soft else "stop") + str(round(1000 * duration)),
                y,
                rate,
                truth,
            )


def damped():
    """Unseen mixed dynamics, random-phase plucks and continuously varied damping."""
    for seed in range(1200):
        rate = (24000, 44100, 48000)[seed % 3]
        rng = np.random.default_rng(835861 + seed)
        x = np.zeros(rate)
        f = rng.uniform(40, 164)
        start = rate // 5
        stop = rate // 2
        t = np.arange(stop - start) / rate
        x[start:stop] = (
            sum(
                np.sin(2 * np.pi * h * f * t + rng.uniform(0, 2 * np.pi)) / h**1.5
                for h in range(1, 8)
            )
            * np.minimum(t / 0.003, 1)
            * np.exp(-rng.uniform(1, 5) * t)
        )
        u = np.arange(len(x) - stop) / rate
        pitch = f if seed % 2 else rng.uniform(40, 164)
        new = sum(
            np.sin(2 * np.pi * h * pitch * u + rng.uniform(0, 2 * np.pi)) / h**1.5
            for h in range(1, 8)
        )
        x[stop:] = x[stop - 1] * np.exp(-u / 0.002) + rng.uniform(
            0.1, 0.8
        ) * new * np.minimum(u / rng.uniform(0.001, 0.009), 1) * np.exp(
            -rng.uniform(12, 60) * u
        )
        yield "damped", x, rate, [start / rate, stop / rate]


def cases(args):
    if args.damped:
        yield from damped()
    if args.stops:
        yield from stops()
        yield from stops(True)
    if args.synthetic:
        yield from synthetic()
        yield from quiet()
    if args.yr:
        yield from yamaha(args.yr)
    for root, stems, group in [
        (args.first, FIRST, "first"),
        (args.fresh, FRESH, "fresh"),
        (args.confirm, CONFIRM, "confirm"),
        (args.holdout, HOLDOUT, "holdout"),
        (args.retest, RETEST, "retest"),
    ]:
        for name, path, truth in recorded(
            args.idmt if group == "first" else None, root, stems
        ):
            yield "idmt" if name == "idmt" else group, path, None, truth


def score(source, rate, truth):
    if rate is None:
        info = audio_io.info(source)
        if isinstance(source, io.BytesIO):
            source.seek(0)
        rate = info.samplerate
        n = info.frames
        data = _measure(source, 100, None, "bass", "finger")
    else:
        x = source[:, None]
        n = len(x)
        positions = detect(x, rate, 100, 16, "finger")
        levels = [
            float(np.sqrt(np.mean(x[p : min(q, p + round(0.04 * rate))] ** 2)))
            for p, q in zip(positions, [*positions[1:], n], strict=False)
        ]
        data = (positions, rms_blocks(x, rate), levels)
    rows, _ = _measurements(
        data, [], "bass", rate, n, 100, None, n, start=0, style="finger"
    )
    out = [len(truth)]
    for edit in (False, True):
        pred = [row["sample"] / rate for row in rows if not edit or row["editable"]]
        out.extend([len(pred), *[len(pair(truth, pred, t)) for t in TOLS]])
    return out


def abrupt(y, rate, p, mode):
    # Check that the waveform landmark also lies at the beginning of
    # a sustained increase in short-window energy rather than mid-ramp.
    w = round(0.005 * rate)
    if p < 6 * w or p + 8 * w > len(y):
        return False
    blocks = y[p - 6 * w : p + 8 * w].reshape(-1, w)
    powers = np.mean(blocks**2, axis=1)
    if mode == "contrast":
        return (
            powers[6:8].mean() > 4 * max(powers[:6])
            and powers[6:8].mean() > 0.25 * powers[8:].mean()
        )
    # A quiet floor before the center also rules out partially risen notes.
    floor = np.mean(powers[:4])
    return max(powers[4:6]) < 4 * floor and powers[6:8].mean() > 4 * floor


@contextmanager
def guarded(mode):
    recovery = proposals.recover

    def guard(x, rate, *params):
        extra = recovery(x, rate, *params)
        if not extra:
            return []
        y = x[:, 0] if x.shape[1] == 1 else x[:, np.argmax(np.sum(x * x, axis=0))]
        return [p for p in extra if abrupt(y, rate, p, mode)]

    with patch.object(proposals, "recover", guard), trial("recover"):
        yield


def run(args):
    variant = args.variant
    gate = variant in (
        "collapse",
        "dual",
        "fade",
        "novelty",
        "steady",
        "same",
        "timbre",
        "slope",
        "damped",
    )
    context = (
        patch.object(bass_overlap, "select_bass", lambda *v: filtered(*v, rule=variant))
        if gate
        else guarded(variant)
        if variant in ("contrast", "floor")
        else trial(variant)
    )
    with context:
        for name, source, rate, truth in cases(args):
            start = process_time()
            counts = score(source, rate, truth)
            print(json.dumps([name, *counts, process_time() - start]), flush=True)


def summarize(paths):
    """Compare two reports of the same ordered takes, pooled by corpus."""
    reports = []
    for path in paths:
        groups = {}
        for line in path.read_text().splitlines():
            name, *values = json.loads(line)
            key = "development" if name in ("first", "fresh", "confirm") else name
            groups.setdefault(key, []).append(values)
        reports.append(groups)
    before, after = reports
    if not before or before.keys() != after.keys():
        raise ValueError("Reports must contain the same groups")
    for key in before:
        a, b = np.asarray(before[key]), np.asarray(after[key])
        if (
            a.shape != b.shape
            or a.shape[1] != 12
            or not np.array_equal(a[:, 0], b[:, 0])
        ):
            raise ValueError("Unpaired report rows")
        idx = np.random.default_rng(59183).integers(0, len(a), (4000, len(a)))
        draws = []
        print(key, len(a))
        for matrix in (a, b):
            s = matrix.sum(axis=0)
            print("labels, predictions, matches", s[:6].astype(int))
            print(
                "eligible, matches",
                s[6:11].astype(int),
                "unmatched",
                (s[6] - s[7:11]).astype(int),
            )
            print(
                "F1%", np.round(200 * s[2:6] / (s[0] + s[1]), 4), "CPU", round(s[-1], 2)
            )
            d = matrix[idx].sum(axis=1)
            draws.append(200 * d[:, 5] / (d[:, 0] + d[:, 1]))
        print(
            "±50 ms F1 change, 95% pp",
            np.round(np.percentile(draws[1] - draws[0], [2.5, 97.5]), 4),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("idmt", "first", "fresh", "confirm", "holdout", "retest", "yr"):
        parser.add_argument("--" + arg, type=Path)
    parser.add_argument("--damped", action="store_true")
    parser.add_argument("--stops", action="store_true")
    parser.add_argument("--synthetic", action="store_true")
    method = parser.add_mutually_exclusive_group(required=True)
    method.add_argument("--compare", nargs=2, type=Path)
    method.add_argument(
        "--variant",
        choices=(
            "current",
            "contrast",
            "floor",
            "fade",
            "novelty",
            "steady",
            "same",
            "timbre",
            "slope",
            "damped",
            "collapse",
            "dual",
            "contact",
            "recover",
            "consensus",
        ),
    )
    options = parser.parse_args()
    if options.compare:
        summarize(options.compare)
    else:
        run(options)
