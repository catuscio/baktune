"""Bar and beat positions for local analysis, listening and sample-aligned edits."""

import argparse
import csv
import re
import sys
from bisect import bisect_right
from fractions import Fraction


def _points(changes, rate, bars):
    if not isinstance(changes, (list, tuple)) or not 1 <= len(changes) <= 256:
        raise ValueError("Provide 1–256 changes starting at bar 1.")
    points = {}
    previous = 0
    for item in changes:
        if not isinstance(item, str):
            raise ValueError("Use BAR:BPM:METER strings.")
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

    return points


def meter_changes(changes):
    """Numerator at each change for validating sample-rate-independent proposals."""
    return {bar: point[1] for bar, point in _points(changes, 1, 10000).items()}


class SongGrid:
    """Sparse tempo segments, preserving fractional sample carry through each change."""

    def __init__(self, changes, rate, offset, frames):
        if type(offset) is not int or not 0 <= offset < frames <= 2**53:
            raise ValueError("Check the first downbeat frame against recording length.")
        self.rate = rate
        self.offset = offset
        self.changes = changes
        self.points = _points(changes, rate, 10000)
        self.bars = list(self.points)
        self.origins = [Fraction(offset)]
        for first, last in zip(self.bars[:-1], self.bars[1:], strict=True):
            _, top, _, step = self.points[first]
            self.origins.append(self.origins[-1] + (last - first) * top * step)
        if round(self.origins[-1]) >= frames:
            raise ValueError("A tempo change falls outside the recording.")

    @property
    def fields(self):
        return {
            "tempoChanges": self.changes,
            "downbeatFrame": self.offset,
            "bpm": float(self.points[1][0]),
        }

    def measure(self, bar):
        if not 1 <= bar <= 10001:
            raise ValueError("Check the bar number in the tempo map.")
        i = bisect_right(self.bars, bar) - 1
        first = self.bars[i]
        bpm, top, bottom, step = self.points[first]
        return self.origins[i] + (bar - first) * step * top, step, top, bottom, bpm

    def sample(self, bar, beat=1):
        base, step, top, _, _ = self.measure(bar)
        if not 1 <= beat < top + 1:
            raise ValueError(
                f"{bar}마디에는 {top}박이 있어요. 박 위치를 확인해 주세요."
            )
        return round(base + step * (Fraction(str(beat)) - 1))

    def locate(self, frame):
        """Return the bar containing this frame, including rounded bar boundaries."""
        i = bisect_right(self.origins, Fraction(frame) + Fraction(1, 2)) - 1
        if i < 0 or frame < self.offset:
            raise ValueError("Position precedes the first downbeat.")
        if round(self.origins[i]) > frame:
            i -= 1
        bar = self.bars[i]
        _, top, _, step = self.points[bar]
        bar += max(0, (frame - self.origins[i]) // (step * top))
        if self.sample(bar + 1) <= frame:
            bar += 1
        if bar > 10000:
            raise ValueError("Tempo map exceeds 10,000 bars.")
        return bar

    def nearby(self, seconds, subdivisions=4):
        """Return bar, subdivision, grid time and local step length."""
        if type(subdivisions) is not int or subdivisions < 1:
            raise ValueError("Use a positive number of subdivisions per beat")
        frame = round(seconds * self.rate)
        bar = self.locate(frame)
        base, step, top, _, _ = self.measure(bar)
        k = round((frame - base) * subdivisions / step)
        if k == top * subdivisions:
            bar += 1
            k = 0
            base, step, _, _, _ = self.measure(bar)
        return (
            (bar, k),
            float((base + k * step / subdivisions) / self.rate),
            float(step / (subdivisions * self.rate)),
        )

    def window(self, start, end):
        first, last = self.locate(start), self.locate(end - 1)
        if self.sample(first) != start:
            raise ValueError("Start each listening window on a bar")
        markers = []
        for bar in range(first, last + 1):
            base, step, top, bottom, bpm = self.measure(bar)
            for i in range(top):
                pos = round(base + i * step)
                if pos >= end:
                    break
                markers.append(
                    [
                        pos - start,
                        round(base + (i + 1) * step) - start,
                        bar,
                        i + 1,
                        float(bpm),
                        f"{top}/{bottom}",
                    ]
                )
        return first, last, markers


def song_grid(config, rate, frames):
    """Absent timing fields retain the original fixed-tempo engine path."""
    offset = config.get("downbeatFrame", 0)
    if "tempoChanges" not in config and type(offset) is int and offset == 0:
        return None
    changes = config.get("tempoChanges", [f"1:{config['bpm']}:4/4"])
    return SongGrid(changes, rate, offset, frames)


def timing_map(bars, rate, changes, *, offset=0, frames=None):
    """Return half-open sample ranges with one row per denominator unit."""
    if not 1 <= bars <= 10000 or not 8000 <= rate <= 384000:
        raise ValueError("Use 1–10000 bars and 8000–384000 Hz.")
    if not 0 <= offset < 2**53 or (frames is not None and not offset < frames <= 2**53):
        raise ValueError("Check sample offset and recording length.")
    points = _points(changes, rate, bars)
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
