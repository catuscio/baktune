"""Offline reliability diagnostics for frozen marker outputs. See confidence_probe.md."""

import argparse
import csv
import hashlib
import json
import tempfile
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import confidence_probe as probe
import kit_articulations as art
import kit_enst
import numpy as np
import precise_guitar
from groove_transfer import match

from analyze import onset_events
from core import onsets
from core.fusion import fuse


def observe(store, role, truth, rate, events):
    times = [row[0] for row in events]
    if times != sorted(times) or truth != sorted(truth):
        raise ValueError("Expected sorted observations")
    for ms in (5, 20):
        # Pair once. Never give a rejected marker's match to a surviving marker.
        hits = {i for _, i in match(truth, times, round(ms * rate / 1000))}
        for i, (_, score, editable, proposed) in enumerate(events):
            if not 0 <= score <= 1 or (proposed and not editable):
                raise ValueError("Unexpected score or proposal")
            for subset, use in (
                ("normal", True),
                ("edit", editable),
                ("proposal", proposed),
            ):
                if use:
                    store[f"{role}_{ms}_{subset}"].append((score, int(i in hits)))


def gmd(args, kit, store):
    src = SimpleNamespace(
        kit=kit, samples=getattr(args, kit), more=args.more, split=args.split
    )
    rate, samples = art.library(src)
    digest = hashlib.sha256()
    rng = np.random.default_rng(803341)
    with tempfile.TemporaryDirectory() as tmp:
        for take, (notes, bpm) in enumerate(art.schedules(args.midi, args.split)):
            x, truth = art.render(notes, samples, rate, rng)
            digest.update(x.tobytes() + json.dumps(truth).encode())
            digest.update(str(bpm).encode())
            art.detect(x, rate, Path(tmp), bpm, take)
            rows = defaultdict(list)
            with (Path(tmp) / str(take) / "hits.csv").open(
                encoding="utf-8-sig", newline=""
            ) as f:
                for r in csv.DictReader(f):
                    role = r["source"].rstrip("0123456789")
                    rows[role].append(
                        (
                            int(r["sample"]),
                            float(r["confidence"]),
                            int(r["editable"]),
                            int(r["suggested_samples"]) != 0,
                        )
                    )
            for role in kit_enst.ROLES:
                target = [
                    t
                    for t, r, _ in truth
                    if (r in art.HATS if role == "hat" else r == role)
                ]
                observe(store, role, target, rate, rows[role])
    return digest.hexdigest()


def enst(root, store):
    def capture(paths):
        by_tag = {k + "1": v for k, v in paths.items()}
        groups = {k + "1": onset_events(v, k) for k, v in paths.items()}
        events = defaultdict(list)
        for tag, e in fuse(groups, by_tag, kit_enst.RATE):
            if onsets.select([e], "normal"):
                events[tag[:-1]].append(
                    (
                        e.sample,
                        round(e.confidence, 3),
                        bool(onsets.select([e], "edit")),
                        False,
                    )
                )
        annotation = (
            paths["kick"].parents[2] / "annotation" / (paths["kick"].stem + ".txt")
        )
        refs = defaultdict(list)
        for line in annotation.read_text().splitlines():
            if line.strip():
                t, code = line.split()
                refs[kit_enst.CODES.get(code)].append(round(float(t) * kit_enst.RATE))
        for role in paths:
            observe(store, role, sorted(refs[role]), kit_enst.RATE, events[role])
        return {}

    with patch.object(kit_enst, "engine", capture):
        items = kit_enst.evaluate(root, False, None)["performers"]
    return [row["input_sha256"] for row in items]


def guitar(root, split, store):
    digest = hashlib.sha256()
    for i, (_, _, body, _, sha, truth) in enumerate(
        precise_guitar.recordings(root, split, root / "audio.zip")
    ):
        digest.update(sha.encode())
        take = probe.strings(i, body, truth, "guitar", "picked")
        observe(
            store,
            "guitar",
            take.truth,
            take.rate,
            [(m.sample, m.confidence, m.editable, False) for m in take.markers],
        )
    return digest.hexdigest()


