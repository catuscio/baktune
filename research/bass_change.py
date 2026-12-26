"""Identify bass onset losses by stage using the unmodified streaming path."""

import argparse
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch

import numpy as np
from bass_next import recorded
from bass_release import BASE, CONFIRM, FIRST, FRESH, HOLDOUT, RETEST
from groove_transfer import match

import performance_analysis as pa
from core import bass_overlap, events
from studio import audio_io

FINAL = (
    "Take-the-A-Train",
    "Stella-By-Starlight",
    "C-Jam-Blues",
    "Milestones",
    "There-will-never-be-another-you",
    "Sweet-Georgia-Brown",
    "Apple-Jump",
    "Scrapple-From-the-Apple",
    "Isotope",
    "In-a-Mellow-Tone",
    "Alone-Together",
    "Autumn-Leaves",
    "Invitation",
    "Cottontail",
)
SPLITS = {
    "first": FIRST,
    "fresh": FRESH,
    "confirm": CONFIRM,
    "holdout": HOLDOUT,
    "retest": RETEST,
    "final": FINAL,
}


def sources(args):
    for name, stems in SPLITS.items():
        yield from recorded(
            args.idmt if name == "first" else None, getattr(args, name), stems
        )


def body_only():
    """Avoid a second refinement when replaying the pre-contact experiment."""
    return patch.object(pa, "contacts", lambda x, r, points: points, create=True)


def observe(key, path, truth):
    info = audio_io.info(path)
    if isinstance(path, io.BytesIO):
        path.seek(0)
    rate = info.samplerate
    hop = round(0.002 * rate)
    stage = []
    offset = 0
    raw_peaks = events.find_peaks
    raw_markers = pa.markers
    raw_attack = events._attack

    def markers(*pos, **kw):
        nonlocal offset
        start = kw["start"]
        offset = start + (-start) % hop
        return raw_markers(*pos, **kw)

    def peaks(flux, *pos, **kw):
        result = raw_peaks(flux, *pos, **kw)
        if "prominence" in kw:
            all_peaks, props = raw_peaks(flux, prominence=0.03 * flux.max())
            main = set(result[0])
            for p, prom in zip(all_peaks, props["prominences"], strict=True):
                c = int(offset + (p + 15) * hop)
                reason = (
                    "selected"
                    if p in main
                    else "distance"
                    if prom >= kw["prominence"][p]
                    else "threshold"
                )
                stage.append((c, reason))
        return result

    def attack(x, r, c, *args):
        y = raw_attack(x, r, c, *args)
        stage.append((offset + c, "rejected" if y is None else "accepted"))
        return y

    with (
        body_only(),
        patch.object(events, "find_peaks", peaks),
        patch.object(events, "_attack", attack),
        patch.object(pa, "markers", markers),
    ):
        data = pa._measure(path, 100, None, "bass", "finger")
    rows, _ = pa._measurements(
        data,
        [],
        "bass",
        rate,
        info.frames,
        100,
        None,
        info.frames,
        start=0,
        style="finger",
    )
    return {
        "key": key,
        "rate": rate,
        "truth": truth,
        "pred": data[0],
        "edit": [r["sample"] for r in rows if r["editable"]],
        "peaks": sorted(set(stage)),
    }


def summarize(paths):
    groups = defaultdict(list)
    for path in paths:
        for line in path.read_text().splitlines():
            row = json.loads(line)
            groups["idmt" if row["key"] == "idmt" else "filo"].append(row)
    for group, takes in groups.items():
        counts = Counter()
        errors = []
        medians = []
        for row in takes:
            r = row["rate"]
            truth = np.array(row["truth"])
            pred = np.array(row["pred"]) / r
            peaks = row["peaks"]
            stages = {
                name: np.array([p / r for p, k in peaks if k == name])
                for name in ("accepted", "rejected", "distance", "threshold")
            }
            pairs = list(match(truth, pred, 0.05 + 1e-11))
            paired = {i for i, j in pairs}
            found = {j for i, j in pairs}
            signed = np.asarray([1000 * (pred[j] - truth[i]) for i, j in pairs])
            errors.extend(signed)
            if len(signed):
                medians.append(float(np.median(signed)))
            counts.update(
                labels=len(truth),
                detected=len(pred),
                matched=len(pairs),
                tight=len(list(match(truth, pred, 0.005 + 1e-11))),
            )
            for i, t in enumerate(truth):
                if i in paired:
                    continue
                if (i and t - truth[i - 1] < 0.065) or (
                    i + 1 < len(truth) and truth[i + 1] - t < 0.065
                ):
                    counts["close"] += 1
                if np.min(abs(pred - t), initial=1) <= 0.05:
                    counts["competing"] += 1
                    continue
                for name, v in stages.items():
                    if np.min(abs(v - t), initial=1) <= 0.05:
                        counts[name] += 1
                        break
                else:
                    counts["no_peak"] += 1
            for j, p in enumerate(pred):
                if j not in found:
                    counts[
                        "extra_near"
                        if np.min(abs(truth - p), initial=1) <= 0.05
                        else "extra_far"
                    ] += 1
        print(group, len(takes), dict(counts))
        print(
            "signed ms",
            np.percentile(errors, [10, 25, 50, 75, 90]),
            "take medians",
            np.percentile(medians, [0, 25, 50, 75, 100]),
        )
        for a, b in [(-51, -10), (-10, -5), (-5, 5), (5, 10), (10, 51)]:
            print(a, b, sum(a <= v < b for v in errors))


