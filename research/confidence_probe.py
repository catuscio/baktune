"""Local-only diagnostic of marker scores. No training, calibration or edits."""

import argparse
import hashlib
import io
import json
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import NamedTuple

import kit_external as kit
import numpy as np
import real_snare_next as acoustic
from groove_transfer import match
from precise_guitar import sample
from scipy.io import wavfile
from strings_transfer import tracks

from analyze import onset_events
from core import onsets
from core.fusion import fuse
from evaluate_onsets import synthetic
from performance_analysis import _measure, _measurements
from studio import audio_io


class Marker(NamedTuple):
    sample: int
    confidence: float
    editable: bool


class Take(NamedTuple):
    cluster: int
    rate: int
    truth: list[int]
    markers: list
    strings: bool = False


def drums(path, cluster, truth, rate, role="snare"):
    return Take(cluster, rate, truth, onset_events(path, role))


def controls(folder):
    for seed in range(101, 111):
        for decay in (42, 20, 14):
            manifest = synthetic(folder, seed=seed, snare_decay=decay)
            for row in json.loads(manifest.read_text())["tracks"]:
                if row["kind"] == "snare":
                    yield drums(
                        folder / row["wav"],
                        seed,
                        [round(48000 * t) for t in row["onsets"]],
                        48000,
                    )


def virtuosity(folder, root):
    bank = acoustic.library(root)
    path = folder / "snare.wav"
    for wet in (0, 0.5):
        for i, (_, notes) in enumerate(acoustic.schedule(*bank)):
            wavfile.write(path, acoustic.RATE, acoustic.render(notes, wet))
            truth = [t for t, (kind, *_), _ in notes if kind == "snare"]
            yield drums(path, i, truth, acoustic.RATE)


def mdb(root):
    paths = sorted(root.glob("*_Drum.wav"))
    kit.verify(
        [*paths, *root.glob("*_subclass.txt")],
        "51995d04e1449d07f60852f85c19366bf7b03694ca39a0d5bb38f85fdf82e236",
    )
    for i, path in enumerate(paths):
        name = path.stem.removesuffix("_Drum")
        rows = (root / (name + "_subclass.txt")).read_text().splitlines()
        truth = []
        for p in sorted(round(float(row.split()[0]) * kit.RATE) for row in rows):
            if not truth or p - truth[-1] > round(0.010 * kit.RATE):
                truth.append(p)
        yield drums(path, i, truth, kit.RATE, "drum")


def groove(folder, bank, midi, validation):
    for i, notes in enumerate(kit.schedules(midi, validation)):
        channels, truth = kit.render(notes, bank, 21 * kit.RATE)
        paths = {}
        groups = {}
        for tag, x in zip(kit.MICS, channels, strict=True):
            path = folder / (tag + ".wav")
            wavfile.write(path, kit.RATE, x)
            paths[tag] = path
            groups[tag] = onset_events(path, "snare" if tag == "bottom1" else tag[:-1])
        merged = defaultdict(list)
        for tag, e in fuse(groups, paths, kit.RATE):
            if tag != "bottom1":
                merged[tag[:-1]].append(e)
        for voice in kit.SAMPLES:
            yield Take(
                i,
                kit.RATE,
                [t for t, _ in truth[voice]],
                sorted(merged[voice], key=lambda e: e.sample),
            )


def strings(cluster, wav, truth, voice, style):
    info = audio_io.info(io.BytesIO(wav))
    data = _measure(io.BytesIO(wav), 100, None, voice, style)
    rows, _ = _measurements(
        data,
        [],
        voice,
        info.samplerate,
        info.frames,
        100,
        None,
        info.frames,
        start=0,
        style=style,
    )
    markers = [Marker(r["sample"], r["confidence"], bool(r["editable"])) for r in rows]
    return Take(
        cluster,
        info.samplerate,
        [round(t * info.samplerate) for t in truth],
        markers,
        True,
    )


def guitar(root):
    for player, _, name, _, digest, truth in sample(root):
        wav = (root / "stems" / name).read_bytes()
        if hashlib.sha256(wav).hexdigest() != digest:
            raise ValueError("Unexpected AG-PT-set file")
        yield strings(player, wav, truth, "guitar", "picked")


def bass(root):
    for i, (label, _, _, wav, truth) in enumerate(tracks(root, None)):
        if label == "bass":
            yield strings(i, wav, truth, "bass", "finger")


def selected(take, policy):
    if policy == "normal":
        return take.markers if take.strings else onsets.select(take.markers, "normal")
    if policy == "edit":
        return (
            [m for m in take.markers if m.editable]
            if take.strings
            else onsets.select(take.markers, "edit")
        )
    parent, _, cutoff = policy.partition(":")
    if not cutoff:
        parent, cutoff = "normal", policy
    return [m for m in selected(take, parent) if m.confidence >= float(cutoff)]


