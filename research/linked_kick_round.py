"""Candidate guard on unique close-mic kicks, without changing the engine."""

import argparse
import hashlib
import os
import tempfile
from collections import Counter, defaultdict
from dataclasses import replace
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

import kit_enst as enst
import kit_transfer
import numpy as np
from scipy.io import wavfile

from core import mic_balance as mic


def kick_spill(power, prior, which, eligible):
    """Input uses reviewed K/S/H rows, before optional model filtering."""
    mask = np.zeros(len(which), dtype=bool)
    ids = np.flatnonzero(which == 0)
    if len(ids) < 12 or not eligible[ids].any():
        return mask
    level = mic._db(power[ids, 0])
    low = level[:, 0]
    lo, hi = np.percentile(low, [25, 75])
    direct = low >= hi
    for _ in range(16):
        split = low >= (lo + hi) / 2
        if split.sum() < 3 or (~split).sum() < 3:
            return mask
        centers = np.median(low[~split]), np.median(low[split])
        if centers == (lo, hi):
            break
        lo, hi = centers
    if hi - lo < 10:
        return mask
    colour = low - np.median(level[:, 1:], axis=1)
    rise = low - mic._db(prior[ids, 0, 0])
    mask[ids] = (
        eligible[ids]
        & (low < (lo + hi) / 2)
        & (colour < np.median(colour[direct]) - 6)
        & (rise < 10)
    )
    return mask


def witness(power, prior, which, samples, rate, mask):
    """The same peer must lead in relative bass and carry a nearby rising attack."""
    if not mask.any():
        return mask
    low = mic._db(power[:, :, 0])
    relative = low - np.percentile(low, 94, axis=0)
    rise = mic._db(power.sum(axis=2)) - mic._db(prior.sum(axis=2))
    found = np.zeros_like(mask)
    for donor in (1, 2):
        direct = (which == donor) & (rise[:, donor] >= 6)
        found |= (relative[:, donor] > relative[:, 0] + 6) & mic._near(
            samples[direct], samples, round(0.008 * rate)
        )
    return mask & found


original = enst.engine
counts = Counter()


def engine(paths, frozen):
    context = {}
    removed = {"guard": set(), "witness": set()}
    model, axis = frozen._model_review, frozen._off_axis
    actual = mic.review

    def observe(
        events, power, prior, rising, roles, which, samples, rate, mask, evidence
    ):
        if roles != ["kick", "snare", "hat"]:
            raise ValueError("Wrong role order")
        context["samples"] = samples[~mask]
        context["rate"] = rate
        context["prior"] = prior[~mask]
        status = {}
        model(events, power, prior, rising, roles, which, samples, rate, mask, status)
        if "drums" in status:
            if status["drums"]["status"] != "evidence":
                raise RuntimeError("Model failed")
            counts["model"] += 1

    def audit(power, shell, which, eligible):
        mask = axis(power, shell, which, eligible)
        ids = kick_spill(power, context["prior"], which, eligible & ~mask)
        paired = witness(
            power, context["prior"], which, context["samples"], context["rate"], ids
        )
        for name, drops in (("guard", ids), ("witness", paired)):
            if drops.any():
                counts[name] += 1
            removed[name].update(context["samples"][drops])
        return mask

    def paired(output, streams, rate, model_evidence=None):
        changed = output.copy()
        frozen.review(output, streams, rate)
        evidence = {}
        actual(changed, streams, rate, evidence)
        if "drums" in evidence and evidence["drums"]["status"] != "evidence":
            raise RuntimeError("Current inference failed")
        matched = set()
        for (tag, old), (new_tag, event) in zip(output, changed, strict=True):
            expected = old
            if old.instrument == "kick" and old.sample in removed["witness"]:
                expected = replace(
                    old,
                    confidence=0.55,
                    articulation="bleed",
                    protected=True,
                    guard_neighbors=True,
                )
                if old.editable or old == expected:
                    raise ValueError("Expected a noneditable live marker")
                matched.add(old.sample)
            if tag != new_tag or event != expected:
                raise ValueError("Actual source differs from frozen proposal")
        if matched != removed["witness"]:
            raise ValueError("Missing changed marker")
        counts["verified"] += len(matched)
        counts["checked"] += len(output)

    with (
        patch.object(frozen, "_off_axis", audit),
        patch.object(frozen, "_model_review", observe),
        patch.object(mic, "review", paired),
    ):
        base = original(paths)["fused"]
    old = base["kick"]
    result = {"base": base}
    for name, hits in removed.items():
        if any(editable for t, editable in old if t in hits):
            raise ValueError("Editable hit removed")
        new = [(t, e) for t, e in old if t not in hits]
        if len(old) - len(new) != len(hits):
            raise ValueError("Ambiguous marker identity")
        result[name] = defaultdict(list, {**base, "kick": new})
    return result


