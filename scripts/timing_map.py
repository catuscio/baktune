"""Experimental bar and beat sample calculator. No audio or project edits."""

import argparse
import csv
import re
import sys
from fractions import Fraction


def timing_map(bars, rate, changes, *, offset=0, frames=None):
    """Return half-open sample ranges with one row per denominator unit."""
    if not 1 <= bars <= 10000 or not 8000 <= rate <= 384000:
        raise ValueError("Use 1–10000 bars and 8000–384000 Hz.")
    if not 0 <= offset < 2**53 or (frames is not None and not offset < frames <= 2**53):
        raise ValueError("Check sample offset and recording length.")
    if not 1 <= len(changes) <= 256:
        raise ValueError("Provide 1–256 changes starting at bar 1.")
    points = {}
    previous = 0
    for item in changes:
        match = re.fullmatch(
            r"([0-9]{1,5}):([0-9]{1,3}(?:\.[0-9]{1,6})?):([0-9]{1,2})/(1|2|4|8|16|32)",
            item,
        )
        if not match:
            raise ValueError("Expected BAR:QUARTER_BPM:METER such as 1:120:4/4.")
        bar, bpm, num, den = match.groups()
        first, top, bottom = int(bar), int(num), int(den)
        tempo = Fraction(bpm)
        if not previous < first <= bars or (not previous and first != 1):
            raise ValueError(
                "Start at 1 and list unique changes in increasing bar order within the song."
            )
        if not 1 <= top <= 32 or not 20 <= tempo <= 400:
            raise ValueError("Use 1–32 beats and 20–400 quarter notes per minute.")
        points[first] = (bpm, top, bottom, Fraction(rate * 240, bottom) / tempo)
        previous = first

    cursor = Fraction(offset)
    rows = []
    current = points[1]
    for bar_no in range(1, bars + 1):
        current = points.get(bar_no, current)
        bpm, top, bottom, step = current
        for beat in range(1, top + 1):
            start = round(cursor)
            cursor += step
            end = round(cursor)
            if end > 2**53 or (frames is not None and end > frames):
                raise ValueError(
                    f"Bar {bar_no}, beat {beat} extends beyond the recording."
                )
            rows.append((bar_no, beat, bpm, f"{top}/{bottom}", start, end))
    return rows


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("bars", type=int, help="number of measures")
    cli.add_argument("--rate", type=int, required=True, help="sample rate in Hz")
    cli.add_argument(
        "--change",
        action="append",
        required=True,
        metavar="BAR:BPM:METER",
        help="repeat at each change, e.g. 1:120:4/4",
    )
    cli.add_argument("--offset", type=int, default=0, help="zero-based sample of bar 1")
    cli.add_argument(
        "--frames", type=int, help="total recording frames, including offset"
    )
    args = cli.parse_args()
    try:
        rows = timing_map(
            args.bars, args.rate, args.change, offset=args.offset, frames=args.frames
        )
    except ValueError as error:
        cli.error(str(error))
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        ["bar", "beat", "quarter_bpm", "meter", "start_sample", "end_exclusive"]
    )
    writer.writerows(rows)


if __name__ == "__main__":
    main()
