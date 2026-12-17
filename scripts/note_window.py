"""Read a page of guitar or bass evidence from an existing analysis."""

import argparse
import json
import math
from bisect import bisect_left
from pathlib import Path
from statistics import median


def pitch_change(times, hz, start, end, margin):
    """Approximate sustained motion. Skip sparse frames, jumps and octave errors."""
    lo = bisect_left(times, start + margin)
    hi = bisect_left(times, end - margin)
    if hi - lo < 6:
        return None
    for i in range(lo + 1, hi):
        if times[i] - times[i - 1] > 0.021 or abs(math.log2(hz[i] / hz[i - 1])) > 1 / 6:
            return None
    return round(12 * math.log2(median(hz[hi - 3 : hi]) / median(hz[lo : lo + 3])), 1)


def note_window(report: dict, offset=0, limit=24):
    """Rows use window-relative samples. Positive timing deltas mean later."""
    if offset < 0 or not 1 <= limit <= 128:
        raise ValueError("Use offset >= 0 and limit 1–128")
    evidence = report["evidence"]
    notes = evidence["notes"]
    rate = report["rate"]
    step = rate * 240 / report["bpm"] / evidence["division"]
    times = [p[0] for p in evidence["pitch"]]
    hz = [p[1] for p in evidence["pitch"]]
    margin = 0.045 if report["instrument"] == "bass" else 0.0275
    levels = report.get("attack_db", [])
    matches = [n["delta"] for n in notes if n["delta"] is not None]
    rows = []
    for i in range(offset, min(len(notes), offset + limit)):
        item = notes[i]
        t = item["sample"]
        stop = notes[i + 1]["sample"] if i + 1 < len(notes) else report["frames"]
        release = item["release"]
        rows.append(
            [
                t,
                item["grid_ms"]
                if "grid_ms" in item
                else round((t - round(t / step) * step) * 1000 / rate, 1),
                item["delta"],
                round((release - t) * 1000 / rate, 1)
                if release is not None and release >= t
                else None,
                item["gap_ms"],
                levels[i] if levels else None,
                pitch_change(
                    times,
                    hz,
                    t / rate,
                    (release if release is not None else stop) / rate,
                    margin,
                ),
            ]
        )
    end = offset + len(rows)
    return {
        "instrument": report["instrument"],
        "first": report["first"],
        "rate": rate,
        "reviewed": evidence["reviewed"],
        "expected": evidence["expected"],
        "matches": len(matches),
        "median_ref_ms": round(median(matches), 1) if len(matches) >= 3 else None,
        "columns": [
            "sample",
            "vs_grid_ms",
            "vs_ref_ms",
            "hold_ms",
            "gap_ms",
            "attack_db_rel",
            "pitch_change_st",
        ],
        "rows": rows,
        "total": len(notes),
        "next": end if end < len(notes) else None,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("report", type=Path, help="analysis.json or its directory")
    cli.add_argument("--section", type=int, default=1)
    cli.add_argument("--limit", type=int, default=24)
    cli.add_argument("--offset", type=int, default=0)
    args = cli.parse_args()
    try:
        path = args.report / "analysis.json" if args.report.is_dir() else args.report
        reports = json.loads(path.read_text(encoding="utf-8"))
        if not 1 <= args.section <= len(reports):
            raise ValueError("Select an existing section starting at 1")
        result = note_window(reports[args.section - 1], args.offset, args.limit)
        print(json.dumps(result, separators=(",", ":"), allow_nan=False))
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        ArithmeticError,
    ) as exc:
        cli.error(str(exc))
