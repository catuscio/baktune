"""Compare two tempo label versions, without downloading or opening sound."""

import argparse
import hashlib
import math
from collections import Counter
from pathlib import Path
from zipfile import ZipFile


def evaluate(path):
    with path.open("rb") as source:
        if (
            hashlib.file_digest(source, "sha256").hexdigest()
            != "05b908c799be0e616e0632d7019228fc0e424c106c1873c822fa12957d7f0a87"
        ):
            raise ValueError("Expected GiantSteps tempo metadata at d51ab24")
    with ZipFile(path) as z:
        entries = [
            k
            for k in z.namelist()
            if "/annotations_v2/tempo/" in k and k.endswith(".bpm")
        ]
        if len(entries) != 664:
            raise ValueError("Incomplete label archive")
        counts = Counter()
        for key in entries:
            a, b = (
                float(z.read(k))
                for k in [key.replace("annotations_v2", "annotations"), key]
            )
            if not all(math.isfinite(t) and t >= 0 for t in (a, b)):
                raise ValueError("Invalid tempo")
            if not a or not b:
                counts["missing"] += 1
                continue
            slow, fast = sorted((a, b))
            if abs(a / b - 1) <= 0.03:
                counts["within"] += 1
            elif abs(fast / slow - 2) < 0.05:
                counts["octave"] += 1
                choice = fast if slow * fast < 120**2 else slow
                counts["prior_v2" if choice == b else "prior_v1"] += 1
            else:
                counts["other"] += 1
        return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metadata", type=Path)
    print(evaluate(parser.parse_args().metadata))
