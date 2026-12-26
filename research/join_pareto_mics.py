"""Severe-only fallback pressure test on linked acoustic material."""

import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter, process_time
from unittest.mock import patch

import join_pareto as test
import joins_mics as independent
import kit_enst
import numpy as np
from scipy.io import wavfile

import adaptive_joins as joins
from group_edits import sections


def recorded(root):
    rate = kit_enst.RATE
    skipped = 0
    for drummer in (1, 2, 3):
        folder = root / f"drummer_{drummer}"
        digest = hashlib.sha256()
        files = sorted(
            p
            for p in (folder / "annotation").glob("*.txt")
            if "_phrase_" in p.name or "_solo_" in p.name
        )
        for i, annotation in enumerate(files):
            paths = [
                folder / "audio" / mic / (annotation.stem + ".wav")
                for mic in kit_enst.ROLES.values()
            ]
            for p in [annotation, *paths]:
                digest.update(
                    p.relative_to(root).as_posix().encode() + b"\0" + p.read_bytes()
                )
            x = np.column_stack([wavfile.read(p)[1] for p in paths]).astype("f") / 32768
            hits = np.unique(
                [
                    round(float(row.split()[0]) * rate)
                    for row in annotation.read_text().splitlines()
                    if row.strip()
                ]
            )
            eligible = [
                t
                for t in hits
                if rate // 2 <= t <= len(x) - rate // 2
                and not np.any(
                    (abs(hits - t) > 0.010 * rate) & (abs(hits - t) < 0.080 * rate)
                )
            ]
            if not eligible:
                skipped += 1
                continue
            t = min(eligible, key=lambda u: abs(u - len(x) // 2))
            left = t - rate // 2
            clip = x[left : left + rate].copy()
            clip *= 0.65 / np.max(abs(clip))
            local = hits[(hits >= left) & (hits < left + rate)] - left
            for direction in (-1, 1):
                shift = direction * (6, 11, 15, 19)[i % 4]
                row = {
                    "first": 1,
                    "last": 1,
                    "beat": 3,
                    "sample": rate // 2,
                    "ms": shift,
                }
                edits = sections([row], 240, rate, rate, "en")["1"]["versions"]["B"]
                yield f"enst-{drummer}/{i}/{shift}", clip, local, {}, rate, edits
        if digest.hexdigest() != kit_enst.DIGESTS[drummer]:
            raise ValueError("Input mismatch")
    print("Skipped takes", skipped)


def evaluate(cases):
    original = joins._joint
    digest = hashlib.sha256()
    for key, x, hits, roles, rate, edits in cases:
        digest.update(
            x.tobytes() + json.dumps([key, hits.tolist(), roles, rate, edits]).encode()
        )
        x.flags.writeable = False
        ties = []

        def capture(left, right, rate, backups, ties=ties):
            selected = original(left, right, rate, backups)
            ties.extend(backups)
            return selected

        with patch.object(joins, "_joint", capture):
            a = process_time(), perf_counter()
            plan, y, report = joins.refine(
                x,
                edits,
                rate,
                hits,
                "drums",
                rate // 2,
                tempo=240,
                groups=roles,
                with_audio=True,
            )
            b = process_time(), perf_counter()
        if report["integrity"] != "PASS":
            raise ValueError("Baseline integrity failed")
        c = process_time(), perf_counter()
        result, screened = test.rerank(
            x, rate, "drums", hits, plan, y, report, ties, True, groups=roles
        )
        d = process_time(), perf_counter()
        renders = {"base": (plan, y)}
        if result:
            renders["gate"] = result
        stats = dict(independent.metrics(x, renders, rate))
        baseline = stats["base"]
        gate = stats.get("gate", baseline)
        if baseline["overload"] or gate["overload"]:
            raise ValueError("Overload")
        nonpass = report["status"] != "PASS"
        fields = ("loss", "gain", "balance", "tail")
        yield (
            key,
            [
                *[r[k] or 0.0 for r in (baseline, gate) for k in fields],
                b[0] - a[0],
                d[0] - c[0],
                b[1] - a[1],
                d[1] - c[1],
                screened,
                result is not None,
                nonpass,
                nonpass and not result,
            ],
        )
    print("Input", digest.hexdigest())


def summarize(rows):
    keys, arr = zip(*rows, strict=True)
    a = np.array(arr)
    metrics = a[:, :8]
    delta = a[:, 4:8] - a[:, :4]
    total = a[:, 8:].sum(axis=0)
    print(len(a), "cases", "base and candidate loss gain balance tail")
    for name, values in (
        ("means", metrics.mean(0)),
        ("max", metrics.max(0)),
        ("worst increase", delta.max(0)),
        ("counts above limits", (delta > [0.01, 0.01, 0.25, 0.25]).sum(0)),
        ("totals", total),
    ):
        print(name, np.round(values, 5))
    print("extra CPU", total[1] / total[0], "wall", total[3] / total[2])
    print(
        "wall ms",
        1000
        * np.percentile(
            np.column_stack((a[:, 10], a[:, 10] + a[:, 11])), [50, 95], axis=0
        ),
    )
    for key, values in zip(keys, delta, strict=True):
        if (values > [0.01, 0.01, 0.25, 0.25]).any():
            print("Regressed", key, values)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--enst", type=Path)
    for name in ("drs", "cro", "midi"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    summarize(evaluate(recorded(args.enst) if args.enst else independent.cases(args)))
