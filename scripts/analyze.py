"""Local bar-aligned, common-origin stem screening. No DAW writes."""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
from contextlib import ExitStack
from dataclasses import dataclass
from functools import lru_cache
from itertools import batched, groupby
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
    reuse_reports: bool = True
    report: tuple[tuple, bytes, bytes] | None = None

    def __call__(self, path, role, revision):
        return self.attacks(path, role, revision)


def _fusion_settings():
    from models import registry

    return onsets.DETECTOR_VERSION, registry.snapshot()


_REPORT_LIMIT = 2 * 1024 * 1024


def attack_cache(*, reuse_reports=True):
    """Retain measurements and at most one exact report per connection."""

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
    def polarity(p, peers, hits, band, sr, source, revisions):
        # A tempo change alone cannot change the audio at these exact times.
        return _phase_peers(p, peers, hits, list(band), sr, source)

    return _Measurements(
        lambda p, r, v: measure(p, r, v, onsets.DETECTOR_VERSION),
        polarity,
        candidates,
        reuse_reports=reuse_reports,
    )


def revision(path):
    st = path.stat()
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def phase_rows(p, q, hits, band, sr, source, comparison):
    """Zero-lag sum vs difference. Keep stereo sides even when a fold cancels."""
    return _phase_group(p, ((q, comparison),), hits, band, sr, source)


def _phase_peers(p, peers, hits, band, sr, source):
    if len(peers) == 1:
        q, tag = peers[0]
        return phase_rows(p, q, hits, band, sr, source, tag)
    return _phase_group(p, peers, hits, band, sr, source)


