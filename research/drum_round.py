"""Paired local residual spill experiment. See drum_round.md."""

import argparse
import os
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch

import kit_enst
import kit_transfer
import numpy as np

from core import mic_balance as mic


def residual(power, which, eligible, samples, rate, guarded):
    """Demand weak direct energy and compatibility with a measured donor path."""
    result = np.zeros(len(which), dtype=bool)
    level = mic._db(power.sum(axis=2))
    loud = level - np.percentile(level, 94, axis=0)
    for receiver, band in ((1, slice(1, 3)), (2, slice(4, 7))):
        own = which == receiver
        if own.sum() < 6 or not (eligible & own).any():
            continue
        body = mic._db(power[:, :, band].sum(axis=2))
        rel = body - np.percentile(body, 94, axis=0)
        times = samples[own]
        separated = np.diff(times) > round(0.055 * rate)
        target = eligible & own & (rel[:, receiver] < -12)
        target[own] &= np.r_[True, separated] & np.r_[separated, True]
        alone = ~mic._near(times, samples, round(0.018 * rate))
        for donor in range(3):
            if receiver == donor:
                continue
            strong = (which == donor) & (loud[:, donor] >= -8)
            solo = strong & alone & (body[:, donor] > -75)
            if solo.sum() < 5:
                continue
            path = body[:, receiver] - body[:, donor]
            q1, q3 = np.percentile(path[solo], [25, 75])
            if q3 - q1 > 6:
                continue
            check = True
            if guarded:
                profile = mic._db(power[:, receiver]) - mic._db(power[:, donor])
                median = np.median(profile[solo], axis=0)
                lag = samples - round(0.001 * rate)
                check = np.all(profile <= median + 3, axis=1) & (
                    np.searchsorted(samples[strong], samples - round(0.008 * rate))
                    < np.searchsorted(samples[strong], lag, side="right")
                )
            result |= (
                check
                & target
                & (path <= q3)
                & (path >= q1 - 4)
                & (rel[:, donor] - rel[:, receiver] > 8)
                & (loud[:, donor] - loud[:, receiver] > 6)
                & mic._near(samples[strong], samples, round(0.008 * rate))
            )
    return result


def controls():
    """An isolated spill can be flagged. Never veto rapid hits or independent air."""
    rate = 48000
    which = np.repeat([0, 1], 7)
    times = np.arange(len(which)) * rate
    times[7] = times[6] + 144
    power = np.ones((len(which), 3, 7))
    power[:8, 1] = 0.001
    eligible = which == 1

    def flagged():
        return np.flatnonzero(
            residual(power, which, eligible, times, rate, True)
        ).tolist()

    if flagged() != [7]:
        raise ValueError("Missing delayed spill control")
    for ms in (10, 16, 24, 40, 55):
        times[8] = times[7] + 48 * ms
        if flagged():
            raise ValueError("Rapid pair lost")
    times[8] = 8 * rate
    power[7, 1, -1] *= 4
    if flagged():
        raise ValueError("Independent band lost")


def engine(paths):
    context = {}
    drops = {"candidate": set(), "guarded": set()}
    original_model, original_axis = mic._model_review, mic._off_axis

    def observe(
        events, power, prior, rising, roles, which, samples, rate, mask, evidence
    ):
        context["samples"] = samples[~mask]
        context["rate"] = rate
        status = {}
        original_model(
            events, power, prior, rising, roles, which, samples, rate, mask, status
        )
        if "drums" in status:
            if status["drums"]["status"] != "evidence":
                raise RuntimeError("Optional inference failed")
            pack_calls["evidence"] += 1

    def audit(power, shell, which, eligible):
        mask = original_axis(power, shell, which, eligible)
        samples = context["samples"]
        for key, removed in drops.items():
            candidate = residual(
                power,
                which,
                eligible & ~mask,
                samples,
                context["rate"],
                key == "guarded",
            )
            for k in np.flatnonzero(candidate):
                removed.add((tuple(kit_enst.ROLES)[which[k]], samples[k]))
        return mask

    with (
        patch.object(mic, "_model_review", observe),
        patch.object(mic, "_off_axis", audit),
    ):
        base = baseline(paths)["fused"]
    result = {"base": base}
    for key, removed in drops.items():
        variant = defaultdict(list)
        for role, points in base.items():
            for t, editable in points:
                if (role, t) in removed:
                    if editable:
                        raise ValueError("Editable hit vetoed")
                else:
                    variant[role].append((t, editable))
        result[key] = variant
    return result


baseline = kit_enst.engine
pack_calls = Counter()


def synthetic(first):
    from scipy.io import wavfile

    totals = defaultdict(Counter)
    with tempfile.TemporaryDirectory() as folder:
        paths = {role: Path(folder) / (role + ".wav") for role in kit_enst.ROLES}
        for seed in range(first, first + 6):
            waves, labels, _width = kit_transfer.simulate(44100, seed, soft=True)
            for role, path in paths.items():
                wavfile.write(path, 44100, waves[role + "1"])
            estimates = engine(paths)
            for role in paths:
                times = [row[role] for row in labels if role in row]
                for arm, roles in estimates.items():
                    totals[arm].update(
                        kit_enst.measure(times, [], [0] * len(times), roles[role], 5)
                    )
    print(dict(totals))


def main():
    controls()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--packs", type=Path)
    parser.add_argument("--drummer", type=int, choices=(1, 2, 3))
    parser.add_argument("--stress", action="store_true")
    parser.add_argument("--seed", type=int, default=903051)
    args = parser.parse_args()
    from models import registry

    if not registry.ROOT.resolve().is_relative_to(Path.home()) or registry.active():
        raise RuntimeError("Expected clean private home")
    if args.packs:
        for key in ("runtime", "drums"):
            registry.manage(
                "import", key, args.packs.resolve() / registry.PACKS[key].filename
            )
        registry.manage("enable", "drums")
        if set(registry.active()) != {"drums"}:
            raise RuntimeError("Pack not active")
    if args.stress:
        synthetic(args.seed)
        return
    with patch.object(kit_enst, "engine", engine):
        data = kit_enst.evaluate(args.root, False, args.drummer)
    for arm, scores in data["pooled"].items():
        for ms in kit_enst.TOLERANCES:
            print(
                arm,
                ms,
                *[
                    scores[ms]["all"][key]
                    for key in (
                        "tp",
                        "fp",
                        "quiet_tp",
                        "simultaneous_tp",
                        "editable_tp",
                        "editable_fp",
                        "near_other_fp",
                    )
                ],
            )


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory() as home,
        patch.dict(os.environ, HOME=str(Path(home).resolve())),
    ):
        main()
        print("Pack calls", pack_calls["evidence"])
