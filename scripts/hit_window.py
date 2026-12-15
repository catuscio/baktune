"""Read selected bars from a BakTune drum analysis without re-running it."""

import argparse
import csv
import json
from pathlib import Path


def hit_window(report: Path, first: int, last: int, offset=0, limit=24):
    if not (1 <= first <= last and offset >= 0 and 1 <= limit <= 128):
        raise ValueError("Expected ordered bars, offset >= 0 and limit 1–128")
    path = report / "hits.csv"
    if path.resolve() != path or not path.is_file():
        raise ValueError("Missing drum analysis")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream)
        fields = next(rows, [])
        if fields[:4] != ["seconds", "bar", "beat", "sub"]:
            raise ValueError("Invalid analysis columns")
        hits = []
        count = 0
        for row in rows:
            if first <= int(row[1]) <= last:
                if offset <= count < offset + limit:
                    hits.append(row)
                count += 1
    end = offset + len(hits)
    return {
        "columns": fields,
        "rows": hits,
        "total": count,
        "next": end if end < count else None,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("report", type=Path)
    cli.add_argument("first", type=int)
    cli.add_argument("last", type=int)
    cli.add_argument("--offset", type=int, default=0)
    cli.add_argument("--limit", type=int, default=24)
    args = cli.parse_args()
    try:
        print(
            json.dumps(
                hit_window(
                    args.report.resolve(),
                    args.first,
                    args.last,
                    args.offset,
                    args.limit,
                ),
                separators=(",", ":"),
            )
        )
    except (OSError, ValueError) as exc:
        cli.error(str(exc))
