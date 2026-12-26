"""Ablate proposal veto scope for a virtual reference that leads or trails."""

import argparse
import io
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from bass_change import FINAL, add_inputs, sources
from groove_transfer import match

import performance_analysis as pa
from core.quantize import _playable, plan
from studio import audio_io


def evaluate(k, t, n, r, en, p, v, q):
    # Never alter labels or use them for detection. Reuse the same note identities
    # and eligibility mask for every policy. Select a virtual reference at plan time.
    rows, _ = pa._measurements(
        (q, np.asarray(en), v), [], "bass", r, n, 100, None, n, start=0, style="finger"
    )
    links = {i: j for j, i in match(t, np.array(p) / r, 0.05 + 1e-11)}
    for pocket in (-18, 0, 18):
        for delay in (0, 20):
            refs = [
                round(
                    (
                        s
                        + (0.001 * delay * (-1) ** i if i % 5 == 0 else 0)
                        - 0.001 * pocket
                    )
                    * r
                )
                for i, s in enumerate(t)
            ]
            shifts = []
            for all_pairs in (False, True):
                # Passing the original sample even for unchanged timestamps
                # exercises the same two-clock rule on every candidate.
                origins = {
                    b: a for a, b in zip(p, q, strict=True) if a != b or all_pairs
                }
                tree = plan(rows, refs, r, n, require_match=True, origins=origins)
                shifts.append(
                    [
                        d if d and _playable(rows[i], d, r, n, 100, None) else 0
                        for i, (_, _, d) in enumerate(tree)
                    ]
                )
            out = Counter()
            for i, (a, b) in enumerate(zip(*shifts, strict=True)):
                if a == b:
                    continue
                out["changed"] += 1
                if i not in links:
                    out["unlinked"] += 1
                    continue
                j = links[i]
                # The intended offset is measured against the generated reference.
                # A raw-unison move could be wrong when the pocket is nonzero.
                residual = (q[i] - refs[j]) * 1000 / r - pocket
                delta = abs(residual + b * 1000 / r) - abs(residual + a * 1000 / r)
                out["worse"] += int(delta > 1e-10)
                out["better"] += int(delta < -1e-10)
                out["omitted"] += int(a != 0 and b == 0)
                out["sum_ms"] += delta
                out["toward"] += int(abs(residual + a * 1000 / r) < abs(residual))
                out["away"] += int(abs(residual + a * 1000 / r) > abs(residual))
            yield k, pocket, delay, out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    add_inputs(parser)
    parser.add_argument("--summarize", type=Path, nargs="+")
    args = parser.parse_args()
    if args.summarize:
        groups = defaultdict(Counter)
        for f in args.summarize:
            for line in f.read_text().splitlines():
                group, offset, delta, counts = json.loads(line)
                groups[group, offset, delta].update(counts)
        for key, value in sorted(groups.items()):
            print(key, dict(value))
    else:
        for key, path, t in sources(args):
            info = audio_io.info(path)
            if isinstance(path, io.BytesIO):
                path.seek(0)
            origins = {}
            q, en, v = pa._measure(path, 100, None, "bass", "finger", origins=origins)
            p = [origins.get(i, i) for i in q]
            label = "idmt" if key == "idmt" else "final" if key in FINAL else "filo"
            for row in evaluate(label, t, info.frames, info.samplerate, en, p, v, q):
                print(json.dumps(row), flush=True)
