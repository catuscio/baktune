"""Replay a published saxophone click-alignment experiment. See centers.md."""

import argparse
import hashlib
import json
from collections import defaultdict
from importlib import import_module
from pathlib import Path
from statistics import mean, median
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np

from core.groove import p_center

sf = import_module("soundfile")

SHA256 = "eb984cb1ad9c8e6648fa943273524328f7c51d16adaf67a602b3bc1fb44e1e1e"


def labels(folder):
    audio = sorted(folder / f"Audio_{i}.mp3" for i in range(1, 11))
    sheet = folder / "Data_Sheet_1.xlsx"
    digest = hashlib.sha256()
    for p in [*audio, sheet]:
        digest.update(p.name.encode() + b"\0" + p.read_bytes())
    if digest.hexdigest() != SHA256:
        raise ValueError("Expected original Bechtold and Senn supplements")
    with ZipFile(sheet) as book:
        strings = [
            "".join(e.itertext())
            for e in ET.fromstring(book.read("xl/sharedStrings.xml"))
        ]
        data = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
    conditions = defaultdict(list)
    placement = defaultdict(list)
    for row in data.findall(".//{*}row")[1:]:
        values = {}
        for cell in row.findall("{*}c"):
            key = cell.attrib["r"][0]
            if key in "GHMN":
                raw = cell.findtext("{*}v")
                if raw is None:
                    raise ValueError("Missing stimulus or response")
                values[key] = strings[int(raw)] if cell.get("t") == "s" else raw
        delay = 1000 * float(values["M"])
        conditions[values["G"] + "_" + values["H"]].append(delay)
        placement[values["N"]].append(delay)
    if len(conditions) != 9 or any(len(v) != 40 for v in conditions.values()):
        raise ValueError("Expected 9 tones and 40 responses per tone")
    return conditions, {k: mean(v) for k, v in placement.items()}


def onset(x, rate, db):
    """First three consecutive 5 ms frames above threshold, skipping codec lead-in."""
    hop = round(rate * 0.005)
    frames = x[: len(x) // hop * hop].reshape(-1, hop)
    rms = np.sqrt(np.mean(frames**2, axis=1))
    active = rms >= rms.max() * 10 ** (db / 20)
    active[:10] = False
    starts = np.flatnonzero(active[:-2] & active[1:-1] & active[2:])
    if not starts.size:
        raise ValueError("No sustained acoustic onset")
    return int(starts[0]) * hop


def evaluate(folder):
    conditions, placement = labels(folder)
    tones = {}
    for i in range(1, 10):
        path = folder / f"Audio_{i}.mp3"
        # The spreadsheet's tone numbers and audio supplement numbers differ.
        header = path.read_bytes()[:128]
        (name,) = [key for key in conditions if key.encode() in header]
        x, rate = sf.read(path)
        estimates = {"zero": 0.0}
        for db in (-40, -30, -50):
            t = onset(x, rate, db)
            estimates[f"center_{db}"] = 1000 * (p_center(x, rate, t) - t) / rate
        estimates["other_median"] = median(
            mean(v) for k, v in conditions.items() if k != name
        )
        tones[name] = {"pat": mean(conditions[name]), **estimates}
    if tones.keys() != conditions.keys():
        raise ValueError("Unexpected MP3 metadata")
    scores = {}
    for method in next(iter(tones.values())):
        if method == "pat":
            continue
        residuals = [row[method] - row["pat"] for row in tones.values()]
        scores[method] = {
            "mae": mean(map(abs, residuals)),
            "bias": mean(residuals),
            "response_mae": mean(
                abs(tones[k][method] - y) for k, ys in conditions.items() for y in ys
            ),
        }
    return {"tones_ms": tones, "scores_ms": scores, "initial_placement_ms": placement}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(json.dumps(evaluate(parser.parse_args().folder), indent=2))
