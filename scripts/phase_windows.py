"""Compare summed mic pairs with both source arms over each surrounding phrase."""

from contextlib import ExitStack, contextmanager
from functools import partial
from pathlib import Path
from typing import NamedTuple

import numpy as np
from scipy.signal import butter, sosfiltfilt

from check_group import channel_sources
from core.tracks import performance
from studio import audio_io

BANDS = ((45, 180), (130, 350), (5000, 15000))
# Match the focused DI/amp measurements while retaining the common bands.
STRING_BANDS = {"guitar": (50, 3000), "bass": (30, 180)}
WINDOWS = (60, 100)
FLOOR = 1e-10


def default_bands(rate, instrument="drums"):
    ranges = tuple(band for band in BANDS if band[1] < rate / 2)
    if instrument == "drums":
        return ranges
    if instrument not in STRING_BANDS:
        raise ValueError("Unknown performance instrument")
    return (*ranges, STRING_BANDS[instrument])


def ratios(covariance, pairs):
    """Power of a pair's sum divided by the sum of its separate powers."""
    power = np.diag(covariance)
    a, b = pairs
    total = power[a] + power[b]
    summed = np.maximum(total + 2 * covariance[pairs], 0)
    return summed / np.maximum(total, 1e-20), total


def source_table(edits):
    # The first interval has zero delay. Unchanged head and tail are valid.
    return np.array([[0, 0, 2], *(e[:3] for e in edits)], dtype=np.int64)


def source_arms(edits, frames):
    """Map output frames through *all* neighboring cuts, in clip coordinates."""
    j, delay, length = edits.T
    k = np.searchsorted(j, frames, side="right") - 1
    position = np.clip((frames - j[k]) / (length[k] - 1), 0, 1)
    weight = (0.5 - 0.5 * np.cos(np.pi * position))[:, None]
    left = frames - delay[np.maximum(k - 1, 0)]
    right = frames - delay[k]
    # Unused handles need not exist outside the blend.
    left[position == 1] = right[position == 1]
    right[position == 0] = left[position == 0]
    return left, right, weight


def check_band(band, rate):
    if (
        not isinstance(band, (list, tuple))
        or len(band) != 2
        or any(type(f) not in (int, float) for f in band)
        or not 0 < band[0] < band[1] < rate / 2
    ):
        raise ValueError("Expected a frequency band below Nyquist")
    return tuple(band)


def _compare_band(entry, *, rate, pairs, raw, output, window, arms):
    a, b, weight = arms
    radius = len(weight) // 2
    band, sos = entry
    result = []
    src = sosfiltfilt(sos, raw, axis=0)
    out = sosfiltfilt(sos, output, axis=0)[window]
    for ms in WINDOWS:
        half = round(rate * ms / 2000)
        s = slice(radius - half, radius + half)
        left, right, f = src[a[s]], src[b[s]], weight[s]
        gram = left.T @ (left * (1 - f)) + right.T @ (right * f)
        before, level = ratios(gram / len(f), pairs)
        after, actual = ratios(out[s].T @ out[s] / len(f), pairs)
        delta = 10 * np.log10(np.maximum(after, 1e-20) / np.maximum(before, 1e-20))
        valid = (level > FLOOR) & (actual > FLOOR) & (before > 1e-10)
        result.append((band, ms, delta, level, valid))
    return result


class _FadeCenter(NamedTuple):
    band: tuple[float, float]
    ms: float
    change: np.ndarray
    level: np.ndarray
    active: np.ndarray
    lost: np.ndarray


def _fade_center(left, right, heard, rate, pairs):
    """Catch broadband sum loss masked by intact side energy over a short join."""

    def power(samples):
        data = np.asarray(samples, dtype=np.float64)
        gram = (data.T @ data) / len(data)
        ratio, level = ratios(gram, pairs)
        i, j = pairs
        # Require each microphone to be active above -65 dBFS.
        return ratio, level, np.minimum(gram[i, i], gram[j, j]) > 10 ** (-65 / 10)

    left_ratio, left_level, left_active = power(left)
    right_ratio, right_level, right_active = power(right)
    heard_ratio, heard_level, heard_active = power(heard)
    # Compare against *both* dry handles. Ignore already opposed pairs
    # and require 6 dB absolute sum loss in addition to the usual 3 dB
    # loss relative to separate channel power. Common gain cancels out.
    ref = np.minimum(left_ratio, right_ratio)
    active = left_active & right_active & heard_active & (ref >= 0.5)
    dry = np.minimum(left_ratio * left_level, right_ratio * right_level)
    lost = heard_ratio * heard_level <= 10 ** (-6 / 10) * dry
    delta = 10 * np.log10(np.maximum(heard_ratio, 1e-20) / np.maximum(ref, 1e-20))
    return _FadeCenter(
        (0, rate / 2),
        round(1000 * len(heard) / rate, 3),
        delta,
        np.minimum(left_level, right_level),
        active,
        lost,
    )