def profile(s, y):
    index = np.minimum(9, (s * 10).astype(int))
    bins = []
    ece = 0.0
    for b in range(10):
        keep = index == b
        count = int(keep.sum())
        wins = int(y[keep].sum())
        bins.append([wins, count])
        ece += abs(float(s[keep].sum()) - wins)
    return {"brier": float(np.mean((s - y) ** 2)), "ece": ece / len(y), "bins": bins}


def top(s, y, fraction):
    # Interpolate the entire tied boundary instead of relying on take order.
    n = len(s) * fraction
    edge = np.sort(s)[::-1][int(np.ceil(n)) - 1]
    above = s > edge
    return float((y[above].sum() + (n - above.sum()) * y[s == edge].mean()) / n)


def summarize(key, items, source):
    s, y = np.asarray(items, dtype=float).T
    result = dict(
        n=len(s),
        tp=int(y.sum()),
        precision=float(y.mean()),
        score=float(s.mean()),
        top50=top(s, y, 0.5),
        top90=top(s, y, 0.9),
        **profile(s, y),
    )
    guards = {"raw95": s >= 0.95}
    if source:
        # Proposals inherit edit eligibility. Do not learn from rare proposals.
        row = source[key.replace("_proposal", "_edit")]
        prior = (row["tp"] + 1) / (row["n"] + 2)
        bins = np.asarray(row["bins"])
        wins, count = bins[np.minimum(9, (s * 10).astype(int))].T
        mapped = np.where(count >= 30, (wins + 1) / (count + 2), prior)
        result["prior_brier"] = float(np.mean((y - prior) ** 2))
        result["transfer"] = profile(mapped, y)
        guards["dev90"] = (count >= 30) & (mapped >= 0.9)
    result["withheld"] = {
        name: {"tp": int(y[~mask].sum()), "fp": int((1 - y[~mask]).sum())}
        for name, mask in guards.items()
    }
    return result


def run(args):
    source = None
    if args.source:
        frozen = json.loads(args.source.read_text())
        expected = {"ag"} if args.ag else {"drs", "mul"}
        if frozen["split"] != "dev" or set(frozen["inputs"]) != expected:
            raise ValueError("Use only the matching CC BY development pool")
        if args.split in ("dev", "dev-rest"):
            raise ValueError("Choose a separate evaluation split")
        source = frozen["stats"]
    store = defaultdict(list)
    if args.enst:
        digests = {"enst": enst(args.enst, store)}
    elif args.ag:
        digests = {"ag": guitar(args.ag, args.split, store)}
    else:
        digests = {
            kit: gmd(args, kit, store)
            for kit in ("drs", "mul", "cro")
            if getattr(args, kit)
        }
    return {
        "inputs": digests,
        "split": args.split,
        "stats": {k: summarize(k, v, source) for k, v in store.items()},
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("drs", "mul", "cro", "more", "midi", "ag", "enst", "source"):
        p.add_argument("--" + k, type=Path)
    p.add_argument(
        "--split", choices=("dev", "test", "reserve", "dev-rest", "test-rest")
    )
    a = p.parse_args()
    if sum([bool(a.ag), bool(a.enst), bool(a.drs or a.mul or a.cro)]) != 1:
        p.error("Select one corpus")
    if a.ag and a.split not in ("dev", "test", "dev-rest", "test-rest"):
        p.error("Choose an AG split")
    if (a.drs or a.mul or a.cro) and (
        not a.midi
        or ((a.drs or a.mul) and not a.more)
        or a.split not in ("dev", "test", "reserve")
    ):
        p.error("Choose GMD inputs and split")
    print(json.dumps(run(a), indent=2, sort_keys=True))
