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
from scipy import fft, signal

from core.tracks import BACKING, MICS, REFERENCES
from studio import audio_io
from timing_map import song_grid

if TYPE_CHECKING:
    from collections.abc import Callable


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def _spectrum(frames, taper, band):
    """Keep only the microphone band and bound the windowed FFT workspace."""
    count, channels, width = frames.shape
    # The two FFT workers can round their last few transforms differently
    # from full SIMD groups. Take equal, aligned batches from both halves
    # and leave both original tails together for the final call.
    half = (count + 1) // 2
    batch = 32 * max(1, (2 * 1024 * 1024) // (64 * channels * taper.nbytes))
    work = np.empty((min(4 * batch, count), channels, width), dtype=taper.dtype)
    # Preserve the column-major summation order of the original masked bins.
    result = np.empty((count, band.stop - band.start), dtype=taper.dtype, order="F")
    for start in range(0, half, batch):
        end = half if half - start <= 2 * batch else start + batch
        left = frames[start:end]
        right = frames[half + start : half + end]
        block = work[: len(left) + len(right)]
        np.multiply(left, taper, out=block[: len(left)])
        np.multiply(right, taper, out=block[len(left) :])
        bins = np.abs(fft.rfft(block, axis=-1, workers=2)[..., band])
        energy = bins[:, 0] if channels == 1 else bins.mean(axis=1)
        np.sqrt(energy[: len(left)], out=result[start:end])
        np.sqrt(energy[len(left) :], out=result[half + start : half + end])
        if end == half:
            break
    return result


def events(path, role, *, window=None):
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
        taper = np.hanning(w).astype("f")
        freq = np.fft.rfftfreq(w, 1 / sr)
        low, high = {
            "oh": (7500, 16000),
            "hat": (5500, 16000),
            "bass": (40, 2400),
            "kick": (40, 4200),
            "snare": (500, 8500),
            "tom": (60, 3500),
        }.get(role, (100, 10500))
        band = slice(freq.searchsorted(low), freq.searchsorted(high, side="right"))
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
            frames = np.lib.stride_tricks.sliding_window_view(x, w, axis=0)[::step]
            z = _spectrum(frames, taper, band)
            onset = z[3:] - z[:-3]
            np.maximum(onset, 0, out=onset)
            strength = onset.sum(1)
            del z, onset
            if not strength.size:
                continue
            for j in signal.find_peaks(
                strength, distance=32, prominence=max(0.00001, 0.03 * strength.max())
            )[0]:
                frame = a + (j + 3) * step + w // 2
                if max(first, start) <= frame < min(stop, start + block):
                    peaks.append((frame / sr, float(strength[j])))
    if not peaks:
        return []
    top = np.percentile([v for _, v in peaks], 97)
    return [(t, v / top) for t, v in peaks if v >= 0.48 * top and v > 1e-5]


@dataclass(frozen=True)
class _Measurements:
    attacks: Callable
    polarity: Callable

    def __call__(self, path, role, revision):
        return self.attacks(path, role, revision)


def attack_cache():
    """Retain measurements only, within one connection. Regrid on every call."""

    @lru_cache(maxsize=48)
    def measure(path, role, revision):
        return tuple(events(path, role))

    @lru_cache(maxsize=64)
    def polarity(p, q, hits, band, sr, source, comparison, revisions):
        # A tempo change alone cannot change the audio at these exact times.
        return phase_rows(p, q, hits, list(band), sr, source, comparison)

    return _Measurements(measure, polarity)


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
    refs = {}
    hits = []
    names = {}
    warnings = []
    for role, paths in roles.items():
        for i, p in enumerate(paths, 1):
            tag = role + str(i)
            names[tag] = str(p)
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
            if window:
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
                if role in BACKING:
                    if abs(t - position) <= min(0.085, 0.45 * step):
                        refs.setdefault((role, j), []).append((v, t, tag))
                else:
                    hits.append((t, role, tag, v))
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
                *([round(t * sr)] if precise else []),
            ]
        )
    with (out / "hits.csv").open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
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
                *(
                    field
                    for role in references[3:]
                    for field in (role, f"vs_{role}_ms")
                ),
                *(["sample"] if precise else []),
            ]
        )
        w.writerows(rows)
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
