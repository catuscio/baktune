"""Public timing schedules and local IDMT guitar windows. No neural inference."""

import argparse
import hashlib
import tempfile
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np

from core.downbeat import advise
from tempo_estimate import _candidates, _scores, estimate
from track_index import TrackIndex


def audio(paths):
    # Exercise the production role selector and analysis path with no packs.
    with (
        tempfile.TemporaryDirectory() as tmp,
        patch("tempo_estimate.runtime.beats", return_value=None),
    ):
        folder = Path(tmp).resolve()
        wav = folder / "guitar.wav"
        counts = {}
        for group, bpm, data in paths:
            wav.write_bytes(data)
            result = estimate(TrackIndex(folder))
            c = counts.setdefault(group, Counter())
            tally(c, bpm, result.candidates)
            if result.candidates:
                c["first"] += int(abs(result.candidates[0] / bpm - 1) <= 0.03)
        for group, c in counts.items():
            print(group, dict(c))


def guitarset(path, validation=False, *, test=False, confirm=False, batch=None):
    with ZipFile(path) as archive:
        members = archive.infolist()
        if batch is None:
            batch = 3 if confirm else 2 if test else int(validation)
        start = 60 * batch if len(members) > 60 else 0
        members = members[start : start + 60]
        manifest = "".join(f"{m.filename} {m.CRC:08x}\n" for m in members)
        expected = (
            "90278028213a1270d979b678652c21ba5a851d206da7bb454b05298a38e85698",
            "4e997fc3b15c67d33c8d842890534be254cbdead1a2d2cde31598e4eda8e8839",
            "1c136d5569d4c763d144edc0dabfef4d6187dfbb83bc4b659b67e2e722b28669",
            "374e9e416bdbb8930bdad1fd3446a56c1d9d71bf8292812e16e9484a79e343a0",
            "8aeb49097c695e2696de9973bb04bbb0692dff2b657a947f6e35c693be610244",
            "736d7e2188b9360cb4cbec9f5c5e16e2834848e063fef450556102616466b1b8",
        )[batch]
        if hashlib.sha256(manifest.encode()).hexdigest() != expected:
            raise ValueError("Unexpected GuitarSet mono-mic sample or member order")
        for info in members:
            yield (
                ("guitar_", "validation_", "test_", "confirm_", "fifth_", "sixth_")[
                    batch
                ]
                + info.filename.split("_")[-2],
                int(info.filename.split("-")[1]),
                archive.read(info),
            )


def gmd(path):
    from groove_transfer import schedules

    for _, bpm, notes in schedules(path):
        yield "groove", bpm, [[(at, v / 127) for at, _, v in notes if 2 <= at < 18]]


def idmt(root):
    for path in sorted(
        [*root.glob("rock_*.wav"), *(root / "validation").glob("rock_*.wav")]
    ):
        yield "idmt", int(path.stem.rsplit("_", 1)[1][:-3]), path.read_bytes()


def adversarial():
    rng = np.random.default_rng(6321)
    for _ in range(100):
        yield "random", 0, [[(x, 1) for x in sorted(rng.uniform(0, 16, 50))]]
        yield (
            "switch",
            0,
            [
                [(x, 1) for x in np.arange(0.1, 16, 60 / b)]
                for b in (
                    rng.uniform(78, 90),
                    rng.uniform(108, 122),
                    rng.uniform(150, 170),
                )
            ],
        )
        times = np.cumsum(
            60 / np.linspace(rng.uniform(75, 85), rng.uniform(135, 145), 27)
        )
        yield "ramp", 0, [[(x, 1) for x in times if x < 16]]
    for n in (7, 10, 16, 30, 50, 90):
        for _ in range(500):
            yield (
                "scatter",
                0,
                [
                    list(
                        zip(
                            np.sort(rng.uniform(0, 16, n)),
                            rng.uniform(0.3, 1, n),
                            strict=True,
                        )
                    )
                ],
            )
    validation = np.random.default_rng(81154)
    for n in (7, 10, 16, 30, 50, 90):
        for _ in range(1500):
            yield (
                "validation",
                0,
                [
                    list(
                        zip(
                            np.sort(validation.uniform(0, 16, n)),
                            validation.uniform(0.3, 1, n),
                            strict=True,
                        )
                    )
                ],
            )
    for beat in (90, 105, 120):
        for period in (3, 4):
            for pickup in range(4):
                hits = []
                for i in range(24):
                    t = 0.2 + 60 * i / beat + rng.normal(0, 0.003)
                    hits.extend(
                        [
                            (t, 1 if i % period == pickup % period else 0.6),
                            (t + 30 / beat, 0.24),
                        ]
                    )
                yield "accent", beat, [hits]


def tally(c, bpm, choices):
    c["n"] += 1
    if choices:
        kind = "one" if len(choices) == 1 else "many"
        correct = any(abs(t - bpm) <= 0.03 * bpm for t in choices)
        c[kind + ("_hit" if correct else "_miss")] += 1
    else:
        c["unknown"] += 1


def check(data):
    counts = {}
    for label, bpm, passages in data:
        c = counts.setdefault(label, Counter())
        scores = [v for hits in passages if (v := _scores(hits)) is not None]
        tally(c, bpm, _candidates(scores))
        if label == "accent":
            cue = advise(passages, (bpm,))
            if cue:
                hits = passages[0]
                at = [t for t, w in hits if w == 1]
                c[
                    "cue_ok"
                    if abs(cue["accent_seconds"] - at[0]) < 0.01
                    and cue["period_beats"] == round((at[1] - at[0]) * bpm / 60)
                    else "cue_wrong"
                ] += 1
    for key, c in counts.items():
        print(key, dict(c))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--guitarset", type=Path)
    parser.add_argument("--all-microphones", type=Path)
    parser.add_argument("--validation", type=Path)
    parser.add_argument("--test", type=Path)
    parser.add_argument("--confirm", type=Path)
    parser.add_argument("--gmd", type=Path)
    parser.add_argument("--idmt", type=Path)
    args = parser.parse_args()
    check(adversarial())
    if args.all_microphones:
        audio(
            ("all", bpm, raw)
            for batch in range(6)
            for _, bpm, raw in guitarset(args.all_microphones, batch=batch)
        )
    if args.guitarset:
        audio(guitarset(args.guitarset, False))
    if args.validation:
        audio(guitarset(args.validation, True))
    if args.test:
        audio(guitarset(args.test, False, test=True))
    if args.confirm:
        audio(guitarset(args.confirm, False, confirm=True))
    if args.gmd:
        check(gmd(args.gmd))
    if args.idmt:
        audio(idmt(args.idmt))