def stats(takes, ms, policy):
    scored = []
    fixed_edit_matches = 0
    counts = defaultdict(lambda: np.zeros(3, dtype=int))
    for take in takes:
        markers = selected(take, policy)
        times = [m.sample for m in markers]
        if times != sorted(times) or take.truth != sorted(take.truth):
            raise ValueError("Unordered times")
        correct = {j for _, j in match(take.truth, times, round(ms * take.rate / 1000))}
        if policy == "normal":
            fixed_edit_matches += sum(bool(markers[j].editable) for j in correct)
        counts[take.cluster] += (len(take.truth), len(markers), len(correct))
        scored.extend((m.confidence, i in correct) for i, m in enumerate(markers))
    matrix = np.array(list(counts.values()))
    n, p, h = map(int, matrix.sum(axis=0))
    summary: dict[str, int | float | list | None] = {
        "labels": n,
        "predicted": p,
        "matches": h,
        "recall": h / n if n else None,
        "precision": h / p if p else None,
    }
    if policy == "normal":
        summary["fixed_edit_matches"] = fixed_edit_matches
    if not p:
        return summary, matrix
    score, hit = np.asarray(scored, dtype=float).T
    if np.any((score < 0) | (score > 1) | ~np.isfinite(score)):
        raise ValueError("Invalid confidence")
    bins = np.minimum(9, np.floor(score * 10).astype(int))
    profile = []
    ece = 0.0
    for b in np.unique(bins):
        keep = bins == b
        actual = float(hit[keep].mean())
        mean = float(score[keep].mean())
        ece += abs(actual - mean) * keep.mean()
        profile.append(
            {"lo": int(b) / 10, "n": int(keep.sum()), "mean": mean, "rate": actual}
        )
    _, groups = np.unique(score, return_inverse=True)
    pos = np.bincount(groups, weights=hit)
    neg = np.bincount(groups, weights=1 - hit)
    auc = float(pos @ (neg.cumsum() - neg / 2) / (h * (p - h))) if 0 < h < p else None
    summary.update(
        mean=float(score.mean()),
        brier=float(np.mean((score - hit) ** 2)),
        constant=float(hit.var()),
        ece=float(ece),
        bins=profile,
        auc=auc,
    )
    return summary, matrix


def report(takes):
    out = {}
    size = len({t.cluster for t in takes})
    if not size:
        raise ValueError("No evaluation cases")
    indices = np.random.default_rng(39166).integers(0, size, (2000, size))
    for ms in (5, 10, 20, 50):
        results = {}
        precision = {}
        for policy in ("normal", "edit", "0.8", "0.9", "0.95", "edit:0.9", "edit:0.95"):
            item, counts = stats(takes, ms, policy)
            total = results.get("normal", item)["predicted"]
            item["coverage"] = item["predicted"] / total if total else None
            results[policy] = item
            if policy in ("normal", "edit"):
                if ms == 5:
                    item["cluster_counts"] = counts.tolist()
                draws = counts[indices].sum(axis=1)
                precision[policy] = np.divide(
                    draws[:, 2],
                    draws[:, 1],
                    out=np.full(len(draws), np.nan),
                    where=draws[:, 1] > 0,
                )
        diff = precision["edit"] - precision["normal"]
        if np.isfinite(diff).all():
            results["paired_precision_delta_95"] = np.percentile(
                diff, [2.5, 97.5]
            ).tolist()
        out[ms] = results
    return {"clusters": size, "scores": out}


def hats_delta(previous, candidate):
    """Use paired GMD validation performances and the same ±5 ms denominator policy."""
    reports = [
        json.loads(p.read_text())["gmd_validation_hat"]["scores"]["5"]
        for p in (previous, candidate)
    ]
    results = {}
    for policy in ("normal", "edit"):
        before, after = [np.asarray(r[policy]["cluster_counts"]) for r in reports]
        if (
            before.shape != (42, 3)
            or after.shape != before.shape
            or not np.array_equal(before[:, 0], after[:, 0])
        ):
            raise ValueError("Expected identical ordered GMD validation schedules")
        indices = np.random.default_rng(39166).integers(
            0, len(before), (2000, len(before))
        )
        values = []
        for matrix in (before, after):
            draws = matrix[indices].sum(axis=1)
            if np.any(draws[:, 1] == 0):
                raise ValueError("Precision undefined for a bootstrap sample")
            values.append(draws[:, 2] / draws[:, 1])
        results[policy] = np.percentile(values[1] - values[0], [2.5, 97.5]).tolist()
    return results


def run(args):
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        data = {"synthetic": list(controls(folder))}
        if args.virtuosity:
            data["virtuosity"] = list(virtuosity(folder, args.virtuosity))
        if args.mdb:
            data["mdb"] = list(mdb(args.mdb))
        if args.drs and args.midi:
            bank = kit.library(args.drs)
            for split in ("test", "validation"):
                data["gmd_" + split] = list(
                    groove(folder, bank, args.midi, split == "validation")
                )
            for j, voice in enumerate(kit.SAMPLES):
                data["gmd_validation_" + voice] = data["gmd_validation"][
                    j :: len(kit.SAMPLES)
                ]
        if args.ag:
            data["ag"] = list(guitar(args.ag))
        if args.idmt:
            data["idmt"] = list(bass(args.idmt))
        return {name: report(takes) for name, takes in data.items()}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("virtuosity", "mdb", "drs", "midi", "ag", "idmt"):
        cli.add_argument("--" + key, type=Path)
    cli.add_argument(
        "--compare-hats", nargs=2, type=Path, metavar=("PREVIOUS", "CANDIDATE")
    )
    opts = cli.parse_args()
    if bool(opts.drs) != bool(opts.midi):
        cli.error("Supply --drs and --midi together")
    result = hats_delta(*opts.compare_hats) if opts.compare_hats else run(opts)
    print(json.dumps(result, indent=2, allow_nan=False))
