"""Mock metrical conflicts using local Ballroom annotation intervals."""

import argparse
import re
from collections import Counter
from itertools import pairwise
from pathlib import Path
from statistics import median
from unittest.mock import patch

from tempo_estimate import Estimate, beat_advice


def audit(root):
    drop = {
        Path(x).stem
        for x in re.findall(r"matches (\S+\.wav)", (root / "README.md").read_text())
    }
    assert len(drop) == 13
    counts = Counter()
    for p in root.glob("*.beats"):
        rows = [line.split() for line in p.read_text().splitlines() if line.strip()]
        ts = [float(t) for t, i in rows]
        ids = [int(i) for t, i in rows]
        assert all(b > a for a, b in pairwise(ts))
        counts.update(files=1, beats=len(ts), down=ids.count(1))
        if p.stem in drop:
            continue
        counts.update(unique=1, beats_kept=len(ts), down_kept=ids.count(1))
        bpm = 60 / median(b - a for a, b in pairwise(ts))
        if not 50 <= bpm <= 200:
            continue
        counts["in_range"] += 1
        for label, scale in [("half", 0.5), ("double", 2)]:
            alt = bpm * scale
            if 50 <= alt <= 200:
                with patch(
                    "tempo_estimate.runtime.beats",
                    return_value={"bpm": alt, "status": "different"},
                ):
                    evidence = beat_advice(None, 44100, 0, 441000, (bpm,))
                counts[label] += 1
                counts[evidence["status"]] += 1
                counts[Estimate((bpm,), evidence=evidence).summary()["status"]] += 1
    print(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    audit(parser.parse_args().root)
