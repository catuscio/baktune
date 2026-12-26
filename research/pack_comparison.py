"""Local Beat This! opt-in comparison. Expects official GuitarSet microphones."""

import argparse
import hashlib
import json
import os
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from real_model_validation import labels


def collect(home, packs, annotation, microphones, batch):
    # Imports deliberately occur only after replacing HOME.
    from pulse_next import guitarset

    from models import registry
    from tempo_estimate import estimate
    from track_index import TrackIndex

    if not registry.ROOT.resolve().is_relative_to(home) or registry.active():
        raise RuntimeError("A fresh isolated registry is required")
    for key in ("runtime", "small", "full"):
        catalog = registry.PACKS[key]
        path = packs / catalog.filename
        with path.open("rb") as f:
            if (
                path.stat().st_size != catalog.size
                or hashlib.file_digest(f, "sha256").hexdigest() != catalog.digest
            ):
                raise ValueError("Unexpected pack bytes")
        registry.manage("import", key, path)
    with annotation.open("rb") as stream:
        if (
            hashlib.file_digest(stream, "md5").hexdigest()
            != "b39b78e63d3446f2e54ddb7a54df9b10"
        ):
            raise ValueError("Expected GuitarSet v1.1.0 annotations")
    rows = []
    with ZipFile(annotation) as jams, ZipFile(microphones) as audio:
        names = audio.namelist()
        start = 60 * batch if len(names) > 60 else 0
        for name, (_, _, wav) in zip(
            names[start : start + 60],
            guitarset(microphones, batch == 1, test=batch == 2),
            strict=True,
        ):
            path = home / "sample" / "guitar.wav"
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(wav)
            index = TrackIndex(path.parent)
            truth = labels(jams, name.removesuffix("_mic.wav"))
            row = {"truth": truth}
            for key in ("dsp", "small", "full"):
                if key == "dsp":
                    for item in tuple(registry.active()):
                        registry.manage("disable", item)
                else:
                    registry.manage("enable", key)
                expected = {} if key == "dsp" else {key: registry.PACKS[key].digest}
                if registry.active() != expected:
                    raise RuntimeError("Unexpected activation state")
                result = estimate(index)
                row[key] = result.summary()
                if key == "dsp":
                    if result.evidence:
                        raise RuntimeError("Expected DSP-only estimate")
                    continue
                e = result.evidence
                if (
                    not e
                    or e.get("pack") != key
                    or e["status"] == "dsp_fallback"
                    or list(result.candidates) != row["dsp"]["candidates"]
                ):
                    raise RuntimeError("Missing or unpaired model evidence")
            rows.append(row)
            if len(rows) % 10 == 0:
                print("paired", len(rows), flush=True)
    return rows


def report(rows):
    import numpy as np

    from evaluate_onsets import metrics

    def hit(values, truth):
        return any(v is not None and abs(v / truth - 1) <= 0.03000001 for v in values)

    for key in ("dsp", "small", "full"):
        counts = Counter()
        pairs = defaultdict(list)
        stability = defaultdict(Counter)
        evidence = defaultdict(Counter)
        for row in rows:
            target = row["truth"]["bpm"]
            result = row[key]
            counts[result["status"]] += 1
            if result["bpm"] is not None:
                counts["published_hit"] += hit([result["bpm"]], target)
            if key == "dsp":
                counts["any_hit"] += hit(result["candidates"], target)
                continue
            e = result["model_evidence"]["beats"]
            correctness = "hit" if hit([e["bpm"]], target) else "miss"
            counts["raw_" + correctness] += 1
            counts["raw_octave"] += any(
                hit([e["bpm"]], target * scale) for scale in (0.5, 1.0, 2.0)
            )
            counts["no_bpm"] += e["bpm"] is None
            evidence[e["status"]][correctness] += 1
            rate = e["sample_rate"]
            start = e["start_sample"] / rate
            end = start + e["frames"] / rate
            for field in ("beats", "downbeats"):
                truth = [t for t in row["truth"][field] if start <= t < end]
                found = [v / rate for v in e[field]]
                pairs[field].append((truth, found))
            gaps = np.diff(e["beats"])
            if len(gaps) < 4:
                group = "sparse"
            else:
                center = np.median(gaps)
                jitter = np.median(np.abs(gaps - center)) / center
                group = (
                    "under_3pct"
                    if jitter < 0.03
                    else "3_to_8pct"
                    if jitter < 0.08
                    else "8pct_up"
                )
            stability[group][correctness] += 1
        print(
            key,
            json.dumps(
                {
                    "takes": len(rows),
                    "counts": counts,
                    "evidence": evidence,
                    "stability": stability,
                    "markers": {field: metrics(p, 70) for field, p in pairs.items()},
                },
                sort_keys=True,
            ),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packs", type=Path)
    parser.add_argument("annotations", type=Path)
    parser.add_argument("microphones", type=Path)
    parser.add_argument("--batch", type=int, choices=(0, 1, 2), default=2)
    parser.add_argument(
        "--enable-local-packs",
        action="store_true",
        required=True,
        help="Opt in only inside the disposable HOME",
    )
    args = parser.parse_args()
    with (
        tempfile.TemporaryDirectory() as d,
        patch.dict(os.environ, HOME=str(Path(d).resolve())),
    ):
        report(
            collect(
                Path(d).resolve(),
                args.packs,
                args.annotations,
                args.microphones,
                args.batch,
            )
        )
