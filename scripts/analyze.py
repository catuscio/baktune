"""Local bar-aligned, common-origin stem screening. No DAW writes."""

from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import dataclass
from functools import lru_cache
from itertools import batched
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from scipy import signal

from core import flux, onsets
from core.tracks import BACKING, MICS, REFERENCES
from studio import audio_io
from timing_map import song_grid

if TYPE_CHECKING:
    from collections.abc import Callable


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def events(path, role, *, window=None, purpose="normal", candidates=None):
    """Legacy public seconds and relative strength interface."""
    found = candidates() if candidates else onset_events(path, role, window=window)
    if not found:
        return []
    with audio_io.reader(path) as source:
        return [
            (e.sample / source.samplerate, e.strength)
            for e in onsets.select(found, purpose)
        ]


def onset_events(path, role, *, window=None):
    # Process bounded chunks with overlap. Preserve channel energy on stereo sources.
    peaks = []
    with audio_io.reader(path) as f:
        sr = f.samplerate
        step = round(0.002 * sr)
        w = step * 8
        first, stop = window or (0, len(f))
        stop = min(stop, len(f))
        if first >= stop:
            # A listening reference can end before this passage.
            return []
        block = 12 * sr
        for start in range(first // block * block, stop, block):
            # Keep the original detector's hop lattice even after a seek.
            # Read only the requested interval and bounded transient context.
            a = max(0, start - sr)
            if window:
                a += max(0, (first - sr - a) // step) * step
            f.seek(a)
            size = min(start + block + sr, stop + sr) - a if window else 14 * sr
            x = f.read(size, dtype="float32", always_2d=True)
            if len(x) < w * 3 or np.max(np.abs(x)) < 1e-5:
                continue
            for peak in flux.detect(x, sr, role):
                frame = a + peak.frame
                # Keep context for strokes in a flam split by a seek boundary.
                lower = start if start > first else first - sr // 5
                upper = start + block if start + block < stop else stop + sr // 5
                if lower <= frame < upper:
                    p = peak.frame
                    clip = x[p : p + round(0.024 * sr)]
                    power = float(np.sum(clip * clip) / clip.size)
                    peaks.append(peak._replace(frame=frame, power=power))
    found = flux.candidates(peaks, sr, role, Path(path).name)
    return [e for e in found if first <= e.sample < stop]


@dataclass
class _Measurements:
    attacks: Callable
    polarity: Callable
    candidates: Callable
    # Single immutable snapshot. Concurrent misses may do duplicate work,
    # but never publish a key separately from its matching measurements.
    fused: tuple | None = None

    def __call__(self, path, role, revision):
        return self.attacks(path, role, revision)


def _fusion_settings():
    from models import registry

    return onsets.DETECTOR_VERSION, tuple(registry.signature())


def attack_cache():
    """Retain measurements only, within one connection. Regrid on every call."""

    @lru_cache(maxsize=48)
    def detect(path, role, revision, version):
        return tuple(onset_events(path, role))

    def candidates(path, role, revision):
        return detect(path, role, revision, onsets.DETECTOR_VERSION)

    @lru_cache(maxsize=48)
    def measure(path, role, revision, version):
        return tuple(
            events(path, role, candidates=lambda: candidates(path, role, revision))
        )

    @lru_cache(maxsize=64)
    def polarity(p, q, hits, band, sr, source, comparison, revisions):
        # A tempo change alone cannot change the audio at these exact times.
        return phase_rows(p, q, hits, list(band), sr, source, comparison)

    return _Measurements(
        lambda p, r, v: measure(p, r, v, onsets.DETECTOR_VERSION), polarity, candidates
    )


def revision(path):
    st = path.stat()
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def phase_rows(p, q, hits, band, sr, source, comparison):
    """Zero-lag sum vs difference. Keep stereo sides even when a fold cancels."""
    with audio_io.reader(p) as x, audio_io.reader(q) as y:
        sos = signal.butter(3, band, fs=sr, btype="bandpass", output="sos")

        def labels(name, width):
            return [name] if width == 1 else [name + ".L", name + ".R"]

        labels_x = labels(source, x.channels)
        labels_y = labels(comparison, y.channels)
        pairs = {(a, b): [] for a in labels_x for b in labels_y}
        for sides in (labels_x, labels_y):
            if len(sides) == 2:
                pairs[sides[0], sides[1]] = []
        size = round(0.12 * sr)
        crop = slice(round(0.02 * sr), round(0.09 * sr))

        def windows():
            for t in hits:
                start = round((t - 0.02) * sr)
                if start < 0 or start + size > min(len(x), len(y)):
                    continue
                x.seek(start)
                y.seek(start)
                yield np.column_stack(
                    (x.read(size, always_2d=True), y.read(size, always_2d=True))
                ).T

        # Each hit keeps its own independent padding and filter state.
        # Cap work per batch even for high-rate stereo microphones.
        width = x.channels + y.channels
        batch_size = max(1, min(16, 262144 // (size * width)))
        for batch in batched(windows(), batch_size):
            filtered = signal.sosfiltfilt(sos, np.stack(batch), axis=-1)[..., crop]
            # Preserve the single-hit reductions and threshold comparison.
            for hit in filtered:
                channels = dict(zip(labels_x + labels_y, hit, strict=True))
                levels = {name: np.std(data) for name, data in channels.items()}
                for (left, right), values in pairs.items():
                    if min(levels[left], levels[right]) < 1e-6:
                        continue
                    a, b = channels[left], channels[right]
                    values.append(
                        10
                        * np.log10(
                            (np.mean((a - b) ** 2) + 1e-15)
                            / (np.mean((a + b) ** 2) + 1e-15)
                        )
                    )
    return [
        [left, right, band, *phase_stats(values)]
        for (left, right), values in pairs.items()
    ]


def phase_stats(values):
    return [
        len(values),
        round(float(np.median(values)), 2) if values else None,
        int(sum(v > 0 for v in values)),
    ]


def phase(p, q, hits, band, sr):
    return phase_rows(p, q, hits, band, sr, "reference", "comparison")[0][3:]


def analyze(config, out, *, cache=None, window=None, announce=True):
    c = json.loads(config.read_text(encoding="utf-8"))
    bpm = float(c["bpm"])
    beats = c.get("beats", 4)
    origin = float(c["downbeat_sec"])
    check(
        math.isfinite(origin)
        and 0 < bpm <= 400
        and type(beats) is int
        and 1 <= beats <= 32,
        "Check fixed BPM, downbeat_sec and quarter-note count",
    )
    roles = {}
    meta = {}
    files = set()
    stamps = {}
    for role, paths in c["tracks"].items():
        check(role in MICS or role in BACKING, "Unknown role " + role)
        check(isinstance(paths, list) and paths, "Expected nonempty file list")
        roles[role] = []
        for name in paths:
            p = (config.parent / name).resolve(strict=True)
            stamps[p] = revision(p)
            info = audio_io.info(p)
            identity = stamps[p][:2]
            check(identity not in files, "Duplicate input " + name)
            files.add(identity)
            check(
                info.channels in (1, 2)
                and info.samplerate >= 22050
                and info.frames > 0,
                "Check channel count/rate/length",
            )
            meta[p] = info
            roles[role].append(p)
    drums = [p for role, paths in roles.items() if role in MICS for p in paths]
    check(drums, "Choose at least one microphone from the performance")
    references = [r for r in REFERENCES if r in REFERENCES[:3] or r in roles]
    check(
        len({(meta[p].samplerate, meta[p].frames) for p in drums}) == 1,
        "Drum sample rates or lengths differ. Check alignment and export common boundaries.",
    )
    sr = meta[drums[0]].samplerate
    if window:
        check(0 <= window[0] < window[1] <= meta[drums[0]].frames, "Invalid window")
        check(all(m.samplerate == sr for m in meta.values()), "Different sample rates")
    # Keep the legacy CLI column layout unless a performance was specified.
    precise = c.get("instrument") == "drums"
    check(origin < meta[drums[0]].duration, "Downbeat outside recording")
    grid = song_grid(c, sr, meta[drums[0]].frames)
    first_frame = 0
    if grid:
        check(origin == 0, "Use downbeatFrame only for a mapped recording.")
        origin = grid.offset / sr
        if grid.offset:
            # Include early attacks nearest to beat one, up to half of the
            # first subdivision. A cut at frame zero has no pre-attack audio.
            first_beat = grid.measure(1)[1]
            first_frame = max(1, grid.offset - int(first_beat / 8))

    def nearest(t):
        if grid:
            # Clamp only the lookup. Keep the recorded time for every delta.
            return grid.nearby(max(t, origin))
        step = 60 / bpm / 4
        j = round((t - origin) / step)
        return j, origin + j * step, step

    out.mkdir(parents=True, exist_ok=False)
    from core.fusion import fuse
    from core.quantize import write_annotated

    observations = {}
    evidence = {}
    reference_samples = []
    chosen = c.get("referenceRole", "backing")
    refs = {}
    hits = []
    names = {}
    warnings = []
    string_points = {}
    fusion_settings = fusion_key = None
    if precise:
        from concurrent.futures import ThreadPoolExecutor

        def detect_mic(pair):
            role, p = pair
            band = "snare" if role == "bottom" else role
            if isinstance(cache, _Measurements) and not window:
                return cache.candidates(p, band, stamps[p])
            return onset_events(p, band, window=window)

        mics = {
            f"{role}{i}": (role, p)
            for role, paths in roles.items()
            if role in MICS
            for i, p in enumerate(paths, 1)
        }
        if isinstance(cache, _Measurements) and not window:
            inputs = tuple((tag, path, stamps[path]) for tag, (_, path) in mics.items())
            fusion_settings = _fusion_settings()
            fusion_key = (fusion_settings, sr, inputs)
        # Limit simultaneous FFT scratch space for high-rate or stereo recordings.
        workers = min(4, max(1, 192000 // sr))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for role, paths in roles.items():
                if role not in ("bass", "guitar", "rhythm", "lead"):
                    continue
                from performance_analysis import _measure

                # Use the same detector when the player switches which part
                # is the reference. Only omit the per-note level measurements.
                instrument = "bass" if role == "bass" else "guitar"
                style = {"bass": "finger", "rhythm": "strum"}.get(role, "picked")
                for path in paths:
                    if meta[path].samplerate == sr:
                        string_points[path] = pool.submit(
                            _measure,
                            path,
                            bpm,
                            grid,
                            instrument,
                            style,
                            as_reference=True,
                            start=window[0] if window else 0,
                            stop=window[1] if window else None,
                        )
            observations = dict(
                zip(mics, pool.map(detect_mic, mics.values()), strict=True)
            )
    for role, paths in roles.items():
        for i, p in enumerate(paths, 1):
            tag = role + str(i)
            names[tag] = str(p)
            if precise and role in MICS:
                if not observations[tag]:
                    warnings.append(tag + " no clear attacks")
                continue
            # Auxiliary mics contribute polarity evidence without creating
            # extra drum strokes. A lone ambient capture can still be screened.
            if (
                (role == "bottom" and "snare" in roles)
                or (role == "oh" and "hat" in roles)
                or (role == "room" and MICS.intersection(roles) - {"room"})
            ):
                continue
            band = "snare" if role == "bottom" else role
            # The connection cache only stores whole recordings.
            if p in string_points:
                found = [(t / sr, 1.0) for t in string_points[p].result()[0]]
            elif window:
                found = events(p, band, window=window)
            else:
                found = cache(p, band, stamps[p]) if cache else events(p, band)
            if not found:
                warnings.append(tag + " no clear attacks")
            for t, v in found:
                if grid and (
                    round(t * sr) < first_frame or t >= meta[drums[0]].duration
                ):
                    continue
                j, position, step = nearest(t)
                if role == chosen:
                    reference_samples.append(round(t * sr))
                if role in BACKING:
                    if abs(t - position) <= min(0.085, 0.45 * step):
                        refs.setdefault((role, j), []).append((v, t, tag))
                else:
                    hits.append((t, role, tag, v))
    protected = []
    pending = None
    if precise:
        # Association uses only ordered drum observations and source audio.
        # Keep window context, reference matching, grid and moves out of it.
        previous = cache.fused if isinstance(cache, _Measurements) else None
        if previous is not None and previous[0] == fusion_key:
            linked = previous[1]
        else:
            linked = fuse(observations, names, sr)
            if fusion_key is not None and len(linked) <= 100_000:
                pending = (fusion_key, tuple(linked))
        for tag, event in linked:
            role = tag.rstrip("0123456789")
            if event.protected:
                protected.append(event.sample)
            if event.sample < first_frame or not onsets.select(
                [event], "detail" if window else "normal"
            ):
                continue
            if (
                (role == "bottom" and "snare" in roles)
                or (role == "room" and MICS.intersection(roles) - {"room"})
                or (role == "oh" and "hat" in roles)
            ):
                continue
            evidence[tag, event.sample] = event
            hits.append((event.sample / sr, role, tag, event.strength))
    strong = np.array(
        sorted(t for t, r, _, v in hits if r in ("kick", "snare", "tom") and v >= 0.55)
    )
    rows = []
    last = -1
    ranking = {}
    # Bleed across microphones must not multiply votes. Review rolls separately.
    slots = {}
    for t, r, _, _ in hits:
        if r in ("kick", "snare", "tom"):
            slots.setdefault(nearest(t)[0], []).append(t)
    for t, r, tag, _ in sorted(hits):
        if r == "oh":
            if t - last < 0.04 or np.any(np.abs(strong - t) < 0.05):
                continue
            last = t
        j, position, step = nearest(t)
        if grid:
            bar, k = j
        else:
            bar, k = divmod(j, beats * 4)
            bar += 1
        off = round(
            (t - position) * 1000 if grid else (t - origin - j * step) * 1000, 1
        )
        flags = []
        values = []
        diffs = []
        if abs(off) >= step * 400:
            flags.append("edge")
        if r in ("kick", "snare", "tom") and max(slots[j]) - min(slots[j]) > 0.035:
            flags.append("multiple_hits")
        if r == "oh":
            flags.append("cymbal_only")
        for role in references:
            options = refs.get((role, j), [])
            if not options:
                values.extend(["", ""])
                diffs.append(None)
                continue
            _, u, ref = max(options)
            if max(a[1] for a in options) - min(a[1] for a in options) > 0.025:
                flags.append(role + "_spread")
            diff = round(1000 * (t - u), 1)
            diffs.append(diff)
            values.extend([ref, diff])
        a, b, z = diffs[:3]
        if a is not None and b is not None:
            if abs(a - b) > 25:
                flags.append("guitars_split")
            elif (
                r in ("kick", "snare", "tom")
                and min(abs(a), abs(b)) >= 35
                and a * b > 0
            ):
                if r == "kick" and z is not None and abs(z) <= 15:
                    flags.append("bass_locked")
                if not flags:
                    flags.append("listen")
                    ranking.setdefault(bar, set()).add(k)
        details = []
        if precise:
            event = evidence[tag, round(t * sr)]
            details = [
                event.sample,
                round(event.confidence, 3),
                round(event.uncertainty_ms, 2),
                event.articulation,
                int(bool(onsets.select([event], "edit"))),
                " ".join(event.sources),
            ]
        rows.append(
            [
                round(t, 4),
                bar,
                k // 4 + 1,
                ["1", "e", "&", "a"][k % 4],
                tag,
                off,
                *values[:6],
                ",".join(flags),
                *values[6:],
                *details,
            ]
        )
    fields = [
        "seconds",
        "bar",
        "beat",
        "sub",
        "source",
        "vs_grid_ms",
        "rhythm",
        "vs_rhythm_ms",
        "lead",
        "vs_lead_ms",
        "bass",
        "vs_bass_ms",
        "flags",
        *(field for role in references[3:] for field in (role, f"vs_{role}_ms")),
        *(
            [
                "sample",
                "confidence",
                "uncertainty_ms",
                "articulation",
                "editable",
                "evidence",
            ]
            if precise
            else []
        ),
    ]
    with (out / "hits.csv").open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        if precise:
            write_annotated(
                writer,
                fields,
                [dict(zip(fields, row, strict=True)) for row in rows],
                reference_samples,
                sr,
                window[1] if window else meta[drums[0]].frames,
                protected,
                start=window[0] if window else 0,
                require_match=chosen in roles,
                bpm=bpm if grid or (beats == 4 and origin == 0) else None,
                grid=grid,
            )
        else:
            writer.writerow(fields)
            writer.writerows(rows)
    pairs = {}
    strong_times = {}
    for t, role, tag, v in hits:
        if role in ("kick", "snare") and v >= 0.75:
            strong_times.setdefault(tag, set()).add(t)
    for role, band in [("snare", [130, 350]), ("kick", [45, 115])]:
        for index, main in enumerate(roles.get(role, []), 1):
            tag = f"{role}{index}"
            times = strong_times.get(tag, set())
            targets = [role, "oh", "room"]
            if role == "snare":
                targets.insert(1, "bottom")
            for other in targets:
                for i, p in enumerate(roles.get(other, []), 1):
                    if other == role and i <= index:
                        continue
                    peer = f"{other}{i}"
                    # Use both close mics' evidence irrespective of file order.
                    probes = tuple(sorted(times | strong_times.get(peer, set())))
                    if isinstance(cache, _Measurements) and not window:
                        measured = cache.polarity(
                            main,
                            p,
                            probes,
                            tuple(band),
                            sr,
                            tag,
                            peer,
                            (stamps[main], stamps[p]),
                        )
                    else:
                        measured = phase_rows(main, p, probes, band, sr, tag, peer)
                    for row in measured:
                        pairs.setdefault((row[0], row[1], *band, *row[3:]), row)
    check(
        all(revision(p) == stamp for p, stamp in stamps.items()),
        "Source changed while screening. Refresh tracks.",
    )
    summary = {
        "config": c,
        "sources": names,
        "frames": meta[drums[0]].frames,
        "sample_rate": sr,
        "candidates": len(rows),
        "listen_bars": sorted(
            ((bar, len(v)) for bar, v in ranking.items()), key=lambda x: -x[1]
        ),
        "polarity_columns": [
            "reference",
            "comparison",
            "Hz",
            "n",
            "median_inverted_minus_original_dB",
            "inversion_louder_count",
        ],
        "polarity": list(pairs.values()),
        "warnings": warnings,
    }
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    if (
        isinstance(cache, _Measurements)
        and pending is not None
        and fusion_settings == _fusion_settings()
    ):
        # Publish only after source revision validation and successful reports.
        cache.fused = pending
    if announce:
        print(len(rows), "candidates;", summary["listen_bars"][:10], warnings)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    try:
        analyze(args.config, args.out)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as e:
        parser.error(str(e))
