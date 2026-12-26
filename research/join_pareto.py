"""Pareto screen of existing near-ties with a strict bound on rechecks."""

import argparse
import json
from functools import lru_cache
from time import process_time
from unittest.mock import patch

import joins_transfer as suite
import numpy as np
from join_round import probe
from scipy.signal import butter, sosfiltfilt

import adaptive_joins as joins

FRESH = {"new1": (7261226, 4), "new2": (7262326, 4), "new3": (7263426, 4)}


@lru_cache(maxsize=4)
def filters(rate):
    return [
        butter(3, (lo, min(hi, 0.46 * rate)), fs=rate, btype="bandpass", output="sos")
        for lo, hi in ((38, 215), (290, 3300), (4200, 15500))
    ]


def screen(x, renders, rate):
    plans = [plan for plan, _ in renders]
    centers = [p + n // 2 for plan in plans for p, _, n, _ in plan]
    pad = round(0.080 * rate) + max(abs(d) for plan in plans for _, d, _, _ in plan)
    if (
        min(centers) < pad
        or max(centers) + pad > len(x)
        or max(centers) - min(centers) + 2 * pad > 0.6 * rate
    ):
        return None
    lo, hi = min(centers) - pad, max(centers) + pad

    def clip(y):
        z = y[lo:hi]
        return np.column_stack((z, z.mean(axis=1))) if z.shape[1] > 1 else z

    tracks = np.column_stack([clip(x), *[clip(y) for _, y in renders]])
    profiles = np.zeros((len(plans), 2, 2))
    h = round(0.010 * rate)
    short = round(0.006 * rate)
    for sos in filters(rate):
        dry, *outs = np.split(sosfiltfilt(sos, tracks, axis=0), len(plans) + 1, axis=1)
        for k, (plan, wet) in enumerate(zip(plans, outs, strict=True)):
            prev = 0
            for p, d, n, _ in plan:
                idx = p + n // 2 + np.arange(-h, h)
                w = np.sin(np.pi / 2 * np.clip((idx - p) / (n - 1), 0, 1))[:, None] ** 2
                expected = (1 - w) * dry[idx - lo - prev] ** 2 + w * dry[
                    idx - lo - d
                ] ** 2
                actual = wet[idx - lo] ** 2
                for j, window in enumerate((slice(h - short, h + short), slice(None))):
                    db = 10 * np.log10(
                        (actual[window].mean(0) + 1e-8)
                        / (expected[window].mean(0) + 1e-8)
                    )
                    profiles[k, j, 0] = max(profiles[k, j, 0], -db.min())
                    profiles[k, j, 1] = max(profiles[k, j, 1], db.max())
                prev = d
    return profiles


def rerank(x, rate, inst, hits, plan, y, review, backups, severe, groups=None):
    if not backups:
        return None, False
    limits = (3.5, 2.5) if severe else (2.0, 1.2)
    if review["status"] == "PASS" and all(
        loss < limits[0] and gain < limits[1] for loss, gain in probe(x, y, plan, rate)
    ):
        return None, False
    renders = [(plan, y)]
    for option in backups:
        if option != plan:
            renders.append((option, joins.render_performance(x, option)))
        if len(renders) == 3:
            break
    profiles = screen(x, renders, rate)
    if profiles is None:
        return None, False
    delta = profiles[0] - profiles
    improvements = np.where(
        (delta >= -1e-6).all(axis=(1, 2)), delta.sum(axis=(1, 2)), 0.0
    )
    k = int(improvements.argmax())
    if improvements[k] < 0.2:
        return None, True
    alt, wet = renders[k]
    after = joins.check_joins(
        x,
        wet,
        alt,
        rate,
        240,
        hits,
        groups or {},
        inst,
        start=0,
        intent={"source": rate // 2, "destination": rate // 2 + alt[0][1]},
    )
    if (
        after["status"] != "PASS"
        or after["integrity"] != "PASS"
        or not joins._prefer(after, review)
    ):
        return None, True
    if (
        [e[1] for e in alt] != [e[1] for e in plan]
        or not np.isfinite(wet).all()
        or wet.min() < -1
        or wet.max() >= 1
    ):
        raise ValueError("Bad movement or render")
    return (alt, wet), True


def run(split, severe):
    rows = []
    original = joins._joint
    for inst, rate, hits, x, edits in suite.schedules(split):
        ties = []

        def capture(left, right, rate, backups, ties=ties):
            selected = original(left, right, rate, backups)
            ties.extend(backups)
            return selected

        x.flags.writeable = False
        with patch.object(joins, "_joint", capture):
            a = process_time()
            plan, y, review = joins.refine(
                x, edits, rate, hits, inst, rate // 2, tempo=240, with_audio=True
            )
            b = process_time()
        if review["integrity"] != "PASS":
            raise ValueError("Baseline integrity failed")
        c = process_time()
        result, probed = rerank(x, rate, inst, hits, plan, y, review, ties, severe)
        d = process_time()
        before = suite.deviations(x, y, plan, rate)
        after = suite.deviations(x, result[1], result[0], rate) if result else before
        nonpass = review["status"] != "PASS"
        rows.append(
            (
                *before,
                *after,
                b - a,
                d - c,
                probed,
                result is not None,
                nonpass,
                nonpass and not result,
            )
        )
    values = np.array(rows)
    scores = values[:, :4]
    totals = values[:, 4:].sum(axis=0)
    print(
        json.dumps(
            {
                "split": split,
                "severe": severe,
                "n": len(rows),
                "mean": scores.mean(0).tolist(),
                "median": np.median(scores, axis=0).tolist(),
                "worst": scores.max(0).tolist(),
                "worse": (scores[:, 2:] > scores[:, :2] + 1e-5).sum(0).tolist(),
                "totals": totals.tolist(),
                "cpu_ratio": totals[1] / totals[0],
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=["dev", *FRESH])
    parser.add_argument("--severe", action="store_true")
    args = parser.parse_args()
    with patch.dict(suite.SPLITS, FRESH):
        run(args.split, args.severe)
