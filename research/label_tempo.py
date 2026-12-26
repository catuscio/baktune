"""GuitarSet 1.1.0 note-only pulse test. No audio or model inference."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

from tempo_estimate import _candidates, _scores


def predict(times, duration):
    width = min(duration, 16)
    count = min(3, int(duration // width))
    windows = []
    for i in range(count):
        start = (i + 0.5) * duration / count - width / 2
        scores = _scores([(t, 1) for t in times if start <= t < start + width])
        if scores is not None:
            windows.append(scores)
    return _candidates(windows)


def audit(path):
    results = defaultdict(Counter)
    with path.open("rb") as stream:
        if (
            hashlib.file_digest(stream, "md5").hexdigest()
            != "b39b78e63d3446f2e54ddb7a54df9b10"
        ):
            raise ValueError("Expected GuitarSet v1.1.0 annotation.zip")
        with ZipFile(stream) as archive:
            for member in sorted(archive.namelist()):
                if not member.endswith(".jams"):
                    continue
                doc = json.loads(archive.read(member))
                labels = doc["annotations"]
                notes = [
                    n["time"]
                    for a in labels
                    if a["namespace"] == "note_midi"
                    for n in a["data"]
                ]
                pulses = predict(notes, doc["file_metadata"]["duration"])
                (tempo,) = {
                    n["value"]
                    for a in labels
                    if a["namespace"] == "tempo"
                    for n in a["data"]
                }
                group = results[Path(member).stem.split("_")[-1]]
                group["takes"] += 1
                group["notes"] += len(notes)
                if not pulses:
                    group["unknown"] += 1
                    continue
                kind = "single" if len(pulses) == 1 else "ambiguous"
                hit = any(abs(p - tempo) <= 0.03 * tempo for p in pulses)
                group[kind + ("_hit" if hit else "_miss")] += 1
    print(json.dumps(results, sort_keys=True, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("annotations", type=Path)
    audit(parser.parse_args().annotations)
