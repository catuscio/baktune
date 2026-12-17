"""Track expected energy along the actual edit map before averaging it."""

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfiltfilt

from check_group import channel_sources
from core.audio import envelope
from core.tracks import checked_groups
from phase_windows import (
    STRING_BANDS,
    check_band,
    group_reader,
    source_arms,
    source_table,
)

BANDS = {"tom": (45, 180), "oh": (5000, 15000), "room": (45, 15000), **STRING_BANDS}
WINDOWS = (12, 60)
ACTIVE = 10 ** (-65 / 10)


def default_bands(rate):
    """Keep unclassified drum channels broadband without assigning mic roles."""
    bands = {k: v for k, v in BANDS.items() if v[1] < rate / 2}
    bands["drum"] = (45, min(15000, rate * 0.45))
    return bands


def _minima(expected, heard, width, region):
    """Find the largest active loss on each mic, ignoring quiet points first."""
    ref = uniform_filter1d(expected, width, axis=0)[region]
    output = uniform_filter1d(heard, width, axis=0)[region]
    ratio = np.maximum(output, 1e-16) / np.maximum(ref, 1e-16)
    ratio[ref <= ACTIVE] = np.inf
    for mic, index in enumerate(ratio.argmin(axis=0)):
        if np.isfinite(ratio[index, mic]):
            yield (
                int(index),
                float(10 * np.log10(ratio[index, mic])),
                float(10 * np.log10(ref[index, mic])),
            )
        else:
            yield None


def _overlap(signal, arms, start, curve, sos, offset, width):
    """Separate the two contributions within one mic, including filter tails."""
    a, b = arms
    size = len(a)
    u, v = envelope(size, curve)
    parts = np.zeros((len(signal), 2))
    parts[:start, 0] = signal[:start]
    parts[start : start + size, 0] = a * u[:, 0]
    parts[start : start + size, 1] = b * v[:, 0]
    parts[start + size :, 1] = signal[start + size :]
    lo = start + offset - width // 2
    left, right = sosfiltfilt(sos, parts, axis=0)[lo : lo + width].T
    p, q = left @ left, right @ right
    if min(p, q) <= 1e-16:
        return {"overlap_db": None, "similarity": None}
    cross = left @ right
    ratio = max(1e-16, 1 + 2 * cross / (p + q))
    return {
        "overlap_db": round(float(10 * np.log10(ratio)), 3),
        "similarity": round(float(np.clip(cross / np.sqrt(p * q), -1, 1)), 5),
    }


def measure_tails(rate, edits, read, frames, groups, *, bands=None):
    """Compare local channel energy to a mapped reference on both sides of a fade."""
    if rate < 22050:
        raise ValueError("Expected at least 22.05 kHz")
    if bands is None:
        bands = default_bands(rate)
    filters = {
        role: butter(3, check_band(band, rate), fs=rate, output="sos", btype="bandpass")
        for role, band in bands.items()
        if groups.get(role)
    }
    if not filters:
        return
    selected = None
    table = source_table(edits)
    widths = {ms: round(ms * rate / 1000) for ms in WINDOWS}
    margin = max(widths.values())
    guard = round(rate * 0.2)
    for j, _, size, *shape in edits:
        curve = shape[0] if shape else "linear_sum"
        # The search extends half a window past both ends of the fade. The
        # running mean needs the other half on each side to avoid reflection.
        lo, hi = j - margin, j + size + margin
        if lo < 0 or hi > frames:
            yield j, None
            continue
        left, right, f = source_arms(table, np.arange(lo, hi))
        first = int(min(lo, left.min(), right.min()))
        last = int(max(hi, left.max() + 1, right.max() + 1))
        if first < 0 or last > frames:
            yield j, None
            continue
        start = max(0, first - guard)
        end = min(frames, last + guard)
        x, y = read(start, end)
        if x.ndim != 2 or x.shape != y.shape or len(x) != end - start:
            raise ValueError("Mismatched linked sample arrays")
        if selected is None:
            selected = checked_groups(groups, x.shape[1])
        rows = []
        for role, sos in filters.items():
            indices = selected[role]
            source = sosfiltfilt(sos, x[:, indices], axis=0) ** 2
            output = (
                sosfiltfilt(sos, y[:, indices], axis=0)[lo - start : hi - start] ** 2
            )
            # Average only after projecting each source sample. Otherwise a
            # protected hit on the unused arm can look like a missing decay.
            ref = source[left - start] * (1 - f) + source[right - start] * f

            def minima(width, ref=ref, output=output, size=size):
                half = width // 2
                region = slice(margin - half, margin + size + half)
                return list(_minima(ref, output, width, region))

            results = {ms: minima(width) for ms, width in widths.items()}
            for ms, width in widths.items():
                for column, mic in enumerate(indices):
                    value = results[ms][column]
                    if value is None:
                        rows.append(None)
                        continue
                    index, db, level = value
                    offset = index - width // 2
                    row = {
                        "role": role,
                        "mic": mic,
                        "window_ms": ms,
                        "offset_samples": offset,
                        "change_db": round(db, 3),
                        "source_dbfs": round(level, 2),
                    }
                    if row["change_db"] <= -3:
                        fade = slice(margin, margin + size)
                        arms = x[left[fade] - start, mic], x[right[fade] - start, mic]
                        row.update(
                            _overlap(
                                y[:, mic], arms, j - start, curve, sos, offset, width
                            )
                        )
                        if ms == 12:
                            if 24 not in results:
                                results[24] = minima(round(rate * 0.024))
                            for other in (24, 60):
                                marker = results[other][column]
                                row[f"min_{other}ms_db"] = (
                                    None if marker is None else round(marker[1], 3)
                                )
                    rows.append(row)
        yield j, rows


def summarize_tails(measurements):
    result = {"measured": 0, "weak": 0, "incomplete": [], "warnings": [], "worst": {}}
    for frame, rows in measurements:
        if rows is None:
            result["incomplete"].append(frame)
            continue
        for row in rows:
            if row is None:
                result["weak"] += 1
                continue
            result["measured"] += 1
            item = {"frame": frame, **row}
            role = row["role"]
            previous = result["worst"].get(role)
            if previous is None or row["change_db"] < previous["change_db"]:
                result["worst"][role] = item
            if row["change_db"] <= -3:
                result["warnings"].append(item)
    return result


def inspect_tails(path, spec, *, probes=None):
    """Use role presets or explicit channel lists and passbands for any source."""
    count = len(channel_sources(path, spec))
    rate = spec["rate"]
    if probes is None:
        groups = checked_groups(spec.get("groups", {}), count)
        bands = {k: v for k, v in default_bands(rate).items() if k in groups}
        if not bands:
            return {**summarize_tails([]), "skipped": "no_applicable_band"}
    else:
        if (
            not isinstance(probes, dict)
            or not probes
            or not all(
                isinstance(p, dict) and set(p) == {"channels", "band"}
                for p in probes.values()
            )
        ):
            raise ValueError("Provide named decay_bands with channels and band")
        groups = checked_groups({k: p["channels"] for k, p in probes.items()}, count)
        if len(groups) != len(probes):
            raise ValueError("Select channels for each decay band")
        bands = {k: check_band(p["band"], rate) for k, p in probes.items()}
    with group_reader(path, spec) as read:
        rows = measure_tails(
            rate, spec["edits"], read, spec["frames"], groups, bands=bands
        )
        result = summarize_tails(rows)
    result["bands_hz"] = {k: list(v) for k, v in bands.items()}
    return result
