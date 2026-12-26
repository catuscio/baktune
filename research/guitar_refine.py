"""Offline guitar annotation and transfer checks. See guitar_refine.md."""

import argparse
import hashlib
import io
import json
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import guitar_reference as ref
import mkslicer
import numpy as np
import reabeat
from precise_guitar import recordings

from evaluate_onsets import pair
from performance_analysis import _measure
from studio import audio_io

PCM_HASH = "5228e26614539f50dfade9539a6fe93bad4b5446a8e031c42739c9165f90dea6"
NAMES = {
    f"{i:02d}_{s}_{k}"
    for i in range(6)
    for s in ("BN1-129-Eb", "SS3-98-C")
    for k in ("comp", "solo")
}


def cases(args):
    with patch.object(ref, "evaluate", lambda *items: items):
        for name, player, style, wav, bpm, truth in ref.guitars(args):
            yield "GS", name, player, style, wav, bpm, truth
    for split in ("test", "test-rest"):
        for player, _, wav, _, name, truth in recordings(
            args.ag, split, args.ag / "audio.zip"
        ):
            yield split, name, player, "picked", wav, 100, truth


def markers(data, bpm, style, rate):
    return np.asarray(_measure(io.BytesIO(data), bpm, None, "guitar", style)[0]) / rate


def counts(labels, points):
    e = [pair(labels, points, t) for t in ref.TOLS]
    return [len(labels), len(points), *[len(a) for a in e], e[-2]]


def compare(args):
    digest = hashlib.sha256()
    with args.out.open("x") as f:
        for group, name, player, style, wav, bpm, truth in cases(args):
            x, rate = audio_io.read(io.BytesIO(wav), always_2d=True)
            if x.shape[1] != 1:
                raise ValueError("Expected mono")
            buf = io.BytesIO()
            audio_io.write(
                buf, reabeat.mono(x[:, 0], rate), reabeat.RATE, subtype="PCM_24"
            )
            common = buf.getvalue()
            results = {
                "common": counts(truth, markers(common, bpm, style, reabeat.RATE)),
                "native": counts(truth, markers(wav, bpm, style, rate)),
            }
            if args.lua:
                y, sr = audio_io.read(io.BytesIO(common), always_2d=True)
                results["ReaBeatDetective"] = counts(
                    truth, reabeat.detect(args.lua / "reabeat.lua", y[:, 0], sr)
                )
                results["MK Slicer"] = counts(
                    truth, mkslicer.detect(args.lua / "mkslicer.lua", y[:, 0], sr)
                )
            token = hashlib.sha256(common).hexdigest()
            row = [group, name, player, style, token, results]
            digest.update(token.encode())
            print(json.dumps(row), file=f, flush=True)
    if digest.hexdigest() != PCM_HASH:
        raise ValueError("Unexpected common PCM24 hash")


def notes(ann, name, truth):
    records = json.loads(ann.read(name + ".jams"))["annotations"]
    raw = sorted(
        (d["time"], int(t["annotation_metadata"]["data_source"]))
        for t in records
        if t["namespace"] == "note_midi"
        for d in t["data"]
    )
    kept = []
    for onset, _string in raw:
        if not kept or onset - kept[-1] > 0.035:
            kept.append(onset)
    if kept != truth:
        raise ValueError("Incorrect group labels")
    return raw


def clear(x, rate, t, cut):
    step = round(rate * 0.001)
    pivot = round(t * rate)
    if pivot < 40 * step or pivot + 40 * step > len(x):
        return None
    y = x[pivot - 40 * step : pivot + 40 * step].astype(float)
    power = np.mean(y.reshape(80, step) ** 2, axis=1)
    region = power[20:60]
    peak = region.max()
    if peak < 10 ** (-65 / 10) or power[5:20].mean() >= 0.001 * peak:
        return None
    level = peak * 10 ** (cut / 10)
    j = 20 + np.argmax(region >= level)
    if j == 20 or min(power[j : j + 5].mean(), power[j + 5 : j + 15].mean()) < level:
        return None
    return ((pivot + (int(j) - 40) * step) / rate - t) * 1000


