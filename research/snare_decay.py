"""Replay the snare survey. Run with PYTHONPATH=scripts python research/snare_decay.py."""

import io
import json
import os
import subprocess
import sys
import tarfile
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from onset_holdout import BASE, ROOT
from survey_comparison import snare_variants

# Reported percentages, chronological micro F1 at +/- 5ms, 560 truths per column.
DECAYS = (42, 20, 14)
REPORTED = {
    "64/48": (73.87, 75.00, 74.72),
    "60/48": (90.20, 90.20, 90.20),
    "24/25": (100, 84.09, 78.20),
    "16/25": (100, 76.48, 67.52),
    "MaxFlux": (52.19, 57.14, 29.04),
    "MaxFlux + DSP": (88.57, 93.33, 68.85),
}


def generate(root):
    from evaluate_onsets import synthetic

    items = []
    for decay in DECAYS:
        for seed in range(101, 111):
            folder = root / f"{decay}-{seed}"
            folder.mkdir()
            manifest = synthetic(folder, seed=seed, snare_decay=decay)
            items.extend(
                (decay, t["technique"], str(folder / t["wav"]), t["onsets"])
                for t in json.loads(manifest.read_text())["tracks"]
                if t["kind"] == "snare"
            )
    (root / "items.json").write_text(json.dumps(items))


def measure(root, old):
    from analyze import events
    from evaluate_onsets import max_flux, metrics, refine
    from studio import audio_io

    groups = defaultdict(list)
    for decay, technique, path, truth in json.loads((root / "items.json").read_text()):
        dsp = [t for t, _ in events(path, "snare")]
        if old:
            x, rate = audio_io.read(path, always_2d=True)
            mx = max_flux(x, rate)
            methods = {
                "64/48": dsp,
                "60/48": snare_variants(x, rate, 30)["48"],
                "24/25": snare_variants(x, rate, 12)["25"],
                "16/25": snare_variants(x, rate, 8)["25"],
                "MaxFlux": mx,
                "MaxFlux + DSP": refine(mx, dsp),
            }
        else:
            methods = {"adaptive": dsp}
        for name, found in methods.items():
            for label in ("all", technique):
                groups[(decay, label, name)].append((truth, found))
    return [
        {
            "decay": d,
            "technique": t,
            "name": n,
            "scores": {str(m): metrics(rows, m) for m in (2, 5, 10, 30)},
        }
        for (d, t, n), rows in groups.items()
    ]


def run():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        generate(root)
        blob = subprocess.check_output(
            ["git", "archive", BASE, "scripts", "assets/player"], cwd=ROOT
        )
        with tarfile.open(fileobj=io.BytesIO(blob)) as tar:
            tar.extractall(root, filter="data")
        result = json.loads(
            subprocess.check_output(
                [sys.executable, __file__, "--baseline", tmp],
                env={**os.environ, "PYTHONPATH": str(root / "scripts")},
            )
        )
        result += measure(root, False)
        validate(result)
        return result


def validate(result):
    """Require all 18 survey cells, including when assertions are disabled."""
    pending = {(name, d) for name in REPORTED for d in DECAYS}
    for row in result:
        if row["technique"] != "all":
            continue
        s = row["scores"]["5"]
        if s["matches"] + s["misses"] != 560:
            raise ValueError("Expected exactly 560 annotated strokes per cell")
        name, decay = row["name"], row["decay"]
        if name == "adaptive":
            continue
        if (name, decay) not in pending:
            raise ValueError(f"Unexpected or duplicate survey cell {name}, {decay}")
        pending.remove((name, decay))
        expected = REPORTED[name][DECAYS.index(decay)]
        measured = round(s["f1"] * 100, 2)
        if measured != expected:
            raise ValueError(
                f"{name}, decay {decay}: expected {expected}%, measured {measured}%"
            )
        row["matches_report"] = True
    if pending:
        raise ValueError(f"Missing survey cells {sorted(pending)}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--baseline":
        print(json.dumps(measure(Path(sys.argv[2]), True)))
    else:
        print(json.dumps(run(), allow_nan=False, indent=2))
