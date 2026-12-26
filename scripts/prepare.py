"""Build a review studio and a delivery plan from confirmed mic assignments."""

import argparse
import json
import re
import tempfile
from itertools import pairwise
from pathlib import Path

import numpy as np

from adaptive_joins import refine
from core.tracks import checked_groups, performance, playing_style
from delivery import (
    performance_hash,
    recording_info,
    render_performance,
    safe_names,
    sha,
)
from group_edits import _variant
from group_edits import sections as build_sections
from performance_analysis import window_evidence
from performance_quality import check_joins, compact
from platform_io import relative_path
from studio import StudioProject, audio_io, render, write_section
from timing_map import song_grid


def guard_attacks(report, edits, hits, rate, *, target=None):
    """Screen the chosen map without changing its ranking, audio or approval.

    A transient can start just outside a fade while its first cycles still
    fall inside it. Compare half-open source intervals on both fade arms.
    """
    if not edits or not len(hits) or "attack" in report["warnings"]:
        return report
    samples = np.asarray(hits, dtype=np.int64)
    starts = samples - round(rate * 0.002)
    ends = samples + round(rate * 0.012)
    # A valid target can share a translated, unfaded span with another
    # attack. Automatic previews may only move one physical action. Compare
    # source frames, allowing the same 8 ms arrival radius as join_risk.
    # Explicit manual comparisons retain their original listening workflow.
    if target is not None:
        others = samples[np.abs(samples - target) > round(rate * 0.008)]
        for (frame, delay, length, _), following in pairwise(edits):
            if delay and np.any(
                (others >= frame + length - delay) & (others < following[0] - delay)
            ):
                return {
                    **report,
                    "status": "REVIEW",
                    "warnings": sorted({*report["warnings"], "spacing"}),
                }
    previous = 0
    for frame, delay, length, _ in edits:
        for edge in (frame - previous, frame - delay):
            if np.any((starts < edge + length) & (ends > edge)):
                return {
                    **report,
                    "status": "REVIEW",
                    "warnings": sorted([*report["warnings"], "attack"]),
                }
        previous = delay
    return report


def planned_sections(items, bpm, rate, frames, locale, grid=None):
    """Only a measured start identifies the attack to protect during placement."""
    result = build_sections(items, bpm, rate, frames, locale, grid)
    for request, row in zip(items, result.values(), strict=True):
        variants = request.get("variants") or []
        measured = [
            k
            for k in row.get("intents", {})
            if "sample" in request
            or (variants and "sample" in variants[ord(k) - ord("B")])
        ]
        if measured:
            row["placeJoins"] = measured
    return result


def _smaller_move(x, rate, hits, instrument, intent, groups, tempo, start):
    """Try a gentler correction only for an unapproved, automatic preview."""
    source = intent["source"]
    full = intent["destination"] - source
    tried = {0, full}
    for scale in (0.60, 0.35):
        shift = round(full * scale)
        if shift in tried:
            continue
        tried.add(shift)
        edits, label, expected = _variant(
            {"ms": shift * 1000 / rate}, source, start, start + len(x), rate
        )
        chosen, audio, report = refine(
            x,
            edits,
            rate,
            hits,
            instrument,
            source - start,
            groups=groups,
            tempo=tempo,
            start=start,
            with_audio=True,
        )
        if report["intent"] != expected:
            raise ValueError("Timing move differs from the proposal")
        checked = guard_attacks(report, chosen, hits, rate, target=source - start)
        if checked["status"] == "PASS":
            return chosen, audio, checked, label
    return None


