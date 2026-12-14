"""Describe timing, never infer that the nearest subdivision must be correct."""

from bisect import bisect_right
from itertools import pairwise
from statistics import median


def describe(events, runs, config):
    # Beat-unit dictionary accepts tuplets, dotted durations and arbitrary ratios.
    units = config.get(
        "durations",
        {"8": 0.5, "8T": 1 / 3, "16": 0.25, "16T": 1 / 6, "32": 0.125, "32T": 1 / 12},
    )
    tempo = sorted(config.get("tempo_ms", [[0, config["bpm"]]]))
    if (
        not tempo
        or tempo[0][0] != 0
        or any(t[1] <= 0 for t in tempo)
        or not units
        or min(units.values()) <= 0
    ):
        raise ValueError(
            "Supply positive beat durations and a tempo map beginning at 0 ms"
        )

    def beats(a, b):
        i = bisect_right([t[0] for t in tempo], a) - 1
        total = 0
        while a < b:
            end = min(b, tempo[i + 1][0]) if i + 1 < len(tempo) else b
            total += (end - a) * tempo[i][1] / 60000
            i += 1
            a = end
        return total

    output = []
    for lead, start, end, land in runs:
        a = events[start : end + 1]
        tags = []
        details = []
        for x, y in pairwise(a):
            before = beats(x[0], y[0])
            after = beats(x[1], y[1])
            name = min(units, key=lambda k: abs(before / units[k] - 1))
            if y[0] - x[0] <= config.get("close_ms", 45):
                name = "close"
            elif abs(before / units[name] - 1) > config.get("fit", 0.16):
                name = "free"
            details.append([name, round(before, 5), round(after, 5)])
        dt = [x[1] for x in details]
        if len({d[0] for d in details}) > 1:
            tags.append("mixed")
        if any(len(x[2]) > 1 for x in a):
            tags.append("overlap_or_bleed")
        if len(dt) >= 4:
            m = len(dt) // 2
            if min(dt) > 0 and median(dt[-m:]) < 0.8 * median(dt[:m]):
                tags.append("accelerating_candidate")
            if min(dt) > 0 and median(dt[-m:]) > 1.25 * median(dt[:m]):
                tags.append("slowing_candidate")
            if min(dt) > 0 and max(median(dt[::2]), median(dt[1::2])) > 1.4 * min(
                median(dt[::2]), median(dt[1::2])
            ):
                tags.append("alternating_candidate")
        for rule in config.get("motifs", []):
            lanes = rule.get("lanes", [])
            offsets = rule.get("beats", [])
            n = len(lanes) or len(offsets) + 1
            if (not lanes and not offsets) or (offsets and len(offsets) != n - 1):
                raise ValueError("Invalid motif")
            for k in range(len(a) - n + 1):
                hits = all(v == "*" or v in a[k + h][2] for h, v in enumerate(lanes))
                times = all(
                    abs(details[k + h][1] - t) <= rule.get("tolerance_beats", 0.04)
                    for h, t in enumerate(offsets)
                )
                if hits and times:
                    tags.append([rule["name"], start + k])
        output.append(
            {"context": [lead, start, end, land], "tags": tags, "steps": details}
        )
    return output
