"""Frozen optional bass marker trial with paired guide controls. No audio edits."""

import argparse
from collections import Counter
from functools import lru_cache
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

import bass_pack
import bass_pack_round
import numpy as np
from bass_attack import fashion
from groove_transfer import match

from core.quantize import _playable, plan
from studio import audio_io


@lru_cache(maxsize=1)
def local_session(model):
    return bass_pack.session(model)


def check(item):
    rr, mode, wav, truth, model = item
    meta = audio_io.info(wav)
    wav.seek(0)
    r, n = meta.samplerate, meta.frames
    source = {}
    raw = {}
    original = bass_pack._measure

    def measure(*args, **kwargs):
        data = original(*args, origins=source, **kwargs)
        raw["data"] = data
        return data

    def trace(t, found, ms):
        raw["candidate"] = np.rint(found * r).astype(int).tolist()
        return bass_pack.pair(t, found, ms)

    with (
        patch.object(bass_pack_round, "session", local_session),
        patch.object(bass_pack, "_measure", measure),
        patch.object(bass_pack_round, "pair", trace),
    ):
        results = bass_pack_round.test((wav, truth, model))
    pts, env, levels = raw["data"]
    alt = raw["candidate"]
    assert len(pts) == len(alt)
    assert sum(p != q for p, q in zip(pts, alt, strict=True)) == results["changed"]
    clocks = {
        q: source.get(p, p)
        for p, q in zip(pts, alt, strict=True)
        if q != source.get(p, p)
    }
    starts = np.rint(r * truth).astype(int).tolist()

    linked = {i: starts[j] for j, i in match(starts, pts, round(0.050 * r))}

    def measurements(points):
        return bass_pack._measurements(
            (points, env, levels),
            [],
            "bass",
            r,
            n,
            100,
            None,
            n,
            start=0,
            style="finger",
        )[0]

    before, after = measurements(pts), measurements(alt)
    assert len(before) == len(after) == len(pts)
    results.update(
        phrases=1,
        better=int(results["rescue5"] > results["dsp5"]),
        worse=int(results["rescue5"] < results["dsp5"]),
        unlock=sum(
            not a["editable"] and b["editable"]
            for a, b in zip(before, after, strict=True)
        ),
        lock=sum(
            a["editable"] and not b["editable"]
            for a, b in zip(before, after, strict=True)
        ),
        slot=sum(
            any(a[k] != b[k] for k in ("bar", "beat", "sub"))
            for a, b in zip(before, after, strict=True)
        ),
    )
    for ms in (0, 20):
        refs = [
            t + (round(r * ms / 1000) * (-1) ** j if j % 5 == 0 else 0)
            for j, t in enumerate(starts)
        ]
        targets = dict(zip(refs, starts, strict=True))

        def proposals(rows, origins, refs=refs):
            tree = plan(rows, refs, r, n, require_match=True, origins=origins)
            return {
                i: (ref, d)
                for i, (ref, _, d) in enumerate(tree)
                if d and _playable(rows[i], d, r, n, 100, None)
            }

        old = proposals(before, source)
        new = proposals(after, clocks)

        def helpful(i, ref, d, targets=targets):
            return linked.get(i) == targets[ref] and abs(targets[ref] + d - ref) < abs(
                targets[ref] - ref
            )

        for label, actions in (("old", old), ("new", new)):
            results[f"{ms}_{label}_help"] += sum(
                helpful(i, ref, d) for i, (ref, d) in actions.items()
            )
            results[f"{ms}_{label}_false"] += sum(
                targets[ref] == ref for ref, d in actions.values()
            )
            results[f"{ms}_{label}_bad"] += sum(
                targets[ref] != ref and not helpful(i, ref, d)
                for i, (ref, d) in actions.items()
            )
        results[f"{ms}_introduced"] += sum(
            not helpful(i, ref, d) and (i not in old or helpful(i, *old[i]))
            for i, (ref, d) in new.items()
        )
        results[f"{ms}_lost"] += sum(
            helpful(i, ref, d) and (i not in new or not helpful(i, *new[i]))
            for i, (ref, d) in old.items()
        )
        results[f"{ms}_unlocked_moves"] += sum(not before[i]["editable"] for i in new)
    return rr, mode.split("-")[-1], results


def audit(root):
    model = root / "pack-cost/packs/nmp.onnx"
    jobs = (
        (rr, key, wav, truth, model)
        for rr in (2, 3)
        for _, key, wav, truth in fashion(root / "bass-attack/fashion.zip", rr)
    )
    groups = {
        key: Counter() for key in ("all", 2, 3, "ring", "stop", "rest", "clatter")
    }
    with get_context("spawn").Pool(4) as pool:
        for rr, mode, result in pool.imap(check, jobs, chunksize=3):
            for k in ("all", rr, mode):
                groups[k].update(result)
    assert groups["all"]["phrases"] == 600
    for name, c in groups.items():
        print(
            name,
            {
                key: c[key]
                for key in (
                    "phrases",
                    "labels",
                    "dsp",
                    "changed",
                    "dsp5",
                    "rescue5",
                    "dsp20",
                    "rescue20",
                    "better",
                    "worse",
                    "unlock",
                    "lock",
                    "slot",
                )
            },
        )
        print({k: v for k, v in c.items() if k.startswith(("0_", "20_"))})
        print(
            [
                2 * c[k] / (c["labels"] + c["dsp"])
                for k in ("dsp5", "rescue5", "dsp20", "rescue20")
            ]
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    audit(p.parse_args().root)
