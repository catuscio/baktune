"""Offline paired GuitarSet v1.1.0 evaluation. See real_model_validation.md."""

import argparse
import json
import os
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch

PAIRS = (
    "00_SS3-84-Bb",
    "01_Rock2-142-D",
    "02_Jazz2-110-Bb",
    "03_BN1-129-Eb",
    "04_Funk2-108-Eb",
    "05_Rock3-117-Bb",
)


def labels(archive, name):
    tracks = json.loads(archive.read(name + ".jams"))["annotations"]

    def times(namespace):
        return [r for a in tracks if a["namespace"] == namespace for r in a["data"]]

    beats = times("beat_position")
    notes = []
    for t in sorted(r["time"] for r in times("note_midi")):
        if not notes or t - notes[-1] > 0.035:
            notes.append(t)
    return {
        "bpm": times("tempo")[0]["value"],
        "beats": [r["time"] for r in beats],
        "downbeats": [r["time"] for r in beats if r["value"]["position"] == 1],
        "notes": notes,
    }


def measure(home, packs, annotations, audio):
    # Import only after HOME is set. Refuse writes if called with a stale module.
    import tempo_estimate
    from models import registry, runtime
    from performance_analysis import _measure
    from studio import audio_io
    from track_index import TrackIndex

    if not registry.ROOT.resolve().is_relative_to(home):
        raise RuntimeError("Expected an isolated registry")
    for k in ("runtime", "small", "full", "guitar"):
        registry.manage("import", k, packs / registry.PACKS[k].filename)
    registry.manage("enable", "guitar")
    for base in PAIRS:
        for mode in ("comp", "solo"):
            name = base + "_" + mode
            truth = labels(annotations, name)
            path = home / name / "Guitar.wav"
            path.parent.mkdir()
            path.write_bytes(audio.read(name + "_mic.wav"))
            index = TrackIndex(path.parent)
            with audio_io.reader(path) as f:
                rate, n = f.samplerate, len(f)
            for k in ("small", "full"):
                registry.manage("disable", k)
            dsp = tempo_estimate.estimate(index)
            row = {
                "name": name,
                "truth": truth,
                "dsp": dsp.candidates,
                "cue": dsp.downbeat,
            }
            for k in ("small", "full"):
                registry.manage("enable", k)
                result = tempo_estimate.estimate(index)
                evidence = result.evidence
                if (
                    not evidence
                    or evidence["status"] == "dsp_fallback"
                    or evidence["pack"] != k
                ):
                    raise RuntimeError(f"{name} {k} unavailable")
                assert result.candidates == dsp.candidates
                row[k] = evidence

            style = "strum" if mode == "comp" else "picked"
            points, _, _ = _measure(path, truth["bpm"], None, "guitar", style)
            status, support = runtime.guitar(path, rate, 0, n, points)
            if not status or status["status"] != "evidence":
                raise RuntimeError(f"{name} guitar unavailable")
            row["guitar"] = [int(p) / rate for p in points]
            row["corroborated"] = [p / rate for p in sorted(support)]
            yield row


def report(rows):
    from evaluate_onsets import metrics

    def tempo(row, k):
        return row["dsp"] if k == "dsp" else [row[k]["bpm"]]

    def hit(row, k, scales):
        return any(
            abs(t / (row["truth"]["bpm"] * s) - 1) <= 0.03000001
            for t in tempo(row, k)
            if t
            for s in scales
        )

    def markers(row, k, field):
        e = row[k]
        rate = e["sample_rate"]
        start = e["start_sample"] / rate
        end = start + e["frames"] / rate
        return [t for t in row["truth"][field] if start <= t < end], [
            p / rate for p in e[field]
        ]

    for row in rows:
        print(
            row["name"],
            row["truth"]["bpm"],
            row["dsp"],
            row["cue"],
            *[(row[k]["bpm"], row[k]["status"]) for k in ("small", "full")],
        )
    for mode in ("comp", "solo", ""):
        group = [r for r in rows if r["name"].endswith(mode)]
        print(mode or "all", len(group))
        for k in ("dsp", "small", "full"):
            print(
                k,
                "strict / octave / single correct / no response",
                sum(hit(r, k, (1,)) for r in group),
                sum(hit(r, k, (0.5, 1, 2)) for r in group),
                sum(len(tempo(r, k)) == 1 and hit(r, k, (1,)) for r in group),
                sum(not any(tempo(r, k)) for r in group),
            )
            if k != "dsp":
                for field in ("beats", "downbeats"):
                    print(k, field, metrics([markers(r, k, field) for r in group], 70))
        for ms in (5, 10, 30):
            for field in ("guitar", "corroborated"):
                print(
                    ms,
                    field,
                    metrics([(r["truth"]["notes"], r[field]) for r in group], ms),
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packs", type=Path)
    parser.add_argument("annotations", type=Path)
    parser.add_argument("audio", type=Path)
    args = parser.parse_args()
    with (
        tempfile.TemporaryDirectory() as d,
        patch.dict(os.environ, HOME=str(Path(d).resolve())),
        zipfile.ZipFile(args.annotations) as jams,
        zipfile.ZipFile(args.audio) as wav,
    ):
        report(list(measure(Path(d).resolve(), args.packs, jams, wav)))
