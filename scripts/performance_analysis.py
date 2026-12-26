"""Screen one guitar or bass performance and one optional timing reference.

The first capture supplies note estimates. Linked captures supply phase evidence,
never extra votes for a note. Timing estimates do not decide what to edit.
"""

import argparse
import csv
import json
from bisect import bisect_left
from collections import Counter
from itertools import pairwise
from pathlib import Path

import numpy as np

from analyze import phase_rows, revision
from core.bass_contact import contacts, guard
from core.events import (
    DIVISIONS,
    contour,
    detect,
    detect_interval,
    envelope_landmarks,
    landmarks,
    rms_blocks,
    string_event,
)
from core.join_review import attacks
from core.tracks import STYLES, playing_style
from phase_windows import STRING_BANDS
from studio import audio_io
from timing_map import song_grid


def markers(x, rate, bpm, instrument, style=None, *, grid=None, start=0, division=16):
    """Estimate relative note samples in a mono/stereo window at song frame start."""
    if instrument == "reference":
        style = style or "reference"
    elif instrument in STYLES:
        style = playing_style({"instrument": instrument, "style": style})
    else:
        raise ValueError("Choose guitar or bass")
    if not (
        8000 <= rate <= 384000
        and 20 <= bpm <= 400
        and type(division) is int
        and division in DIVISIONS
        and x.ndim == 2
        and x.shape[1] in (1, 2)
        and np.isfinite(x).all()
    ):
        raise ValueError("Check tempo, rate and mono or stereo samples")
    if not len(x) or (np.max(x) < 1e-6 and np.min(x) > -1e-6):
        return []
    stop = start + len(x)
    points = [start]
    if grid:
        points.extend(
            round(origin) for origin in grid.origins[1:] if start < round(origin) < stop
        )
    points.append(stop)
    found = []
    hop = round(rate * 0.002)
    pad = round(rate * 0.25)
    for left, right in pairwise(points):
        interval = 240 / bpm / division
        if grid:
            bar = grid.locate(max(grid.offset, left))
            interval = float(grid.measure(bar)[1]) / rate / (division // 4)
        # Keep the analysis lattice anchored to song frame zero. Overlap for
        # context, then let exactly one interval own each estimated attack.
        base = max(start, left - pad)
        base += -base % hop
        block = x[base - start : right + pad - start]
        found.extend(
            base + sample - start
            for sample in detect_interval(
                block, rate, interval, style, instrument=instrument
            )
            if left <= base + sample < right
        )
    return found


def _first_marker(grid):
    """Include the pickup whose nearest subdivision is the first downbeat."""
    return max(0, grid.offset - int(grid.measure(1)[1] / 8)) if grid else 0


def _measure(
    path,
    bpm,
    grid,
    instrument,
    style=None,
    *,
    start=0,
    stop=None,
    as_reference=False,
    origins=None,
):
    """Keep markers and 5 ms levels, never full-song PCM or spectra.

    Finger screens use the same contact estimator on both performances.
    A reference-only read for drum analysis retains the original detector.
    """
    main = instrument != "reference" and not as_reference
    contact = (
        instrument == "bass"
        and style in (None, "finger")
        and (main or origins is not None)
    )
    shifted = []
    positions = []
    levels = []
    with audio_io.reader(path) as stream:
        rate = stream.samplerate
        end = min(len(stream), stop) if stop is not None else len(stream)
        step = round(rate * 0.005)
        size = step * min(2400, 576000 // step)
        pad = round(rate * 0.25)
        # Keep the 5 ms RMS clock on the song. The first block uses less
        # than one step of the existing left context. Never extend the read.
        anchor = start - start % step
        envelope = np.empty(max(0, end - anchor) // step if main or contact else 0)
        for left in range(start, end, size):
            right = min(end, left + size)
            base = max(0, left - pad)
            stream.seek(base)
            x = stream.read(min(end, right + pad) - base, always_2d=True)
            if main or contact:
                a, b = (left - anchor) // step, (right - anchor) // step
                envelope[a:b] = rms_blocks(
                    x[anchor + a * step - base : anchor + b * step - base], rate
                )
            points = markers(x, rate, bpm, instrument, style, grid=grid, start=base)
            # Anchor read ownership and strength to the detected body.
            # The earlier contact can cross a streaming block boundary.
            proposed = contacts(x, rate, points) if contact else None
            for i, t in enumerate(points):
                if not left <= base + t < right:
                    continue
                positions.append(base + t)
                if proposed is not None:
                    shifted.append(base + proposed[i])
                if main:
                    # Stop the leading 40 ms measurement before a following note.
                    following = points[i + 1] if i + 1 < len(points) else len(x)
                    attack = x[t : min(following, t + round(0.04 * rate))]
                    levels.append(float(np.sqrt(np.mean(attack**2))))
    if contact:
        first = _first_marker(grid)

        def slot(t):
            key, seconds, step = _position(t, rate, bpm, grid)
            delta = abs(round(1000 * (t / rate - seconds), 1))
            return key, delta >= 400 * step, t >= first

        refined = guard(positions, shifted, envelope, rate, start, slot)
        if origins is not None:
            origins.update(
                (q, p) for p, q in zip(positions, refined, strict=True) if p != q
            )
        positions = refined
    return positions, envelope if main else np.empty(0), levels


def _position(t, rate, bpm, grid, division=16):
    if grid:
        return grid.nearby(max(t, grid.offset) / rate, division // 4)
    interval = 240 / bpm / division
    index = round(t / rate / interval)
    bar, slot = divmod(index, division)
    return (bar + 1, slot), index * interval, interval


def positions(values, length):
    if (
        not isinstance(values, list)
        or any(type(t) is not int or not 0 <= t < length for t in values)
        or values != sorted(set(values))
    ):
        raise ValueError("Expected increasing section-relative sample positions")
    return values


def _notes(envelope, frames, rate, samples, refs, slots, ref_frames):
    return envelope_landmarks(
        envelope,
        frames,
        rate,
        samples,
        refs,
        [
            rate * min(0.075, 0.44 * slot[2]) if t < ref_frames else 0
            for t, slot in zip(samples, slots, strict=True)
        ],
    )


def window_evidence(
    x,
    rate,
    bpm,
    instrument,
    style=None,
    *,
    grid=None,
    start=0,
    reference=None,
    label=None,
    annotations=None,
    legacy_first=None,
):
    """Return note evidence and waveform rows for the same listening window.

    Samples in the returned evidence are relative to the window. Its position
    on the song grid comes from start. Older fixed-tempo CLI manifests use a
    local grid and reference profile, which must reproduce existing decisions.
    """
    row = annotations or {}
    division = row.get("division", 16)
    if style is None:
        style = playing_style({"instrument": instrument})
    drums = instrument == "drums"
    bass = instrument == "bass"
    if drums:
        tempo = bpm
        if grid:
            # Use the shortest detection interval in this listening passage.
            first, last, _ = grid.window(start, start + len(x))
            tempo = max(float(grid.measure(b)[-1]) for b in range(first, last + 1))
        events = attacks(x, rate, tempo).tolist()
        refs = attacks(reference, rate, tempo).tolist() if reference is not None else []
    elif legacy_first is not None:
        events = detect(x, rate, bpm, division, style, instrument=instrument)
        refs = (
            detect(reference, rate, bpm, division, "reference")
            if reference is not None
            else []
        )
    else:

        def locate(audio):
            return markers(
                audio,
                rate,
                bpm,
                instrument,
                style,
                grid=grid,
                start=start,
                division=division,
            )

        events = locate(x)
        refs = locate(reference) if reference is not None else []
    samples = positions(row.get("marker_samples", events), len(x))
    refs = positions(row.get("reference_samples", refs), len(x))
    if legacy_first is not None:
        bar = rate * 240 / bpm
        notes = landmarks(
            x, rate, samples, refs, min(0.075 * rate, 0.44 * bar / division)
        )
        centers = []
        for t in samples:
            slot = round(t * division / bar)
            centers.append(
                (
                    legacy_first + slot // division,
                    slot % division,
                    slot * bar / division,
                )
            )
    else:
        slots = [_position(start + t, rate, bpm, grid, division) for t in samples]
        notes = _notes(
            rms_blocks(x, rate),
            len(x),
            rate,
            samples,
            refs,
            slots,
            len(reference) if reference is not None else len(x),
        )
        centers = [(b, slot, seconds * rate - start) for (b, slot), seconds, _ in slots]
    evidence = {
        "notes": notes,
        "pitch": [] if drums or style in ("strum", "chord") else contour(x, rate, bass),
        "candidates": events,
        "style": style,
        "reference": label,
        "reviewed": "marker_samples" in row,
        "expected": row.get("expected_notes"),
        "accents": row.get("expected_accents"),
        "phrase": row.get("phrase", ""),
        "division": division,
    }
    rows = []
    for note, (b, slot, center) in zip(notes, centers, strict=True):
        delta = (note["sample"] - center) * 1000 / rate
        if legacy_first is None:
            note["grid_ms"] = round(delta, 1)
        rows.append(
            [
                b,
                slot * 16 / division,
                "D" if drums else "BASS" if bass else "G",
                round(delta, 3),
                0,
                (note["ref"] - center) * 1000 / rate
                if note["ref"] is not None
                else None,
            ]
        )
    return evidence, rows


_FIELDS = [
    "seconds",
    "bar",
    "beat",
    "sub",
    "source",
    "vs_grid_ms",
    "flags",
    "reference",
    "vs_reference_ms",
    "sample",
    "hold_ms",
    "gap_ms",
    "attack_db_rel",
    "confidence",
    "uncertainty_ms",
    "articulation",
    "editable",
    "evidence",
]


def _rows(
    stream,
    data,
    refs,
    tag,
    rate,
    frames,
    bpm,
    grid,
    ref_frames,
    *,
    start=0,
    style=None,
    require_match=False,
    origins=None,
    ref_origins=None,
):
    from core.quantize import write_annotated

    # Release per-note envelope details before allocating the alignment plan.
    rows, bars = _measurements(
        data, refs, tag, rate, frames, bpm, grid, ref_frames, start=start, style=style
    )
    write_annotated(
        csv.writer(stream),
        _FIELDS,
        rows,
        refs,
        rate,
        frames,
        start=start,
        require_match=require_match,
        origins=origins,
        ref_origins=ref_origins,
        bpm=bpm,
        grid=grid,
    )
    return len(rows), bars


def _measurements(
    data, refs, tag, rate, frames, bpm, grid, ref_frames, *, start, style
):
    positions, envelope, levels = data
    # Keep an early attack nearest to beat one, but omit earlier pickup material.
    first = _first_marker(grid)
    slots = [_position(t, rate, bpm, grid) for t in positions]
    # Landmark indices are relative to the first song-aligned RMS block.
    anchor = start - start % round(rate * 0.005)
    notes = _notes(
        envelope,
        frames - anchor,
        rate,
        [t - anchor for t in positions] if anchor else positions,
        [t - anchor for t in refs] if anchor else refs,
        slots,
        max(0, ref_frames - anchor),
    )
    counts = Counter(
        key for (key, _, _), t in zip(slots, positions, strict=True) if t >= first
    )
    maximum = max(levels, default=0)
    flagged = Counter()
    rows = []
    for note, level, (key, seconds, step) in zip(notes, levels, slots, strict=True):
        t = note["sample"] + anchor
        if t < first:
            continue
        bar, slot = key
        off = round(1000 * (t / rate - seconds), 1)
        flags = []
        if abs(off) >= 400 * step:
            flags.append("edge")
        if counts[key] > 1:
            flags.append("multiple_notes")
        if flags:
            flagged[bar] += 1
        attack_ms = (
            max(0, note["peak"] - note["sample"]) * 1000 / rate
            if note["peak"] is not None
            else None
        )
        event = string_event(
            t, tag, style, level / maximum if maximum else 0.0, flags, attack_ms
        )
        release = note["release"]
        values = [
            round(t / rate, 4),
            bar,
            1 + slot // 4,
            ("1", "e", "&", "a")[slot % 4],
            tag,
            off,
            ",".join(flags),
            "reference1" if note["ref"] is not None else None,
            note["delta"],
            t,
            round(1000 * (release - note["sample"]) / rate, 1)
            if release is not None and release >= note["sample"]
            else None,
            note["gap_ms"],
            round(float(20 * np.log10(level / maximum)), 1) if level > 1e-8 else None,
            event.confidence,
            event.uncertainty_ms,
            event.articulation,
            int(event.editable),
            event.sources[0],
        ]
        # Reuse each private landmark dictionary instead of keeping both
        # the intermediate and the finished row alive for the whole song.
        note.clear()
        note.update(zip(_FIELDS, values, strict=True))
        rows.append(note)
    return rows, flagged.most_common()


def _phase(captures, instrument, positions, rate):
    """Compare against the main capture. Include each stereo pair once."""
    if len(captures) == 1 and audio_io.info(captures[0]).channels == 1:
        return []
    band = list(STRING_BANDS[instrument])
    # Bound random reads per capture independently of song duration.
    times = [
        positions[i] / rate
        for i in np.linspace(0, len(positions) - 1, min(64, len(positions)), dtype=int)
    ]
    rows = {}
    for i, path in enumerate(captures[1:] or captures, 2 if len(captures) > 1 else 1):
        first, other = instrument + "1", instrument + str(i)
        for row in phase_rows(captures[0], path, times, band, rate, first, other):
            if first != other or row[:2] == [first + ".L", first + ".R"]:
                rows[row[0], row[1]] = row
    return list(rows.values())


def analyze(config: Path, out: Path, *, window=None, first_bar=None):
    c = json.loads(config.read_text(encoding="utf-8"))
    instrument = c["instrument"]
    groups = c["tracks"]
    if (
        instrument not in STYLES
        or not isinstance(groups, dict)
        or set(groups) - {instrument, "reference"}
        or not groups.get(instrument)
        or any(not isinstance(paths, list) or not paths for paths in groups.values())
        or len(groups.get("reference", [])) > 1
    ):
        raise ValueError("Choose one performance and at most one reference")
    style = playing_style(c)
    bpm = float(c["bpm"])
    if not 20 <= bpm <= 400 or c.get("downbeat_sec", 0) != 0 or c.get("beats", 4) != 4:
        raise ValueError("Use a quarter-note tempo, tempoChanges and downbeatFrame")
    paths = {
        role + str(i): (config.parent / name).resolve(strict=True)
        for role, group in groups.items()
        for i, name in enumerate(group, 1)
    }
    stamps = {path: revision(path) for path in paths.values()}
    if len({s[:2] for s in stamps.values()}) != len(paths):
        raise ValueError("Duplicate input")
    tag = instrument + "1"
    main = paths[tag]
    info = audio_io.info(main)
    rate, frames = info.samplerate, info.frames
    if not 8000 <= rate <= 384000 or not frames:
        raise ValueError("Check recording sample rate and length")
    ref_frames = 0
    for name, path in paths.items():
        meta = audio_io.info(path)
        if name == "reference1":
            ref_frames = min(meta.frames, frames)
        if (
            meta.channels not in (1, 2)
            or meta.samplerate != rate
            or not meta.frames
            or (name != "reference1" and meta.frames != frames)
        ):
            raise ValueError("Use aligned mono or stereo recordings")
    grid = song_grid(c, rate, frames)
    if grid:
        bpm = grid.fields["bpm"]
    start, stop = window or (0, frames)
    if not 0 <= start < stop <= frames:
        raise ValueError("Invalid window")
    out.mkdir(parents=True, exist_ok=False)
    origins = {} if instrument == "bass" and style == "finger" else None
    ref_origins = {} if origins is not None else None
    data = _measure(
        main, bpm, grid, instrument, style, start=start, stop=stop, origins=origins
    )
    refs = []
    warnings = []
    if "reference1" in paths:
        # A different analysis window on the reference would create a timing
        # difference even when both recordings contain identical samples.
        refs = _measure(
            paths["reference1"],
            bpm,
            grid,
            instrument,
            style,
            as_reference=True,
            origins=ref_origins,
            start=start,
            stop=min(ref_frames, stop),
        )[0]
        if not refs:
            warnings.append("reference1 no clear attacks")
    with (out / "hits.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        count, bars = _rows(
            stream,
            data,
            refs,
            tag,
            rate,
            stop,
            bpm,
            grid,
            ref_frames,
            start=start,
            style=style,
            require_match="reference1" in paths,
            origins=origins,
            ref_origins=ref_origins,
        )
    if not count:
        warnings.append(tag + " no clear attacks")
    captures = [p for name, p in paths.items() if name != "reference1"]
    summary: dict = {
        "config": c,
        "sources": {key: str(path) for key, path in paths.items()},
        "frames": frames,
        "sample_rate": rate,
        "candidates": count,
        "listen_bars": bars,
        "polarity_columns": [
            "reference",
            "comparison",
            "Hz",
            "n",
            "median_inverted_minus_original_dB",
            "inversion_louder_count",
        ],
        "polarity": _phase(captures, instrument, data[0], rate),
        "warnings": warnings,
    }
    from models import runtime
    from tempo_estimate import attach_beats

    # Match the report's pickup boundary on both sides of the comparison.
    # Keep hidden lead-in markers available to the DSP protection checks above.
    model_start = max(start, _first_marker(grid))
    positions = data[0]
    if positions and positions[0] < model_start:
        positions = positions[bisect_left(positions, model_start) :]
    if model_start < stop:
        attach_beats(summary, main, bpm, (model_start, stop), first_bar=first_bar)
    if model_start < stop and instrument == "guitar":
        advice, supported = runtime.guitar(main, rate, model_start, stop, positions)
        if advice:
            summary.setdefault("model_evidence", {})["guitar"] = advice
            if advice["status"] == "dsp_fallback":
                warnings.append("Guitar model unavailable. Using DSP.")
            else:
                summary["model_supported"] = sorted(supported)
    elif model_start < stop and instrument == "bass":
        advice = runtime.bass(main, rate, model_start, stop, positions)
        if advice:
            summary.setdefault("model_evidence", {})["bass"] = advice
            if advice["status"] == "dsp_fallback":
                warnings.append("Bass model unavailable. Using DSP.")
    if any(revision(path) != stamp for path, stamp in stamps.items()):
        raise ValueError("Source changed while screening. Refresh tracks.")
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, allow_nan=False),
        encoding="utf-8",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    try:
        analyze(args.config, args.out)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as e:
        parser.error(str(e))