def synthetic(frozen):
    scores = defaultdict(Counter)
    with tempfile.TemporaryDirectory() as folder:
        paths = {role: Path(folder) / (role + ".wav") for role in enst.ROLES}
        for start in (903051, 913051):
            for seed in range(start, start + 6):
                for rate in (44100, 48000):
                    waves, labels, _ = kit_transfer.simulate(rate, seed, soft=True)
                    for role, path in paths.items():
                        wavfile.write(path, rate, waves[role + "1"])
                    with patch.object(enst, "RATE", rate):
                        results = engine(paths, frozen)
                        truth = [r["kick"] for r in labels if "kick" in r]
                        for arm, roles in results.items():
                            for ms in (5, 20):
                                scores[rate, arm, ms].update(
                                    enst.measure(
                                        truth, [], [0] * len(truth), roles["kick"], ms
                                    )
                                )
    return scores


def main():
    from models import registry

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--stress", action="store_true")
    parser.add_argument("--drummer", type=int, choices=(1, 2, 3))
    parser.add_argument("--packs", type=Path)
    parser.add_argument("baseline", type=Path)
    args = parser.parse_args()
    if (
        hashlib.sha256(args.baseline.read_bytes()).hexdigest()
        != "f68791083f333e8c25a0c0554cff44da2bd7c718c5ca663686cac96fe9e7a587"
    ):
        raise ValueError("Expected d9c814b mic_balance.py")
    spec = spec_from_file_location("frozen_mic", args.baseline)
    if not spec or not spec.loader:
        raise ValueError("Expected Python module")
    frozen = module_from_spec(spec)
    spec.loader.exec_module(frozen)
    if not registry.ROOT.resolve().is_relative_to(Path.home()) or registry.active():
        raise ValueError("Expected clean home")
    if args.packs:
        for key in ("runtime", "drums"):
            registry.manage(
                "import", key, args.packs.resolve() / registry.PACKS[key].filename
            )
        registry.manage("enable", "drums")
        if set(registry.active()) != {"drums"}:
            raise ValueError("Pack not enabled")
    if args.stress:
        scores = synthetic(frozen)
    else:
        with patch.object(enst, "engine", lambda paths: engine(paths, frozen)):
            data = enst.evaluate(args.root, False, args.drummer)
        scores = {
            (group, arm, ms): rows[ms][group]
            for arm, rows in data["pooled"].items()
            for ms in enst.TOLERANCES
            for group in ("kick", "all")
        }
    for key, c in sorted(scores.items()):
        print(
            *key,
            *(
                c[k]
                for k in (
                    "tp",
                    "fp",
                    "quiet_tp",
                    "simultaneous_tp",
                    "editable_tp",
                    "editable_fp",
                )
            ),
            round(200 * c["tp"] / (c["labels"] + c["tp"] + c["fp"]), 2),
        )
    print(counts)


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory() as tmp,
        patch.dict(os.environ, HOME=str(Path(tmp).resolve())),
    ):
        main()