def locate(y, rate, points, rule):
    """Locate a sustained prediction error increase in the accepted attack."""
    s = max(1, round(rate / 4000))
    p = np.array(points, dtype=int)
    out = p.copy()
    valid = np.flatnonzero((p >= 240 * s) & (p + 160 * s <= len(y)))
    mids = np.arange(35, 67)
    nl, nr = mids - 15, 85 - mids
    for start in range(0, len(valid), 32):
        idx = valid[start : start + 32]
        w = np.lib.stride_tricks.sliding_window_view(y, 400 * s)[p[idx] - 240 * s]
        x = w.reshape(len(idx), 400, s).mean(axis=-1, dtype=float)
        windows = np.lib.stride_tricks.sliding_window_view(x, 18, axis=-1)
        a = np.ascontiguousarray(windows[:, :111, :14])
        at = a.transpose(0, 2, 1)
        ridge = np.maximum(1e-12, np.mean(a * a, axis=(1, 2)) * 0.01)
        beta = np.linalg.solve(
            at @ a + np.eye(14) * ridge[:, None, None], at @ windows[:, :111, -1:]
        )
        e = windows[:, 3:, -1] - np.einsum(
            "ijk,ik->ij", windows[:, 3:, :14], beta[..., 0]
        )
        v = np.maximum(1e-15, np.mean(e.reshape(len(idx), 95, 4) ** 2, axis=-1))
        left = np.cumsum(v[:, 15:85], axis=1)[:, nl - 1] / nl
        right = np.cumsum(v[:, 84:14:-1], axis=1)[:, nr - 1] / nr
        j = np.argmin(nl * np.log(left) + nr * np.log(right), axis=1)
        rows = np.arange(len(idx))
        m = mids[j]
        noise = left[rows, j]
        front = v[rows[:, None], m[:, None] + np.arange(18)]
        select = (
            (m >= 39)
            & (m <= 53)
            & (right[rows, j] >= 4 * noise)
            & (front[:, :6].mean(axis=1) >= 2 * noise)
            & (front[:, 6:].mean(axis=1) >= 4 * noise)
        )
        if rule == "quick":
            body = x[
                rows[:, None], 4 * (np.minimum(55, m[:, None]) + 5) + np.arange(160)
            ]
            blocks = np.mean(body.reshape(len(idx), 8, 20) ** 2, axis=2)
            select &= np.argmax(blocks, axis=1) < 4
        out[idx[select]] += (m[select] - 55) * 4 * s
    return out.tolist()


def candidate(rule):
    def select(x, rate, centers, refined):
        points = BASE(x, rate, centers, refined)
        if not points or points != list(centers):
            return points
        y = x[:, 0] if x.shape[1] == 1 else x[:, np.argmax(np.sum(x * x, axis=0))]
        return locate(y, rate, points, rule)

    return select


def recover():
    """Test quiet peaks with a sustained residual change and a new pitched body."""
    candidates = []
    original = events.find_peaks

    def peaks(flux, *args, **kwargs):
        if "prominence" in kwargs:
            broad = original(
                flux, distance=kwargs["distance"], prominence=kwargs["prominence"] * 0.5
            )
            candidates[:] = [
                int(k)
                for k, h in zip(broad[0], broad[1]["prominences"], strict=True)
                if h < kwargs["prominence"][k]
            ]
        return original(flux, *args, **kwargs)

    def select(x, rate, centers, refined):
        from bisect import bisect_left, insort

        points = BASE(x, rate, centers, refined)
        hop = round(0.002 * rate)
        y = x[:, 0] if x.shape[1] == 1 else x[:, np.argmax(np.sum(x * x, axis=0))]
        span = round(0.064 * rate)
        weak = [
            (i + 15) * hop
            for i in candidates
            if (i + 15) * hop >= span and (i + 15) * hop + span < len(y)
        ]
        for c, p in zip(weak, locate(y, rate, weak, "innovation"), strict=True):
            if c == p or p < span:
                continue
            i = bisect_left(points, p)
            if (i and p - points[i - 1] < 0.090 * rate) or (
                i < len(points) and points[i] - p < 0.090 * rate
            ):
                continue
            before = y[p - span : p]
            after = y[p : p + span]
            if np.mean(after**2) < 2 * np.mean(before**2):
                continue
            harmonic, periodicity = events._pitched_rise(before, after, rate)
            if harmonic >= 0.5 and periodicity >= 0.1:
                insort(points, p)
        return points

    return peaks, select