def clear_notes(y, rate, times, pred):
    prev = -1
    for i, (t, c) in enumerate(times):
        if t - prev <= 0.06 or (i + 1 < len(times) and times[i + 1][0] - t <= 0.06):
            prev = t
            continue
        prev = t
        found = pred[np.abs(pred - t) <= 0.030]
        err = 1000 * (found[0] - t) if len(found) == 1 else None
        for cut in (-20, -14):
            delta = clear(y[:, c], rate, t, cut)
            if delta is not None:
                yield [t, c, cut, delta, err]


def summarize(path):
    reports = defaultdict(list)
    digest = hashlib.sha256()
    for line in path.read_text().splitlines():
        group, name, pid, _style, token, rows = json.loads(line)
        digest.update(token.encode())
        for method, counts in rows.items():
            reports[group, method].append((pid, counts))
            if name in NAMES:
                reports["subset", method].append((pid, counts))
    if digest.hexdigest() != PCM_HASH:
        raise ValueError("Unexpected common PCM24 hash")
    for (group, method), rows in sorted(reports.items()):
        totals = np.sum([r[:-1] for _, r in rows], axis=0)
        players = sorted({p for p, _ in rows})
        bias = [
            float(np.median([e for p, r in rows if p == pid for e in r[-1]]))
            for pid in players
        ]
        f1 = 200 * totals[2:] / sum(totals[:2])
        print(
            group,
            method,
            len(rows),
            totals.tolist(),
            f1.round(3).tolist(),
            np.round(bias, 2).tolist(),
        )


def edge_summary(rows):
    for k, observations in sorted(rows.items()):
        x = np.asarray(observations, dtype=float)
        ids, rise, delta = x.T
        found = np.isfinite(delta)
        resid = delta - rise
        player = [
            np.nanmedian(resid[ids == p])
            for p in np.unique(ids)
            if np.any(found & (ids == p))
        ]
        quant = np.nanpercentile([rise, delta, resid], [10, 50, 90], axis=1).T
        print(
            k,
            len(rise),
            found.sum(),
            quant.round(2).tolist(),
            np.round(player, 2).tolist(),
            int((abs(resid) <= 5).sum()),
        )


def edges(args):
    from contextlib import nullcontext

    reports = defaultdict(list)
    digest = hashlib.sha256()
    with (
        ZipFile(args.annotations) as ann,
        ZipFile(args.hex) if args.hex else nullcontext() as pickup,
    ):
        for group, name, pid, style, wav, bpm, labels in cases(args):
            x, sr = audio_io.read(io.BytesIO(wav), always_2d=True)
            pred = markers(wav, bpm, style, sr)
            raw = (
                notes(ann, name, labels) if group == "GS" else [(t, 0) for t in labels]
            )
            mic = {}
            for t, _, cut, delta, e in clear_notes(
                x, sr, [(t, 0) for t, _ in raw], pred
            ):
                reports[group, style, cut].append([pid, delta, e])
                mic[t, cut] = delta
            if pickup is None or name not in NAMES:
                continue
            key = name + "_hex.wav"
            body = pickup.read(key)
            digest.update(key.encode() + b"\0" + body)
            y, r = audio_io.read(io.BytesIO(body), always_2d=True)
            if sr != r or y.shape != (len(x), 6):
                raise ValueError("Unsynchronized pickup")
            for t, _, cut, delta, e in clear_notes(y, sr, raw, pred):
                reports["pickup", style, cut].append([pid, delta, e])
                if (t, cut) in mic:
                    reports["both", style, cut].append([pid, delta, mic[t, cut]])
    if (
        args.hex
        and digest.hexdigest()
        != "5f8a2fdeb9845dc437e748043fb2b004850fa94821d976904037cd0a78965bc0"
    ):
        raise ValueError("Unexpected pickup subset")
    edge_summary(reports)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    jobs = cli.add_subparsers(dest="job", required=True)
    jobs.add_parser("summarize").add_argument("file", type=Path)
    for job in ("compare", "edges"):
        cmd = jobs.add_parser(job)
        for key in ("guitarset", "annotations", "ag"):
            cmd.add_argument(key, type=Path)
        if job == "compare":
            cmd.add_argument("out", type=Path)
            cmd.add_argument("--lua", type=Path)
        else:
            cmd.add_argument("--hex", type=Path)
    args = cli.parse_args()
    if args.job == "summarize":
        summarize(args.file)
    elif args.job == "compare":
        compare(args)
    else:
        edges(args)


if __name__ == "__main__":
    main()
