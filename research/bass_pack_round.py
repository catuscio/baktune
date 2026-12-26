"""Paired, offline test of optional pitch evidence for bass timing."""

import argparse
from collections import Counter
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

import numpy as np
from bass_change import FINAL
from bass_next import recorded
from bass_pack import evaluate, session

from core.alignment import align
from evaluate_onsets import pair
from models import bass_pitch


def test(item):
    path, truth, model = item
    observation = {}
    original = bass_pitch.evidence

    def capture(positions, marks, rate):
        report = original(positions, marks, rate)
        matched = align(positions, marks, round(0.035 * rate))
        rescued = positions.copy()
        for i, (p, q) in enumerate(zip(positions, matched, strict=True)):
            if q is None or abs(q - p) > 0.016 * rate:
                continue
            if (
                i == 0
                or i == len(positions) - 1
                or min(p - positions[i - 1], positions[i + 1] - p) < 0.128 * rate
            ):
                continue
            rescued[i] = p + round(0.25 * (q - p))
        if rescued != sorted(set(rescued)):
            raise ValueError("Nonmonotone rescue")
        observation["changed"] = sum(
            p != q for p, q in zip(positions, rescued, strict=True)
        )
        for ms in (5, 20):
            observation[f"rescue{ms}"] = len(
                pair(truth, np.asarray(rescued) / rate, ms)
            )
        return report

    with patch.object(bass_pitch, "evidence", capture):
        result = evaluate(session(model), path, truth)
    return Counter(result | observation)


def main(root, idmt):
    model = root / "pack-cost/packs/nmp.onnx"
    with get_context("spawn").Pool(4) as pool:
        for name, items in (
            ("FiloBass", recorded(None, root / "bass-change/last", FINAL)),
            ("IDMT", recorded(idmt, None)),
        ):
            rows = pool.map(test, [(path, t, model) for _, path, t in items])
            total = sum(rows, Counter())
            print(name, len(rows), dict(total), flush=True)
            for ms in (5, 20):
                print(
                    ms,
                    [
                        2 * total[f"{kind}{ms}"] / (total["labels"] + total["dsp"])
                        for kind in ("dsp", "rescue")
                    ],
                    flush=True,
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("idmt", type=Path)
    args = p.parse_args()
    main(args.root, args.idmt)
