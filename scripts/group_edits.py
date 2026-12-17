"""Translate bar and sample proposals to the common delay map used for rendering."""

import math


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def integer(value):
    _require(type(value) is int, "Expected integer")
    return value


def number(value):
    _require(
        type(value) in (int, float) and math.isfinite(value), "Expected finite number"
    )
    return value


def _target(option, row, first, base, bpm, rate, grid):
    """Resolve the dry position. A measured start can lead its displayed beat."""
    measured = "sample" in option or "sample" in row
    if "at" in option or "at" in row:
        _require(not measured, "Specify a sample or an elapsed time, not both")
        at = number(option.get("at", row.get("at")))
        _require(0 <= at <= 20, "구간 안의 초 단위 위치를 지정하세요.")
        if grid:
            return base + round(at * rate)
        return round(((first - 1) * 240 / bpm + at) * rate)
    bar = integer(option.get("bar", row.get("bar", first)))
    beat = number(option.get("beat", row.get("beat", 1)))
    _require(first <= bar <= row["last"], "구간 안에서 대상 마디를 선택하세요.")
    if grid:
        position = grid.sample(bar, beat)
    else:
        _require(1 <= beat < 5, "4/4박자의 1~4박을 선택하세요.")
        at = ((bar - first) * 4 + beat - 1) * 60 / bpm
        position = round(((first - 1) * 240 / bpm + at) * rate)
    if not measured:
        return position
    sample = integer(option.get("sample", row.get("sample")))
    _require(
        sample >= (grid.offset if grid else 0), "선택한 음의 시작 위치를 확인하세요."
    )
    # Each displayed slot is a quarter of a denominator beat. Use the
    # sounding side of a tempo change for an early pickup on a downbeat.
    step = float(grid.measure(grid.locate(sample))[1]) if grid else rate * 60 / bpm
    _require(
        abs(sample - position) <= step / 8 + 1,
        "감지한 음과 마디·박이 달라요. 다시 분석하고 음을 선택하세요.",
    )
    return sample


def _variant(option, position, start, end, rate):
    intent = None
    if "edits" in option:
        edits = option["edits"]
        _require(
            isinstance(edits, list) and 2 <= len(edits) <= 512,
            "Supply a closed edit map",
        )
        for entry in edits:
            _require(
                isinstance(entry, list)
                and len(entry) == 4
                and all(type(n) is int for n in entry[:3])
                and abs(entry[1]) < end - start,
                "Invalid sample map or source range",
            )
        _require(edits[-1][1] == 0 and any(e[1] for e in edits), "Return to zero delay")
    else:
        ms = number(option["ms"])
        _require(abs(ms) < (end - start) * 1000 / rate, "이동량이 구간 길이를 넘어요.")
        delay = round(ms * rate / 1000)
        _require(delay, "최소 한 샘플 이상 이동해 주세요.")
        target = position - start
        _require(0 <= target < end - start, "선택한 구간 안에서 타격을 지정하세요.")
        intent = {"source": position, "destination": position + delay}
        # Keep the complete attack and both of its shifted positions between fades.
        margin = round(rate * 0.065) + abs(delay)
        fade = round(rate * 0.025)
        left = target - margin - fade
        right = target + margin
        _require(
            left >= max(0, delay) and right + fade <= end - start + min(0, delay),
            "이동할 타격 앞뒤에 여유가 필요해요. 구간을 한 마디 늘려 주세요.",
        )
        edits = [[left, delay, fade, "linear_sum"], [right, 0, fade, "linear_sum"]]
    delta = [f"{e[1] * 1000 / rate:+.2f}" for e in edits if e[1]]
    label = ", ".join(dict.fromkeys(delta)) + " ms"
    return edits, (str(option.get("label", ""))[:48] + " " + label).strip(), intent


def sections(items, bpm, rate, frames, locale, grid=None):
    _require(
        isinstance(items, list) and 1 <= len(items) <= 100,
        "한 번에 1~100개 구간을 지정하세요.",
    )
    sections: dict[str, dict] = {}
    unit = rate * 240 / bpm
    for ix, row in enumerate(items, 1):
        first, last = integer(row["first"]), integer(row["last"])
        _require(
            1 <= first <= last
            and (last <= 10000 if grid else (last - first + 1) * unit <= 20 * rate),
            "구간을 20초 이하로 나눠 주세요.",
        )
        base, end = (
            (grid.sample(first), grid.sample(last + 1))
            if grid
            else (round((first - 1) * unit), round(last * unit))
        )
        _require(end <= frames, f"{last}마디가 녹음 길이를 넘어요.")
        variants = row.get("variants")
        if variants is None:
            ms = number(row["ms"])
            _require(
                abs(ms) < (end - base) * 1000 / rate, "이동량이 구간 길이를 넘어요."
            )
            variants = [
                {"ms": ms, "label": "지정한 만큼" if locale == "ko" else "Full move"},
                {"ms": ms / 2, "label": "절반만" if locale == "ko" else "Half move"},
            ]
            if round(ms * rate / 2000) in (0, round(ms * rate / 1000)):
                variants.pop()
        _require(
            isinstance(variants, list) and 1 <= len(variants) <= 8,
            "각 구간에 1~8개 보정안을 지정하세요.",
        )
        # A first-beat edit can borrow the preceding bar for playback. Never
        # reinterpret explicit section-local sample maps relative to padding.
        lead = max(
            0.2,
            max(
                (0.091 + 2 * abs(number(opt.get("ms", 0))) / 1000 for opt in variants),
                default=0,
            ),
        )
        positions = []
        for option in variants:
            if "edits" in option:
                _require(
                    not {"sample", "at", "ms"}.intersection(option)
                    and "sample" not in row,
                    "Use an explicit edit map or a movement",
                )
                positions.append(None)
            else:
                positions.append(_target(option, row, first, base, bpm, rate, grid))
        earliest = min([base] + [p for p in positions if p is not None])
        pad = (
            first > 1
            and None not in positions
            and any(p - base < lead * rate for p in positions)
        )
        start = (
            (grid.sample(first - 1) if grid else round((first - 2) * unit))
            if pad
            else base
        )
        _require(
            end - start <= 20 * rate,
            "앞 마디를 포함해 20초 이하가 되도록 구간을 줄여 주세요.",
        )
        take = max(start, earliest - round(rate * lead)) if pad else base
        if sections:
            previous = sections[str(ix - 1)]
            _require(
                previous["end"] <= base, "시작 순서대로 겹치지 않는 구간을 지정하세요."
            )
            previous["take"][1] = min(previous["end"], take)
        versions = {"A": []}
        labels = {"A": "원본" if locale == "ko" else "Original"}
        intents = {}
        for num, (opt, position) in enumerate(zip(variants, positions, strict=True), 1):
            key = chr(65 + num)
            edits, label, intent = _variant(opt, position, start, end, rate)
            if intent:
                intents[key] = intent
            _require(edits not in versions.values(), "동일한 보정안이 있어요.")
            versions[key] = edits
            labels[key] = label
        sections[str(ix)] = {
            "start": start,
            "end": end,
            "take": [take, end],
            "bars": [first, last],
            "title": str(row.get("title", ""))[:100],
            "versions": versions,
            "labels": labels,
            **({"intents": intents} if intents else {}),
        }
    for row in sections.values():
        left, right = row["take"]
        for edits in row["versions"].values():
            _require(
                all(
                    left <= row["start"] + e[0] and row["start"] + e[0] + e[2] <= right
                    for e in edits
                ),
                "편집 경계가 겹쳐요. 인접 구간을 하나로 합쳐 주세요.",
            )
    return sections