def measure(
    rate, edits, read, frames, mics, *, bands=None, instrument="drums", pool=None
):
    """Yield unrounded dB changes in upper-triangle order. Read only local audio."""
    if rate < 22050 or mics < 2:
        raise ValueError("Expected at least two channels at 22.05 kHz or higher")
    pairs = np.triu_indices(mics, 1)
    ranges = default_bands(rate, instrument) if bands is None else bands
    filters = {}
    for band in ranges:
        bounds = check_band(band, rate)
        key = bounds[0] if bands is None and bounds in BANDS else bounds
        filters[key] = butter(3, bounds, fs=rate, btype="bandpass", output="sos")
    if not filters:
        raise ValueError("Choose at least one frequency band")
    table = source_table(edits)
    pad = round(rate / 4)
    radius = round(rate * max(WINDOWS) / 2000)
    for frame, _, size, *_ in edits:
        middle = frame + size // 2
        lo, hi = middle - radius, middle + radius
        if lo < 0 or hi > frames:
            yield frame, None
            continue
        a, b, weight = source_arms(table, np.arange(lo, hi))
        # Use at least the same filter context as the dry seam check, allowing
        # larger displacements without wrapping indices around the clip.
        guard = round(rate * 0.075)
        start = max(0, min(middle - pad, int(min(a.min(), b.min())) - guard))
        end = min(frames, max(middle + pad, int(max(a.max(), b.max())) + 1 + guard))
        if min(a.min(), b.min()) < start or max(a.max(), b.max()) >= end:
            yield frame, None
            continue
        original, edited = read(start, end)
        if original.shape != (end - start, mics) or edited.shape != original.shape:
            raise ValueError("Mismatched linked sample arrays")

        compare = partial(
            _compare_band,
            rate=rate,
            pairs=pairs,
            raw=original,
            output=edited,
            window=slice(lo - start, hi - start),
            arms=(a - start, b - start, weight),
        )
        # Reading stays serial. Pool.map preserves the order of the bands and
        # finishes a window before any source buffer can be reused.
        ordered = pool.map if pool is not None else map
        rows = [row for group in ordered(compare, filters.items()) for row in group]
        # The middle half of short fades fits inside the existing read.
        # Preserve explicit band requests and skip unchanged dry handles.
        quarter = size // 4
        width = size - 2 * quarter
        if bands is None and 0.005 * rate <= width < 0.030 * rate:
            first = frame + quarter - lo
            left, right = a[first] - start, b[first] - start
            if left != right:
                pos = frame + quarter - start
                rows.append(
                    _fade_center(
                        original[left : left + width],
                        original[right : right + width],
                        edited[pos : pos + width],
                        rate,
                        pairs,
                    )
                )
        yield frame, rows


def summarize(measurements, mics):
    """Retain locations of losses. Silence and incomplete windows are not passes."""
    pairs = np.triu_indices(mics, 1)
    report = {"measured": 0, "weak": 0, "incomplete": [], "warnings": []}
    limits = dict(BANDS)
    for frame, rows in measurements:
        if rows is None:
            report["incomplete"].append(frame)
            continue
        for row in rows:
            if isinstance(row, _FadeCenter):
                band, ms, delta, level, valid, lost = row
                # Supplemental evidence only. Underpowered or already
                # opposed pairs cannot downgrade the long-window result.
                flags = valid & lost & (delta <= -3)
            else:
                band, ms, delta, level, valid = row
                report["weak"] += int((~valid).sum())
                flags = valid & (delta <= -3)
            report["measured"] += int(valid.sum())
            for i in np.flatnonzero(flags):
                report["warnings"].append(
                    {
                        "frame": frame,
                        "pair": [int(arr[i]) for arr in pairs],
                        "band_hz": list(band)
                        if isinstance(band, tuple)
                        else [band, limits[band]],
                        "window_ms": ms,
                        "change_db": round(float(delta[i]), 3),
                        "source_dbfs": round(float(10 * np.log10(level[i])), 2),
                    }
                )
    return report


@contextmanager
def group_reader(path, spec):
    """Run after check_group. Flatten in the same order as the renderer."""
    with ExitStack() as stack:
        tracks = [
            [stack.enter_context(audio_io.reader(Path(path).parent / p)) for p in pair]
            for pair in spec["pairs"]
        ]

        def read(start, end):
            def channel(reader, offset):
                reader.seek(start + offset)
                return reader.read(end - start)

            return [
                np.column_stack([channel(t[i], offset) for t in tracks])
                for i, offset in enumerate((spec["start"], 0))
            ]

        yield read


def inspect_group(path, spec, *, bands=None):
    mics = len(channel_sources(path, spec))
    if mics < 2:
        return {**summarize([], mics), "skipped": "single_channel"}
    instrument = performance(spec)
    with group_reader(path, spec) as read:
        results = measure(
            spec["rate"],
            spec["edits"],
            read,
            spec["frames"],
            mics,
            bands=bands,
            instrument=instrument,
        )
        data = summarize(results, mics)
    if instrument in STRING_BANDS:
        ranges = default_bands(spec["rate"], instrument) if bands is None else bands
        data["bands_hz"] = [list(band) for band in ranges]
    if bands is None and any(hi >= spec["rate"] / 2 for _, hi in BANDS):
        data["skipped_bands_hz"] = [
            list(band) for band in BANDS if band[1] >= spec["rate"] / 2
        ]
    return data
