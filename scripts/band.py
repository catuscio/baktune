"""Rank reference departures across string reviews or prepare an annotated recheck."""

import argparse
import json
from pathlib import Path
from statistics import median


def rank(reports):
    results = []
    for report in reports:
        evidence = report["evidence"]
        notes = evidence["notes"]
        matches = [n for n in notes if n["delta"] is not None]
        center = median(n["delta"] for n in matches) if len(matches) >= 3 else None
        for note in matches:
            delta = note["delta"]
            results.append(
                {
                    "instrument": report["instrument"],
                    "first": report["first"],
                    "reference": evidence["reference"],
                    "sample": note["sample"],
                    "song_seconds": round(
                        (report["start"] + note["sample"]) / report["rate"]
                        if "tempoChanges" in report
                        else (report["first"] - 1) * 240 / report["bpm"]
                        + note["sample"] / report["rate"],
                        4,
                    ),
                    "delta_ms": delta,
                    "relative_ms": round(delta - center, 1)
                    if center is not None
                    else None,
                    "matches": len(matches),
                    "unmatched": len(notes) - len(matches),
                }
            )

    def magnitude(row):
        delta = row["relative_ms"]
        return abs(row["delta_ms"] if delta is None else delta)

    return sorted(results, key=magnitude, reverse=True)


def annotate(manifest, snapshot, storage):
    if (
        snapshot["project"] != manifest["storage"]
        or not storage
        or storage == manifest["storage"]
    ):
        raise ValueError("Check project identity and choose a fresh storage key")
    sections = [dict(s) for s in manifest["sections"]]
    for key, data in snapshot["performance"].items():
        if not data:
            continue
        if not 1 <= int(key) <= len(sections):
            raise ValueError("Unknown section")
        section = sections[int(key) - 1]
        if data.get("style"):
            if not isinstance(data["style"], str):
                raise ValueError("Expected a technique name")
            section["style"] = data["style"]
        for field, setting in [
            ("expected", "expected_notes"),
            ("accents", "expected_accents"),
        ]:
            value = data.get(field)
            if value is not None and (type(value) is not int or not 0 <= value <= 999):
                raise ValueError("Invalid performance count")
            section[setting] = value
    return {**manifest, "storage": storage, "sections": sections}


def read(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("rank").add_argument("reports", nargs="+")
    update = commands.add_parser("annotate")
    for arg in ("manifest", "snapshot", "storage", "output"):
        update.add_argument(arg)
    args = parser.parse_args()
    if args.action == "rank":
        print(
            json.dumps(
                rank([entry for path in args.reports for entry in read(path)]),
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        result = annotate(read(args.manifest), read(args.snapshot), args.storage)
        with Path(args.output).open("x", encoding="utf8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
