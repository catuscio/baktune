"""Audit three-mic display suppression on fixed public schedules. See transient.md."""

import argparse
import csv
import hashlib
import io
import json
from contextlib import nullcontext
from functools import partial
from importlib import import_module
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import kit_balance as kb
import numpy as np
from groove_transfer import DIGEST
from kit_articulations import ART, HATS, markers, render

from core import mic_balance
from models import registry


def fills(path, split):
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Expected Groove MIDI v1")
    mido = import_module("mido")
    with ZipFile(path) as z:
        rows = csv.DictReader(io.StringIO(z.read("groove/info.csv").decode()))
        wanted = "train" if split == "tf" else "validation"
        selected = [
            r for r in rows if r["split"] == wanted and r["beat_type"] == "fill"
        ]
        selected.sort(key=lambda r: hashlib.sha256(r["id"].encode()).digest())
        for row in selected[:100] if split == "tf" else selected:
            notes = []
            time = 0.0
            for e in mido.MidiFile(
                file=io.BytesIO(z.read("groove/" + row["midi_filename"]))
            ):
                time += e.time
                if time >= 20:
                    break
                if e.type == "note_on" and e.velocity:
                    notes.append((0.5 + time, ART[e.note], e.velocity))
            if notes:
                yield notes, int(row["bpm"])


def short(notes, samples, sr, rng, *, isolated):
    if isolated and not any(r in HATS or r in ("kick", "snare") for _, r, _ in notes):
        # Tom/cymbal-only fills are silent on isolated K/S/H. Advance the
        # per-take gain draw without peak-normalizing a zero waveform.
        rng.uniform(-4, 4, (3, 1))
        length = min(21 * sr, max(2 * sr, round((notes[-1][0] + 0.58) * sr)))
        return np.zeros((3, length), dtype="<i2"), [
            (round(t * sr), r, v) for t, r, v in notes
        ]
    x, truth = render(notes, samples, sr, rng)
    return x[:, : max(sr * 2, round((notes[-1][0] + 0.58) * sr))], truth


def audit(args):
    if registry.active():
        raise ValueError("Run in an isolated home without active models")
    packets = hashlib.sha256()
    actions = hashlib.sha256()
    review = mic_balance._model_review

    def record(
        events, power, prior, rising, roles, which, samples, rate, mask, evidence
    ):
        # Compare the model boundary before any optional inference.
        packets.update(repr((events, roles, rate)).encode())
        for a in (power, prior, rising, which, samples, mask):
            packets.update(np.ascontiguousarray(a).tobytes())
        return review(
            events, power, prior, rising, roles, which, samples, rate, mask, evidence
        )

    def observe(x, sr, folder, bpm, take, roles):
        rows = markers(x, sr, folder, bpm, take, roles)
        with (folder / str(take) / "hits.csv").open(
            encoding="utf-8-sig", newline=""
        ) as f:
            for row in csv.DictReader(f):
                if row["editable"] == "1" or int(row["suggested_samples"]):
                    fields = (
                        take,
                        row["source"],
                        row["sample"],
                        row["editable"],
                        row["suggested_samples"],
                    )
                    actions.update(json.dumps(fields).encode())
        return rows

    is_fill = args.split in ("tf", "vf")
    renderer = partial(short, isolated=args.isolated) if is_fill else render
    bypass = (
        patch.object(
            mic_balance, "_off_axis", lambda p, s, w, eligible: np.zeros_like(eligible)
        )
        if args.without_filter
        else nullcontext()
    )
    with (
        bypass,
        patch.object(kb, "schedules", fills if is_fill else kb.schedules),
        patch.object(kb, "render", renderer),
        patch.object(kb, "markers", observe),
        patch.object(mic_balance, "_model_review", record),
    ):
        result = kb.run(args)
    result.update(packets=packets.hexdigest(), actions=actions.hexdigest())
    if args.against:
        before = json.loads(args.against.read_text())
        for key in ("actions", "packets", "sha256"):
            if result[key] != before[key]:
                raise ValueError(f"Unexpected change in {key}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit", choices=("drs", "mul", "cro", "aasi"), required=True)
    parser.add_argument("--samples", type=Path, required=True)
    parser.add_argument("--midi", type=Path, required=True)
    parser.add_argument("--more", type=Path)
    parser.add_argument(
        "--split", choices=("tf", "dev", "test", "vf", "validation"), required=True
    )
    parser.add_argument("--isolated", action="store_true")
    parser.add_argument("--against", type=Path)
    parser.add_argument("--without-filter", action="store_true")
    print(json.dumps(audit(parser.parse_args()), sort_keys=True))