def evaluate(args):
    from time import process_time

    from bass_release import cases, score

    def inputs():
        yield from cases(args)
        for _, p, t in recorded(None, args.final, FINAL):
            yield "final", p, None, t

    peaks, select = (
        recover()
        if args.variant == "recover"
        else (
            events.find_peaks,
            BASE if args.variant == "current" else candidate(args.variant),
        )
    )
    with (
        body_only(),
        patch.object(events, "find_peaks", peaks),
        patch.object(bass_overlap, "select_bass", select),
    ):
        for group, x, r, t in inputs():
            start = process_time()
            counts = score(x, r, t)
            print(json.dumps([group, *counts, process_time() - start]), flush=True)


def compare(paths):
    """Rows must cover the same takes in the same order."""

    def load(path):
        groups = defaultdict(list)
        for line in path.read_text().splitlines():
            name, *scores = json.loads(line)
            key = "filo34" if name in SPLITS and name != "final" else name
            groups[key].append((name, scores))
        return groups

    a, b = map(load, paths)
    if a.keys() != b.keys() or not a:
        raise ValueError("Expected the same sets")
    for key, rows in a.items():
        if [(k, v[0]) for k, v in rows] != [(k, v[0]) for k, v in b[key]]:
            raise ValueError("Check set order and number of labels")
        x, y = (np.asarray([v for _, v in report[key]]) for report in (a, b))
        print(key, len(x))
        for z in (x, y):
            s = z.sum(axis=0)
            print(
                s[:-1].astype(int),
                "unmatched",
                (s[6] - s[7:11]).astype(int),
                "F1%",
                np.round(200 * s[2:6] / (s[0] + s[1]), 3),
                "CPU",
                round(s[-1], 2),
            )
        if key in ("filo34", "idmt", "final"):
            draws = np.random.default_rng(59183).integers(len(x), size=(4000, len(x)))

            def sample(z, draws=draws):
                t = z[draws].sum(axis=1)
                return 200 * t[:, 2:6] / (t[:, 0] + t[:, 1])[:, None]

            print(
                "95% F1 delta pp",
                np.percentile(sample(y) - sample(x), [2.5, 97.5], axis=0).round(3),
            )
            print("takes losing TP", (y[:, 2:6] < x[:, 2:6]).sum(axis=0))


def reasons(args):
    """Track eligibility changes independently from note correspondence."""
    groups = defaultdict(Counter)
    for name, path, _ in sources(args):
        info = audio_io.info(path)
        rows = []
        for select in (BASE, candidate("innovation")):
            if isinstance(path, io.BytesIO):
                path.seek(0)
            with body_only(), patch.object(bass_overlap, "select_bass", select):
                data = pa._measure(path, 100, None, "bass", "finger")
            result, _ = pa._measurements(
                data,
                [],
                "bass",
                info.samplerate,
                info.frames,
                100,
                None,
                info.frames,
                start=0,
                style="finger",
            )
            rows.append(result)
        key = "idmt" if name == "idmt" else "final" if name in FINAL else "filo"
        for a, b in zip(*rows, strict=True):
            if a["editable"] != b["editable"]:
                reason = b if a["editable"] else a
                side = "lost" if a["editable"] else "gained"
                groups[key][side, reason["articulation"] or reason["flags"]] += 1
    for key, count in groups.items():
        print(key, count)


def add_inputs(cli):
    for arg in ["idmt", *SPLITS]:
        cli.add_argument("--" + arg, type=Path)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    add_inputs(cli)
    cli.add_argument("--summarize", type=Path, nargs="+")
    cli.add_argument("--variant", choices=["current", "innovation", "quick", "recover"])
    cli.add_argument("--yr", type=Path)
    for name in ("synthetic", "stops", "damped"):
        cli.add_argument("--" + name, action="store_true")
    cli.add_argument("--compare", type=Path, nargs=2)
    cli.add_argument("--reasons", action="store_true")
    args = cli.parse_args()
    if args.reasons:
        reasons(args)
        raise SystemExit
    if args.compare:
        compare(args.compare)
        raise SystemExit
    if args.variant:
        evaluate(args)
        raise SystemExit
    if args.summarize:
        summarize(args.summarize)
        raise SystemExit
    for key, path, truth in sources(args):
        print(json.dumps(observe(key, path, truth)), flush=True)
