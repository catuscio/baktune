"""Measure contact refinement and proposal risks without editing audio."""

import argparse
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch

import numpy as np
from bass_change import FINAL, add_inputs, body_only, locate, sources
from bass_release import TOLS, cases
from groove_transfer import match

import performance_analysis as pa
from core import events
from core.quantize import _playable, plan
from evaluate_onsets import pair
from studio import audio_io


def contacts(x, rate, points):
    if len(points) < 3:
        return points
    y = x[:, 0] if x.shape[1] == 1 else x[:, np.argmax(np.sum(x * x, axis=0))]
    proposed = locate(y, rate, points, "innovation")
    count = sum(i != j for i, j in zip(points, proposed, strict=True))
    if count < 3 or count * 3 < len(points):
        return points
    return proposed


def guard(pos, alt, env, rate, start, slot):
    out = pos.copy()
    step = round(0.005 * rate)

    def quick(t):
        frame = (t - start) // step
        w = env[frame : frame + 20]
        return (
            len(w) == 20
            and w.max() > 1e-6
            and ((frame + int(np.argmax(w))) * step + start - t) * 1000 <= 30 * rate
        )

    for i, (p, q) in enumerate(zip(pos, alt, strict=True)):
        if (
            p == q
            or (i and q - pos[i - 1] < 0.12 * rate)
            or (i + 1 < len(pos) and alt[i + 1] - p < 0.12 * rate)
        ):
            continue
        if slot(p) != slot(q) or quick(p) != quick(q):
            continue
        out[i] = q
    return out


