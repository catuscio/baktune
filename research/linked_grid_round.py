"""End-to-end paired stress with a trusted prior module and synthetic captures."""

import argparse
import csv
import json
import tempfile
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

import kit_enst as enst
import kit_transfer as kit

from analyze import analyze
from core import mic_balance


def recorded(root, old):
    counts = Counter()

    def audit(paths):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            cfg = folder / "config.json"
            cfg.write_text(
                json.dumps(
                    {
                        "tracks": {k: [str(v.resolve())] for k, v in paths.items()},
                        "instrument": "drums",
                        "bpm": 120,
                        "beats": 4,
                        "downbeat_sec": 0,
                    }
                )
            )

            def run(name, fn):
                with patch.object(mic_balance, "review", fn):
                    analyze(cfg, folder / name, announce=False)
                with (folder / name / "hits.csv").open(encoding="utf-8-sig") as src:
                    return {(r["source"], r["sample"]): r for r in csv.DictReader(src)}

            a = run("old", old.review)
            b = run("new", mic_balance.review)
            removed = a.keys() - b.keys()
            if not b.keys() <= a.keys() or any(a[k] != v for k, v in b.items()):
                raise RuntimeError("Changed a retained row")
            if any(
                a[k]["editable"] != "0" or int(a[k]["suggested_samples"])
                for k in removed
            ):
                raise RuntimeError("Removed an editable or shifted marker")
            counts.update(
                takes=1,
                rows=len(a),
                moves=sum(bool(int(v["suggested_samples"])) for v in b.values()),
                removed=len(removed),
            )
        return {}

    with patch.object(enst, "engine", audit):
        for drummer in (1, 2, 3):
            enst.run(root, False, drummer)
            print(counts, flush=True)


def compare(path, root):
    spec = spec_from_file_location("previous", path)
    assert spec and spec.loader
    old = module_from_spec(spec)
    spec.loader.exec_module(old)
    if root:
        recorded(root, old)
        return
    for rate in (44100, 48000):
        stats = Counter()
        for i in range(8):
            channels, labels, width = kit.simulate(rate, 362814 + i, soft=bool(i % 2))
            subset = {m: channels[m] for m in ("kick1", "snare1", "hat1")}
            with patch.object(mic_balance, "review", old.review):
                before = kit.run(rate, subset)
            after = kit.run(rate, subset)
            stats.update(
                rows=len(before), removed=len(before) - len(after), slots=len(labels)
            )

            def moves(rows):
                return [
                    (r["source"], r["sample"], r["suggested_samples"])
                    for r in rows
                    if int(r["suggested_samples"])
                ]

            stats["moves"] += len(moves(after))
            if moves(before) != moves(after):
                raise RuntimeError(f"Changed proposed shifts at {rate}/{i}")
            for ms in (5, 20):
                a = kit.score(rate, before, labels, width, ms)
                b = kit.score(rate, after, labels, width, ms)
                for k, v in a.items():
                    if b[k]["tp"] != v["tp"] or b[k]["fp"] > v["fp"]:
                        raise RuntimeError(
                            f"Changed true hits or gained false hits at {rate}/{i}/{ms}/{k}"
                        )
        print(rate, stats, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("--enst", type=Path)
    args = parser.parse_args()
    compare(args.baseline, args.enst)
