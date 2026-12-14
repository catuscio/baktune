"""Compare matched attack times in ms, including entry and landing."""

import argparse
import json
import math
from itertools import pairwise


def compare(before, after, threshold=20):
    for seq in (before, after):
        if (
            not isinstance(seq, list)
            or len(seq) < 2
            or not all(type(x) in (int, float) and math.isfinite(x) for x in seq)
        ):
            raise ValueError("Provide at least two finite times per take")
        if any(a >= b for a, b in pairwise(seq)):
            raise ValueError("Check attack order and duplicates")
    if len(before) != len(after):
        raise ValueError("Check missing or extra hits before pairing")
    if not math.isfinite(threshold) or threshold < 0:
        raise ValueError("Invalid threshold")
    rows = []
    for i in range(1, len(before)):
        a, b = [seq[i] - seq[i - 1] for seq in (before, after)]
        pct = (b - a) * 100 / a
        rows.append(
            {
                "pair": [i, i + 1],
                "before_ms": a,
                "after_ms": b,
                "change_pct": round(pct, 2),
                "review": abs(pct) > threshold,
            }
        )
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("before", "after"):
        p.add_argument(key, type=json.loads)
    p.add_argument("--threshold", type=float, default=20)
    try:
        print(json.dumps(compare(**vars(p.parse_args())), indent=2))
    except ValueError as e:
        p.error(str(e))