def read(path, rate):
    if rate:
        x = path[:, None]
        n = len(x)
        p = events.detect(x, rate, 100, 16, "finger")
        levels = [
            float(np.sqrt(np.mean(x[a : min(b, a + round(0.04 * rate))] ** 2)))
            for a, b in zip(p, [*p[1:], n], strict=False)
        ]
        return n, rate, events.rms_blocks(x, rate), p, levels, contacts(x, rate, p)
    info = audio_io.info(path)
    rate = info.samplerate
    if isinstance(path, io.BytesIO):
        path.seek(0)
    alt = []
    original = pa.markers

    def collect(x, *args, **kwargs):
        orig = original(x, *args, **kwargs)
        proposed = contacts(x, rate, orig)
        base = kwargs["start"]
        step = round(rate * 0.005)
        size = step * min(2400, 576000 // step)
        left = base + round(0.25 * rate) if base else 0
        for p, q in zip(orig, proposed, strict=True):
            if left <= base + p < left + size:
                alt.append(base + q)
        return orig

    with body_only(), patch.object(pa, "markers", collect):
        p, en, levels = pa._measure(path, 100, None, "bass", "finger")
    return info.frames, rate, en, p, levels, alt


def audit(k, t, n, r, en, p, v, alt, *, plans=True, engine=None):
    def slot(h):
        key, s, d = pa._position(h, r, 100, None)
        return key, abs(round(1000 * (h / r - s), 1)) >= 400 * d

    def measure(points):
        rows, _ = pa._measurements(
            (points, np.asarray(en), v),
            [],
            "bass",
            r,
            n,
            100,
            None,
            n,
            start=0,
            style="finger",
        )
        return rows

    adj = [(a + b) // 2 for a, b in zip(p, alt, strict=True)]
    old = measure(p)
    linked = {i: j for j, i in match(t, np.array(p) / r, 0.05 + 1e-11)}
    before = {}
    if engine is not None:
        methods = (("current", p), ("engine", engine))
    else:
        half = guard(p, adj, np.asarray(en), r, 0, slot)
        methods = (
            ("current", p),
            ("half", half),
            ("full", guard(p, alt, np.asarray(en), r, 0, slot)),
            ("veto", half),
        )
    for method, points in methods:
        rows = measure(points)
        assert [i["editable"] for i in old] == [i["editable"] for i in rows]
        data = Counter(
            labels=len(t), changed=sum(a != b for a, b in zip(p, points, strict=True))
        )
        for edit in ("all", "edit"):
            pred = [
                row["sample"] / r for row in rows if edit == "all" or row["editable"]
            ]
            data[edit] = len(pred)
            for tol in TOLS:
                data[edit + str(tol)] = len(pair(t, pred, tol))
        if plans:
            for delay in (0, 20):
                refs = [
                    round((s + (0.001 * delay * (-1) ** i if i % 5 == 0 else 0)) * r)
                    for i, s in enumerate(t)
                ]
                origins = (
                    {b: a for a, b in zip(p, points, strict=True) if a != b}
                    if method == "engine"
                    else None
                )
                tree = plan(rows, refs, r, n, require_match=True, origins=origins)
                moved = {
                    i: (ref, d)
                    for i, (ref, _, d) in enumerate(tree)
                    if d and _playable(rows[i], d, r, n, 100, None)
                }
                if method == "veto":
                    moved = {
                        i: (ref, d)
                        for i, (ref, d) in moved.items()
                        if abs(p[i] - ref) * 1000 > 7 * r
                        and abs(p[i] - ref + d) < abs(p[i] - ref)
                        and abs(points[i] - ref + d) < abs(points[i] - ref)
                    }
                if method == "current":
                    before[delay] = moved
                for i, (ref, d) in moved.items():
                    key = str(delay)
                    data[key + "moved"] += 1
                    data[key + "protected"] += int(
                        abs(points[i] - ref) * 1000 <= 7 * r or not rows[i]["editable"]
                    )
                    data[key + "oldnear"] += int(abs(p[i] - ref) * 1000 <= 7 * r)
                    error = points[i] - ref
                    for bucket in (
                        "actual",
                        "unlinked" if i not in linked else "linked",
                        "added" if i not in before[delay] else "retained",
                    ):
                        name = key + bucket
                        data[name] += 1
                        data[name + "pre"] += abs(error) * 1000 / r
                        data[name + "post"] += abs(error + d) * 1000 / r
                        data[name + "bias"] += error * 1000 / r
                        data[name + "after"] += (error + d) * 1000 / r
                        data[name + "worse"] += int(abs(error + d) > abs(error))
                        data[name + "better"] += int(abs(error + d) < abs(error))
                        data[name + "far"] += int(abs(error) * 1000 > 12 * r)
                        data[name + "near"] += int(abs(error) * 1000 <= 7 * r)
                        data[name + "positive"] += int(error + d > 0)
                    if i not in linked:
                        data[key + "unpaired"] += 1
                    elif refs[linked[i]] != ref:
                        data[key + "other"] += 1
                for i, j in linked.items():
                    d = moved.get(i, (None, 0))[1]
                    pre = (points[i] - refs[j]) * 1000 / r
                    post = pre + d * 1000 / r
                    for prefix, take in [
                        ("all", True),
                        ("moves", d != 0),
                        ("new", d != 0 and i not in before[delay]),
                    ]:
                        if not take:
                            continue
                        key = str(delay) + prefix
                        data[key] += 1
                        data[key + "pre"] += abs(pre)
                        data[key + "post"] += abs(post)
                        data[key + "bias"] += pre
                        data[key + "after"] += post
                        data[key + "near"] += int(abs(pre) <= 7)
                        data[key + "far"] += int(abs(pre) > 12)
                        data[key + "worse"] += int(abs(post) > abs(pre) + 1e-10)
                        data[key + "better"] += int(abs(post) < abs(pre) - 1e-10)
                        data[key + "positive"] += int(post > 0)
        yield k, method, data


def summary(paths):
    groups = defaultdict(Counter)
    takes = defaultdict(list)
    for path in paths:
        for line in path.read_text().splitlines():
            name, method, data = json.loads(line)
            groups[name, method].update(data)
            if name in ("filo", "final", "idmt"):
                takes[name, method].append(
                    [
                        data[j]
                        for j in ("labels", "all", "all5", "all10", "all30", "all50")
                    ]
                )
    for (name, method), values in takes.items():
        if method != "engine":
            continue
        a = np.asarray(takes[name, "current"])
        b = np.asarray(values)
        if not np.array_equal(a[:, :2], b[:, :2]):
            raise ValueError("Mismatched takes")
        idx = np.random.default_rng(59183).integers(len(a), size=(4000, len(a)))
        draws = (
            200
            * (b - a)[idx].sum(axis=1)[:, 2:]
            / a[idx][:, :, :2].sum(axis=(1, 2))[:, None]
        )
        print(
            name, "95% F1 delta pp", np.percentile(draws, [2.5, 97.5], axis=0).round(3)
        )

    for key, d in groups.items():
        print(
            *key,
            d["labels"],
            d["changed"],
            [
                d[k]
                for k in (
                    "all",
                    "all5",
                    "all10",
                    "all30",
                    "all50",
                    "edit",
                    "edit5",
                    "edit10",
                    "edit30",
                    "edit50",
                )
            ],
        )
        for delay in ("0", "20"):
            if not d[delay + "moved"]:
                continue
            print(
                delay,
                "moved/guard violation/near old/unpaired/other",
                [
                    d[delay + k]
                    for k in ("moved", "protected", "oldnear", "unpaired", "other")
                ],
            )
            for prefix in ("all", "moves", "new", "actual", "added", "unlinked"):
                p = delay + prefix
                if d[p]:
                    print(
                        prefix,
                        d[p],
                        np.round(
                            [d[p + j] / d[p] for j in ("pre", "post", "bias", "after")],
                            4,
                        ),
                        [
                            d[p + j]
                            for j in ("near", "far", "worse", "better", "positive")
                        ],
                    )


def engine_rows(label, path, t, plans):
    info = audio_io.info(path)
    if isinstance(path, io.BytesIO):
        path.seek(0)
    origins = {}
    q, en, v = pa._measure(path, 100, None, "bass", "finger", origins=origins)
    p = [origins.get(i, i) for i in q]
    return audit(
        label, t, info.frames, info.samplerate, en, p, v, q, plans=plans, engine=q
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    add_inputs(cli)
    cli.add_argument("--yr", type=Path)
    cli.add_argument("--summarize", type=Path, nargs="+")
    for name in ("stops", "damped", "synthetic"):
        cli.add_argument("--" + name, action="store_true")
    cli.add_argument("--engine", action="store_true")
    args = cli.parse_args()
    if args.summarize:
        summary(args.summarize)
    else:
        for key, path, t in sources(args):
            label = "idmt" if key == "idmt" else "final" if key in FINAL else "filo"
            if args.engine:
                result = engine_rows(label, path, t, True)
            else:
                result = audit(label, t, *read(path, None))
            for row in result:
                print(json.dumps(row), flush=True)
        for flag in ("idmt", "first", "fresh", "confirm", "holdout", "retest"):
            setattr(args, flag, None)
        for key, x, rate, t in cases(args):
            if args.engine:
                from scipy.io import wavfile

                wav = io.BytesIO()
                wavfile.write(wav, rate, x.astype(np.float32))
                result = engine_rows(key, wav, t, False)
            else:
                result = audit(key, t, *read(x, rate), plans=False)
            for row in result:
                print(json.dumps(row), flush=True)