def _phase_group(p, peers, hits, band, sr, source):
    """Read and filter a shared reference once for coincident probes.

    The analyzer groups only equal-length kit mics with identical probe
    lists. Each hit and each channel retains independent filter padding.
    """
    with ExitStack() as stack:
        streams = []
        labels = []
        pairs = {}
        for path, name in ((p, source), *peers):
            stream = stack.enter_context(audio_io.reader(path))
            sides = [name] if stream.channels == 1 else [name + ".L", name + ".R"]
            ids = range(len(labels), len(labels) + len(sides))
            if streams:
                for a in range(streams[0].channels):
                    for b in ids:
                        pairs[a, b] = []
                if streams[0].channels == 2:
                    pairs.setdefault((0, 1), [])
                if len(ids) == 2:
                    pairs[ids[0], ids[1]] = []
            streams.append(stream)
            labels.extend(sides)
        sos = signal.butter(3, band, fs=sr, btype="bandpass", output="sos")
        size = round(0.12 * sr)
        crop = slice(round(0.02 * sr), round(0.09 * sr))
        stop = min(map(len, streams)) - size
        starts = (round((t - 0.02) * sr) for t in hits)
        width = len(labels)
        batch_size = max(1, min(16, 262144 // (size * width)))
        for batch in batched((x for x in starts if 0 <= x <= stop), batch_size):
            windows = np.empty((len(batch), width, size))
            for row, start in zip(windows, batch, strict=True):
                at = 0
                for stream in streams:
                    stream.seek(start)
                    row[at : at + stream.channels] = stream.read(size, always_2d=True).T
                    at += stream.channels
            filtered = signal.sosfiltfilt(sos, windows, axis=-1)[..., crop]
            levels = np.std(filtered, axis=-1)
            for (left, right), values in pairs.items():
                active = np.minimum(levels[:, left], levels[:, right]) >= 1e-6
                if not active.any():
                    continue
                a, b = filtered[:, left], filtered[:, right]
                minus = np.mean((a - b) ** 2, axis=-1)
                plus = np.mean((a + b) ** 2, axis=-1)
                values.extend(
                    10 * np.log10((minus[active] + 1e-15) / (plus[active] + 1e-15))
                )
    return [
        [labels[left], labels[right], band, *phase_stats(values)]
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


def _unchanged(stamps):
    check(
        all(revision(p) == stamp for p, stamp in stamps.items()),
        "Source changed while screening. Refresh tracks.",
    )


def _announce(summary):
    print(
        summary["candidates"],
        "candidates;",
        summary["listen_bars"][:10],
        summary["warnings"],
    )


def analyze(
    config, out, *, cache=None, window=None, announce=True, preview_guards=None
):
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
    settings = report_key = None
    if isinstance(cache, _Measurements) and not window:
        settings = _fusion_settings()
        # Display reports deliberately omit some protected mic arrivals.
        if cache.reuse_reports and preview_guards is None and len(stamps) <= 64:
            # Preserve order and numeric types as they appear in the report.
            # No paths to mutable previous outputs, PCM, or approval state.
            report_key = (json.dumps(c), tuple(stamps.items()), settings)
            previous_report = cache.report
            if previous_report is not None and previous_report[0] == report_key:
                _, csv_data, details_data = previous_report
                with (out / "hits.csv").open("xb") as target:
                    target.write(csv_data)
                with (out / "summary.json").open("xb") as target:
                    target.write(details_data)
                _unchanged(stamps)
                check(
                    settings == _fusion_settings(), "Analysis settings changed. Retry."
                )
                if announce:
                    _announce(json.loads(details_data))
                return

    from core.fusion import fuse
    from core.quantize import write_annotated

    observations = {}
    evidence = {}
    model_evidence = {}
    reference_samples = []
    chosen = c.get("referenceRole", "backing")
    refs = {}
    hits = []
    names = {}
    warnings = []
    string_points = {}
    fusion_key = None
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
            fusion_key = (settings, sr, inputs)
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
    hidden = set()
    pending = None
    if precise:
        # Association uses only ordered drum observations and source audio.
        # Keep window context, reference matching, grid and moves out of it.
        previous = cache.fused if isinstance(cache, _Measurements) else None
        if previous is not None and previous[0] == fusion_key:
            linked = previous[1]
            model_evidence = previous[2].copy()
        else:
            linked = fuse(observations, names, sr, model_evidence)
            if model_evidence.get("drums", {}).get("status") == "dsp_fallback":
                warnings.append("Drum model unavailable. Using DSP.")
            elif fusion_key is not None and len(linked) <= 100_000:
                pending = (fusion_key, tuple(linked), model_evidence.copy())
        for tag, event in linked:
            role = tag.rstrip("0123456789")
            if event.protected:
                protected.append(event.sample)
            if event.sample < first_frame:
                continue
            if (
                (role == "bottom" and "snare" in roles)
                or (role == "room" and MICS.intersection(roles) - {"room"})
                or (role == "oh" and "hat" in roles)
            ):
                continue
            if not window and not onsets.select([event], "normal"):
                if not event.guard_neighbors:
                    continue
                # Preserve the original slot, neighbor and DP constraints. A
                # display-only veto must never create a new adjustment.
                hidden.add((tag, event.sample))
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
                    if (tag, round(t * sr)) not in hidden:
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
    # Large reports keep streaming. Capture small ones at the writer, never
    # by trusting a previously delivered CSV that could have been modified.
    capture = report_key is not None and len(rows) <= 16000
    snapshot = None
    csv_path = out / "hits.csv"
    with (
        io.StringIO(newline="")
        if capture
        else csv_path.open("x", encoding="utf-8-sig", newline="")
    ) as f:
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
                hidden=hidden,
            )
        else:
            writer.writerow(fields)
            writer.writerows(rows)
        if isinstance(f, io.StringIO):
            snapshot = f.getvalue().encode("utf-8-sig")
            with csv_path.open("xb") as target:
                target.write(snapshot)
    pairs = {}
    strong_times = {}
    for t, role, tag, v in hits:
        if (
            role in ("kick", "snare")
            and v >= 0.75
            and (tag, round(t * sr)) not in hidden
        ):
            strong_times.setdefault(tag, set()).add(t)
    for role, band in [("snare", [130, 350]), ("kick", [45, 115])]:
        for index, main in enumerate(roles.get(role, []), 1):
            tag = f"{role}{index}"
            times = strong_times.get(tag, set())
            targets = [role, "oh", "room"]
            if role == "snare":
                targets.insert(1, "bottom")
            checks = []
            primary = tuple(sorted(times))
            for other in targets:
                for i, p in enumerate(roles.get(other, []), 1):
                    if other == role and i <= index:
                        continue
                    peer = f"{other}{i}"
                    # Use both close mics' evidence irrespective of file order.
                    extra = strong_times.get(peer)
                    probes = tuple(sorted(times | extra)) if extra else primary
                    checks.append((probes, p, peer))
            # Preserve the original report order. Limit open readers on
            # projects with many room mics, even when all times coincide.
            for probes, group in groupby(checks, key=lambda check: check[0]):
                for peers in batched(((p, peer) for _, p, peer in group), 7):
                    if isinstance(cache, _Measurements) and not window:
                        measured = cache.polarity(
                            main,
                            peers,
                            probes,
                            tuple(band),
                            sr,
                            tag,
                            (stamps[main], *(stamps[p] for p, _ in peers)),
                        )
                    else:
                        measured = _phase_peers(main, peers, probes, band, sr, tag)
                    for row in measured:
                        pairs.setdefault((row[0], row[1], *band, *row[3:]), row)
    _unchanged(stamps)
    current = settings == _fusion_settings() if settings is not None else False
    if model_evidence and settings is not None:
        from models import registry

        check(
            current
            and registry.models_match(
                {"model_evidence": model_evidence},
                "drums",
                settings[1][0],
                cached=False,
            ),
            "Analysis settings changed. Retry.",
        )
    summary = {
        **({"model_evidence": model_evidence} if model_evidence else {}),
        "config": c,
        "sources": names,
        "frames": meta[drums[0]].frames,
        "sample_rate": sr,
        "candidates": len(rows) - len(hidden),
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
    data = json.dumps(summary, indent=2, ensure_ascii=False).encode()
    with (out / "summary.json").open("xb") as target:
        target.write(data)
    if preview_guards is not None:
        # The private comparison path also needs the planner's off-list
        # neighbours. The public CSV and summary keep their existing shape.
        preview_guards.update(protected)
        preview_guards.update(sample for _, sample in hidden)
    if isinstance(cache, _Measurements) and current:
        # Publish only after source revision validation and successful reports.
        if pending is not None:
            cache.fused = pending
        if cache.reuse_reports:
            cache.report = (
                (report_key, snapshot, data)
                if report_key is not None
                and snapshot is not None
                and len(snapshot) + len(data) + len(report_key[0]) <= _REPORT_LIMIT
                and not any(
                    v["status"] == "dsp_fallback" for v in model_evidence.values()
                )
                else None
            )
    if announce:
        _announce(summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    try:
        analyze(args.config, args.out)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as e:
        parser.error(str(e))
