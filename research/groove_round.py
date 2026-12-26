"""Paired corroboration test, one vote per other bar."""

import argparse
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

import pocket_transfer as p

from core.quantize import plan


def corroborated(rows, refs, rate, frames):
    moves = plan(rows, refs, rate, frames)
    if refs:
        return moves
    groups = defaultdict(list)
    for i, r in enumerate(rows):
        if r["editable"] and not r["flags"]:
            groups[r["source"], r["beat"], r["sub"]].append(i)
    for ids in groups.values():
        for j, i in enumerate(ids):
            ref, bias, shift = moves[i]
            if not shift:
                continue
            v = rows[i]["vs_grid_ms"]
            peers = {
                rows[k]["bar"]
                for k in ids[max(0, j - 8) : j + 9]
                if rows[k]["bar"] != rows[i]["bar"]
                and abs(rows[k]["vs_grid_ms"] - v) <= 4
            }
            if len(peers) >= 2:
                moves[i] = (ref, bias, 0)
    return moves


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    for split in ("train", "validation", "test"):
        for later in (False, True):
            for algo in (plan, corroborated):
                with patch.object(p, "plan", algo):
                    r = p.evaluate(args.archive, split, later)["scores"]["grid"]
                print(
                    split,
                    later,
                    algo.__name__,
                    *[r[k] for k in ("improved", "collateral", "worsened", "mae_us")],
                    flush=True,
                )