def prepare(
    config,
    dest,
    *,
    synthetic=False,
    source_digest=None,
    quality_out=None,
    automatic=False,
    preview_guards=(),
):
    # Desktop may supply a process-local verifier. CLI input cannot set it.
    digest = source_digest or sha
    config, dest = Path(config), Path(dest)
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    cfg = json.loads(config.read_text(encoding="utf8"))
    if (
        cfg.get("aligned") is not True
        or not cfg.get("project")
        or cfg.get("beats", 4) != 4
    ):
        raise ValueError("Confirm alignment, a unique project ID and fixed 4/4")
    bpm = cfg["bpm"]
    if not 0 < bpm <= 400:
        raise ValueError("Invalid BPM")
    instrument = performance(cfg)
    style = playing_style(cfg)
    sources = cfg["sources"]
    safe_names([row["name"] for row in sources])
    all_rows = sources + cfg.get("parts", [])
    paths = [(config.parent / row["file"]).resolve(strict=True) for row in all_rows]
    if len({(p.stat().st_dev, p.stat().st_ino) for p in paths}) != len(paths):
        raise ValueError("Duplicate input")
    anchor = recording_info(paths[0])
    fingerprint = performance_hash(paths[: len(sources)])
    rate, frames = anchor.samplerate, anchor.frames
    channels = 0
    grid = song_grid(cfg, rate, frames) if "tempoChanges" in cfg else None
    if grid:
        cfg.update(grid.fields)
        bpm = cfg["bpm"]
    for i, (path, row) in enumerate(zip(paths, all_rows, strict=True)):
        if i < len(sources):
            m = recording_info(path)
            channels += m.channels
        else:
            m = audio_io.info(path)
        if (
            m.samplerate != rate
            or m.channels not in (1, 2)
            or not m.frames
            or (i < len(sources) and m.frames != frames)
        ):
            raise ValueError("Unaligned tracks")
        h = digest(path)
        if row.get("sha256", h) != h:
            raise ValueError("Input digest changed")
        row.update(file=relative_path(path, dest.resolve()), sha256=h)
    checked_groups(cfg.get("groups", {}), channels)
    matrix = np.asarray(cfg["matrix"], dtype=float)
    if (
        matrix.shape not in ((channels, 1), (channels, 2))
        or not np.isfinite(matrix).all()
        or not np.all(matrix.any(axis=1))
    ):
        raise ValueError("Expected one nonzero row per input channel")
    parts = cfg.get("parts", [])
    roles = {f"part{i}": p.get("role", "part") for i, p in enumerate(parts)}
    if set(roles.values()) - {"part", "click", "vocal"}:
        raise ValueError("Unknown backing role")
    project = StudioProject(
        song=cfg["song"],
        instrument=instrument,
        bpm=bpm,
        beats=4,
        locale=cfg.get("locale", "en"),
        storage=cfg["project"],
        titles={},
        ranges=[],
        hashes={},
        roles=roles,
        synthetic=synthetic,
    )
    sections = cfg["sections"]
    if isinstance(sections, list):
        if cfg.get("downbeatFrame", 0) and not grid:
            grid = song_grid(cfg, rate, frames)
        sections = planned_sections(
            sections, bpm, rate, frames, project["locale"], grid
        )
        cfg["sections"] = sections
    if not sections or set(sections) != {str(i + 1) for i in range(len(sections))}:
        raise ValueError("Use consecutive section numbers starting at 1")
    bar = 240 * rate / bpm
    summaries = {}
    origin = cfg.get("downbeatFrame", 0)
    if type(origin) is not int:
        raise ValueError("Expected an integer downbeatFrame")
    dest.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".review-") as tmp:
        root = Path(tmp)
        studio = root / "studio"
        for idx in range(1, len(sections) + 1):
            i = str(idx)
            row = sections[i]
            start, end = row["start"], row["end"]
            if (
                type(start) is not int
                or type(end) is not int
                or not 0 <= start < end <= frames
            ):
                raise ValueError("Invalid sample range")
            markers = []
            if grid:
                first, last, markers = grid.window(start, end)
            else:
                first = 1 + round((start - origin) / bar)
                last = 1 + int(np.floor((end - origin - 1) / bar))
                if start - origin != round((first - 1) * bar):
                    raise ValueError("Start each listening window on a bar")
            lo, hi = row.get("bars", [first, last])
            if not first <= lo <= hi <= last:
                raise ValueError("Review bars outside audio")
            project["ranges"].append(f"{lo}–{hi}" if hi != lo else str(lo))
            project["titles"][i] = row.get("title", "")
            x = audio_io.read_group(
                paths[: len(sources)], start=start, stop=end, channels=channels
            )
            backing = []
            reference = label = None
            for k, part in enumerate(parts):
                # Only monitoring layers can end at different times. Never pad
                # a linked capture or count padded silence as reference evidence.
                with audio_io.reader(paths[len(sources) + k]) as stream:
                    stream.seek(min(start, stream.frames))
                    pcm = stream.read(end - start, always_2d=True)
                if part.get("reference"):
                    if label is not None:
                        raise ValueError("Choose one timing reference")
                    reference, label = pcm, part["label"]
                if len(pcm) < end - start:
                    pcm = np.pad(pcm, ((0, end - start - len(pcm)), (0, 0)))
                backing.append(
                    (
                        f"part{k}",
                        part["label"],
                        pcm,
                        6 if roles[f"part{k}"] == "vocal" else 0,
                    )
                )
            options = row["versions"]
            if not {"A", "B"} <= options.keys() or options["A"]:
                raise ValueError("Provide unedited A and at least B")
            layers = []
            hashes = {}
            cuts = {}
            # One performance, one set of landmarks. Linked captures never
            # count as additional notes and the backing is only a reference.
            show_events = not cfg.get("timing", {}).get("rows")
            measurements = {}
            evidence, events = window_evidence(
                x if instrument == "drums" else x[:, : anchor.channels],
                rate,
                bpm,
                instrument,
                style,
                grid=grid,
                start=start,
                reference=reference,
                label=label,
            )
            hits = np.array(evidence["candidates"], dtype=int)
            if automatic and preview_guards:
                # A quiet hit may only be visible to the whole-song detector
                # on its own microphone. Keep both sets for all placement,
                # validation and smaller-move attempts. Never alter the cues.
                extra = np.fromiter(
                    (p - start for p in preview_guards if start <= p < end),
                    dtype=np.int64,
                )
                hits = np.union1d(hits, extra)
            if show_events:
                measurements = {
                    "evidence": evidence,
                    "lanes": [
                        {
                            "key": f"part{k}",
                            "visible": bool(p.get("reference"))
                            or (label is None and k < 3),
                        }
                        for k, p in enumerate(parts)
                    ],
                    "localRows": [
                        [
                            *event,
                            *(delta if p.get("reference") else None for p in parts),
                        ]
                        for *event, delta in events
                    ],
                }
            quality = {}

            def local_bpm(frame, start=start):
                return (
                    float(grid.measure(grid.locate(start + frame))[-1]) if grid else bpm
                )

            alternatives = {}
            # Consume this request once. Replaying a stored plan must retain
            # exactly the maps that the musician heard, including explicit maps.
            place = row.pop("placeJoins", [])
            for key in options:
                edits = options[key]
                if not re.fullmatch("[A-Z]", key) or any(
                    len(e) != 4 or any(type(t) is not int for t in e[:3]) for e in edits
                ):
                    raise ValueError("Check version ID and edit samples")
                intent = row.get("intents", {}).get(key)
                groups = cfg.get("groups", {})
                tempo = local_bpm if grid else bpm
                if key in place and intent:
                    edits, z, quality[key] = refine(
                        x,
                        edits,
                        rate,
                        hits,
                        instrument,
                        intent["source"] - start,
                        groups=groups,
                        tempo=tempo,
                        start=start,
                        with_audio=True,
                    )
                    if quality[key]["intent"] != intent:
                        raise ValueError("Timing move differs from the proposal")
                    options[key] = edits
                else:
                    z = render_performance(x, edits)
                    quality[key] = check_joins(
                        x,
                        z,
                        edits,
                        rate,
                        tempo,
                        hits,
                        groups,
                        instrument,
                        start=start,
                        intent=intent,
                    )
                quality[key] = guard_attacks(
                    quality[key],
                    edits,
                    hits,
                    rate,
                    target=intent["source"] - start if automatic and intent else None,
                )
                if (
                    automatic
                    and key in place
                    and intent
                    and quality[key]["status"] != "PASS"
                ):
                    fallback = _smaller_move(
                        x, rate, hits, instrument, intent, groups, tempo, start
                    )
                    if fallback is not None:
                        edits, z, quality[key], row["labels"][key] = fallback
                        options[key] = edits
                        row["intents"][key] = quality[key]["intent"]
                hashes[key] = fingerprint(z)
                cuts[key] = [
                    [j / rate, size / rate, d * 1000 / rate, curve]
                    for j, d, size, curve in edits
                ]
                if edits:
                    check = quality[key]
                    alternatives[key] = {
                        "cuts": cuts[key],
                        "review": check["status"] in ("REVIEW", "UNKNOWN"),
                        "warnings": check["warnings"],
                    }
                layers.append((key, row.get("labels", {}).get(key, key), z @ matrix))
                del z
            del x
            info = {
                "sourceStart": start,
                "dryHashes": hashes,
                "first": first,
                "lo": lo,
                "hi": hi,
                "title": project["titles"][i],
                "desc": row.get("desc", ""),
                "originSec": start / rate,
                "localCuts": cuts["B"],
                "alternatives": alternatives,
                "quality": quality,
                **measurements,
            }
            if quality_out is not None:
                summaries[i] = {key: compact(report) for key, report in quality.items()}
            if markers:
                info["beatMap"] = markers
            for field in ("cues", "loopWindow", "active"):
                if field in row:
                    info[field] = row[field]
            project["hashes"][i] = write_section(
                studio, idx, rate, info, layers, backing
            )
            del layers, backing
        (studio / "index.html").write_text(
            render(project, cfg.get("timing")), encoding="utf8"
        )
        cfg["studio"] = "studio"
        (root / "plan.json").write_text(json.dumps(cfg, indent=2, allow_nan=False))
        if any(digest(p) != r["sha256"] for p, r in zip(paths, all_rows, strict=True)):
            raise ValueError("Source changed while preparing")
        dest.mkdir()
        (root / "plan.json").rename(dest / "plan.json")
        studio.rename(dest / "studio")
    if quality_out is not None:
        quality_out.update(summaries)
    return cfg


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("config", type=Path)
    cli.add_argument("destination", type=Path)
    args = cli.parse_args()
    prepare(args.config, args.destination)
    print(args.destination / "studio" / "index.html")
