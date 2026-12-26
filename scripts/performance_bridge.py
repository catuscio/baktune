"""One recording contract for local measurements and disposable listening links."""

import csv
import json
from array import array
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import StrictBool, StrictInt

import performance_analysis
from analyze import analyze, attack_cache, revision
from core.tracks import (
    MICS,
    REFERENCES,
    TARGETS,
    channel_groups,
    monitor_matrix,
    playing_style,
)
from models import registry
from prepare import prepare
from session_guidance import next_step
from studio import audio_io
from tempo_estimate import attach_beats
from timing_map import song_grid
from track_index import identity

Instrument = Literal["drums", "guitar", "bass"]
type Snapshot = dict[Path, tuple]


def _verify(stamps: Snapshot):
    for path, stamp in stamps.items():
        if path.resolve() != path or not path.is_file() or revision(path) != stamp:
            raise ValueError(
                "Source or report changed. Refresh inventory and measure again."
            )


@dataclass
class Performance:
    settings: dict
    tracks: list[dict]
    parts: list[dict]
    stamps: Snapshot
    rate: int
    frames: int

    def span(self, first, last):
        if not 1 <= first <= last <= 10000:
            raise ValueError("Choose ordered bars from 1 to 10000")
        grid = song_grid(self.settings, self.rate, self.frames)
        if grid:
            start, end = grid.sample(first), grid.sample(last + 1)
            beat = grid.measure(max(1, first - 1))[1]
        else:
            unit = self.rate * 240 / self.settings["bpm"]
            start, end = round((first - 1) * unit), round(last * unit)
            beat = unit / 4
        if end > self.frames or end - start > self.rate * 20:
            raise ValueError("Choose up to 20 seconds within the recording")
        # Include pickups whose nearest subdivision is the first downbeat.
        # The event page filters by musical bar, not a hard cut at beat one.
        return max(0, start - int(beat / 8)), end

    def groups(self):
        instrument = self.settings["instrument"]
        groups = {}
        for track in self.tracks:
            role = track["role"]
            if instrument != "drums":
                role = instrument
            elif role not in MICS:
                role = "drum"
            groups.setdefault(role, []).append(track["file"])
        for part in self.parts:
            if part.get("reference"):
                groups["backing" if instrument == "drums" else "reference"] = [
                    part["file"]
                ]
        return groups


def _headers(index, names):
    """Resolve ordered, revision-bound IDs before opening any audio."""
    paths = tuple(index.root / rel for rel in index.check(names))
    stamps = {path: revision(path) for path in paths}
    for key, path in zip(names, paths, strict=True):
        if identity(path) != key:
            raise ValueError("Track changed. Refresh inventory.")
    return paths, stamps, tuple(audio_io.info(path) for path in paths)


def _performance(
    index,
    instrument,
    bpm,
    recordings,
    roles,
    reference,
    confirmed,
    style,
    tempo_changes,
    downbeat_frame,
    backing=None,
    *,
    headers=_headers,
):
    if not recordings or (len(recordings) > 1 and confirmed is not True):
        raise ValueError(
            "Choose one performance. Confirm simultaneous captures before linking."
        )
    if roles is None:
        roles = ["drum" if instrument == "drums" else instrument] * len(recordings)
    if len(roles) != len(recordings) or set(roles) - TARGETS[instrument]:
        raise ValueError("Provide one valid role per recording, in order")
    if not 20 <= bpm <= 400 or (instrument == "drums" and style is not None):
        raise ValueError("Check the quarter-note tempo and playing style")
    settings = {
        "instrument": instrument,
        "bpm": bpm,
        "downbeatFrame": downbeat_frame,
    }
    if tempo_changes is not None:
        settings["tempoChanges"] = tempo_changes
    if instrument != "drums":
        settings["style"] = playing_style({**settings, "style": style})
    backing = backing or {}
    if any(not label.strip() or len(label) > 80 for label in backing):
        raise ValueError("Use short backing labels")
    labels = {key: label for label, key in backing.items()}
    names = [
        *recordings,
        *([reference] if reference is not None else []),
        *backing.values(),
    ]
    if any(not name.startswith("@") or name.lower().endswith(".wav") for name in names):
        raise ValueError("Use @IDs from inventory(compact=true)")
    paths, stamps, metadata = headers(index, tuple(names))
    tracks = []
    parts = []
    anchor = metadata[0]
    rate, frames = anchor.samplerate, anchor.frames
    if not 22050 <= rate <= 384000 or not frames:
        raise ValueError("Check sample rate and recording length")
    for i, (key, path, info) in enumerate(zip(names, paths, metadata, strict=True)):
        target = i < len(recordings)
        if (
            not info.frames
            or info.channels not in (1, 2)
            or info.samplerate != rate
            or (target and info.frames != frames)
        ):
            raise ValueError(
                "Use mono or stereo at one rate. Linked recordings must end together."
            )
        if target:
            tracks.append(
                {"file": str(path), "role": roles[i], "channels": info.channels}
            )
        elif key == reference:
            parts.append({"file": str(path), "label": path.name, "reference": True})
        else:
            parts.append({"file": str(path), "label": labels[key]})
    grid = song_grid(settings, rate, frames)
    if grid:
        if grid.fields["bpm"] != bpm:
            raise ValueError("Match bpm to the first tempo change")
        settings.update(grid.fields)
    # Even when the headers are cached, resolve every path and check its
    # revision before using the take for analysis, playback or a cache hit.
    _verify(stamps)
    return Performance(settings, tracks, parts, stamps, rate, frames)


@dataclass(frozen=True)
class _PageCursor:
    bars: tuple[int, int]
    offset: int
    position: int
    total: int


@dataclass
class Report:
    path: Path
    stamps: Snapshot
    instrument: str
    rate: int
    bars: tuple[int, int] | None
    supported: set[int] | None = None
    guards: array = field(default_factory=lambda: array("q"), repr=False)
    _cursor: _PageCursor | None = field(
        default=None, init=False, repr=False, compare=False
    )

    def preview(self, sample: int, bar: int, end: int):
        """Carry the screen's physical neighbours into automatic previews."""
        _verify(self.stamps)
        # A requested first beat can borrow the preceding bar. Include all
        # samples within the maximum playback window, regardless of bar labels.
        start = max(0, end - 20 * self.rate)
        guards = {p for p in self.guards if start <= p < end}
        shifts = set()
        with self.path.open(encoding="utf-8-sig", newline="") as stream:
            for event in csv.DictReader(stream):
                frame = int(event["sample"])
                if start <= frame < end:
                    guards.add(frame)
                    if frame == sample and int(event["bar"]) == bar:
                        shifts.add(int(event["suggested_samples"]))
        _verify(self.stamps)
        return (shifts.pop() if len(shifts) == 1 else 0), guards

    def page(self, first: int, last: int, offset: int, limit: int):
        if not (1 <= first <= last and offset >= 0 and 1 <= limit <= 128):
            raise ValueError("Choose ordered bars, offset >= 0 and limit 1–128")
        _verify(self.stamps)
        names = [
            "sample",
            "bar",
            "beat",
            "sub",
            "source",
            "vs_grid_ms",
            "vs_reference_ms",
            "flags",
        ]
        extra = (
            [] if self.instrument == "drums" else ["hold_ms", "gap_ms", "attack_db_rel"]
        )
        ref = "vs_backing_ms" if self.instrument == "drums" else "vs_reference_ms"
        from core.quantize import PROPOSAL_FIELDS, proposal

        rows = []
        count = 0
        cursor = self._cursor
        if cursor and (cursor.bars != (first, last) or cursor.offset != offset):
            cursor = None
        position = None
        with self.path.open(encoding="utf-8-sig", newline="") as stream:
            # readline keeps text-mode tell/seek available even for quoted,
            # multiline CSV fields. Retain one position, never the events.
            reader = csv.DictReader(iter(stream.readline, ""))
            extended = "suggested_samples" in (reader.fieldnames or [])
            if cursor and reader.fieldnames:
                stream.seek(cursor.position)
                count = offset
            for event in reader:
                bar = int(event["bar"])
                if not first <= bar <= last:
                    continue
                if offset <= count < offset + limit:
                    rows.append(
                        [
                            int(event["sample"]),
                            bar,
                            int(event["beat"]),
                            event["sub"],
                            event["source"],
                            float(event["vs_grid_ms"]),
                            float(event[ref]) if event.get(ref) else None,
                            event["flags"],
                            *(float(event[k]) if event[k] else None for k in extra),
                            *(proposal(event).values() if extended else ()),
                            *(
                                (int(event["sample"]) in self.supported,)
                                if self.supported is not None
                                else ()
                            ),
                        ]
                    )
                count += 1
                if count == offset + limit:
                    position = stream.tell()
                    if cursor:
                        break
        _verify(self.stamps)
        total = cursor.total if cursor else count
        end = offset + len(rows)
        self._cursor = (
            _PageCursor((first, last), end, position, total)
            if position is not None and end < total
            else None
        )
        return {
            "sample_rate": self.rate,
            "columns": names
            + extra
            + (list(PROPOSAL_FIELDS) if extended else [])
            + (["model_supported"] if self.supported is not None else []),
            "rows": rows,
            "total": total,
            "next": end if end < total else None,
        }


def register_performance(server, index, fresh, languages, host, *, guided=False):
    reports: dict[str, Report] = {}
    recent: dict[tuple, dict] = {}
    # This bridge already validates and reuses entire reports below.
    cache = attack_cache(reuse_reports=False)
    # Never reuse headers across connections. Retain only one ordered group,
    # without audio, open handles, role assignments or timing decisions.
    headers = lru_cache(maxsize=1)(_headers)

    def screen(take, bars=None):
        window = take.span(*bars) if bars else None
        first_bar = bars[0] if bars else None
        config = {**take.settings, "downbeat_sec": 0, "tracks": take.groups()}
        # Reuse only this connection's exact files, roles, style and grid.
        # Whole-song and bounded detectors may have different local thresholds.
        signature = registry.snapshot()
        key = (json.dumps(config), tuple(take.stamps.values()), bars, signature)
        if prior := recent.get(key):
            try:
                _verify(reports[prior["id"]].stamps)
            except (OSError, ValueError):
                # A fresh request can recover. A stale ID must keep failing.
                del recent[key]
                del reports[prior["id"]]
            else:
                if signature != registry.snapshot():
                    raise ValueError("Analysis settings changed. Retry.")
                return prior
        job = fresh()
        cfg = job / "config.json"
        cfg.write_text(json.dumps(config))
        out = job / "report"
        instrument = take.settings["instrument"]
        guards: set[int] = set()
        if instrument == "drums":
            analyze(
                cfg,
                out,
                cache=cache,
                window=window,
                announce=False,
                preview_guards=guards if bars is None else None,
            )
        else:
            performance_analysis.analyze(cfg, out, window=window, first_bar=first_bar)
        hits, summary = out / "hits.csv", out / "summary.json"
        stamps = {**take.stamps, hits: revision(hits), summary: revision(summary)}
        _verify(stamps)
        result = json.loads(summary.read_bytes())
        if instrument == "drums":
            attach_beats(
                result,
                Path(take.tracks[0]["file"]),
                take.settings["bpm"],
                window,
                first_bar=first_bar,
            )
        keys = {str(path): identity(path) for path in take.stamps}
        sources = {
            "reference1" if tag == "backing1" else tag: keys[path]
            for tag, path in result["sources"].items()
        }
        if bars:
            result["listen_bars"] = [
                pair for pair in result["listen_bars"] if bars[0] <= pair[0] <= bars[1]
            ]
        suggestions = {}
        if guided and not bars:
            from projects import ranked_hits

            ranked, count = ranked_hits(out, instrument != "drums", result, "backing")
            cues = ranked[: min(count, 5)]
            if instrument == "drums":
                # The explicit setup only passes one reference to the detector.
                # Use the same number/null convention as the event pages.
                for cue in cues:
                    value = cue.get("backing")
                    cue["reference_ms"] = float(value) if value else None
                    for role in REFERENCES:
                        cue.pop(role, None)
            suggestions = {
                "bars_with_starts": count,
                "where_to_listen": cues,
                "next_step": next_step(ranked),
            }
        _verify(stamps)
        supported = (
            set(result["model_supported"]) if "model_supported" in result else None
        )
        evidence = result.get("model_evidence", {})
        stable = signature == registry.snapshot()
        if (not stable and evidence) or not registry.models_match(
            result, instrument, signature[0], cached=False
        ):
            raise ValueError("Analysis settings changed. Retry.")
        reports[job.name] = Report(
            hits, stamps, instrument, take.rate, bars, supported, array("q", guards)
        )
        response = {
            **({"model_evidence": evidence} if evidence else {}),
            **suggestions,
            "id": job.name,
            "instrument": instrument,
            "sample_rate": take.rate,
            "frames": take.frames,
            "sources": sources,
            "candidates": result["candidates"],
            "polarity_columns": result["polarity_columns"],
            **{k: result[k][:16] for k in ("listen_bars", "polarity", "warnings")},
            "truncated": {
                k: len(result[k])
                for k in ("listen_bars", "polarity", "warnings")
                if len(result[k]) > 16
            },
        }
        if stable and all(
            item["status"] != "dsp_fallback" for item in evidence.values()
        ):
            recent[key] = response
        return response

    @server.tool()
    def screen_performance(
        instrument: Instrument,
        bpm: float,
        recordings: list[str],
        roles: list[str] | None = None,
        reference: str | None = None,
        confirmed: StrictBool = False,
        style: str | None = None,
        tempo_changes: list[str] | None = None,
        downbeat_frame: StrictInt = 0,
    ) -> dict[str, Any]:
        """Screen the whole song without a shared project. Ordered @IDs, main first. Multiple captures require confirmed=true for one performance. Optional roles in order, separate reference @ID, guitar/bass style and tempo_changes like ["1:120:4/4","3:90:7/8"]. In where_to_listen, ms is grid offset, reference_ms is the matched reference, local_ms compares the recent same-source median. Offer closer analysis or comparison before edits."""
        return screen(
            _performance(
                index,
                instrument,
                bpm,
                recordings,
                roles,
                reference,
                confirmed,
                style,
                tempo_changes,
                downbeat_frame,
                headers=headers,
            )
        )

    @server.tool()
    def performance_events(
        id: str,
        first: StrictInt,
        last: StrictInt,
        offset: StrictInt = 0,
        limit: StrictInt = 24,
    ) -> dict[str, Any]:
        """Read bars of a screen_performance ID. Absolute samples, target minus grid/reference in ms. Positive suggested_samples means later for all linked captures. Zero means keep. matched_sample is a separate monotone match. Never auto-approve. Null is unknown. Use next as offset. Identify sampled bars. Compare like hits and avoid repeating a grid caveat in follow-ups."""
        report = reports.get(id)
        if report is None or report.bars is not None:
            raise ValueError("Use a screen_performance ID from this connection")
        return report.page(first, last, offset, limit)

    @server.tool()
    def measure_window(
        instrument: Instrument,
        bpm: float,
        recordings: list[str],
        first: StrictInt,
        last: StrictInt,
        roles: list[str] | None = None,
        reference: str | None = None,
        confirmed: StrictBool = False,
        style: str | None = None,
        tempo_changes: list[str] | None = None,
        downbeat_frame: StrictInt = 0,
        limit: StrictInt = 24,
    ) -> dict[str, Any]:
        """Measure up to 20s with screen_performance inputs. First page uses absolute samples, target minus grid/reference in ms. Null is unknown."""
        if not 1 <= limit <= 128:
            raise ValueError("Use limit 1–128")
        take = _performance(
            index,
            instrument,
            bpm,
            recordings,
            roles,
            reference,
            confirmed,
            style,
            tempo_changes,
            downbeat_frame,
            headers=headers,
        )
        result = screen(take, (first, last))
        page = reports[result["id"]].page(first, last, 0, limit)
        return {
            **result,
            **page,
            "candidates": page["total"],
            **({"next_step": next_step(page["total"])} if guided else {}),
        }

    @server.tool()
    def window_events(
        id: str, offset: StrictInt = 0, limit: StrictInt = 24
    ) -> dict[str, Any]:
        """Read more measure_window events. Pass next as offset. No reanalysis."""
        report = reports.get(id)
        if report is None or report.bars is None:
            raise ValueError("Use a measure_window ID from this connection")
        return report.page(*report.bars, offset, limit)

    @server.tool()
    def preview_performance(
        instrument: Instrument,
        bpm: float,
        recordings: list[str],
        first: StrictInt,
        last: StrictInt,
        bar: StrictInt,
        beat: float,
        ms: float | None = None,
        sample: StrictInt | None = None,
        roles: list[str] | None = None,
        reference: str | None = None,
        confirmed: StrictBool = False,
        style: str | None = None,
        tempo_changes: list[str] | None = None,
        downbeat_frame: StrictInt = 0,
        backing: dict[str, str] | None = None,
        locale: str | None = None,
    ) -> dict[str, Any]:
        """Temporary local comparison, up to 20s. Use screen_performance inputs and a signed ms move. Omit ms and supply a whole-song sample for an automatic proposal. Only returns a listening URL if the move passes independent quality checks. Explicit ms keeps manual comparisons. Backing label to separate @ID. No project approvals or export."""
        take = _performance(
            index,
            instrument,
            bpm,
            recordings,
            roles,
            reference,
            confirmed,
            style,
            tempo_changes,
            downbeat_frame,
            backing,
            headers=headers,
        )
        _, end = take.span(first, last)
        if not first <= bar <= last:
            raise ValueError("Choose a bar in the window")
        automatic = ms is None
        guards = set()
        if automatic:
            if sample is None:
                raise ValueError("Choose an absolute sample or a signed ms move")
            report = reports[screen(take)["id"]]
            shift, guards = report.preview(sample, bar, end)
            if not shift:
                return {"status": "keep", "reason": "no_safe_proposal"}
            ms = shift * 1000 / take.rate
        current = languages(locale)
        labels = {"drums": "드럼", "guitar": "기타", "bass": "베이스"}
        job = fresh()
        row = {"first": first, "last": last, "bar": bar, "beat": beat, "ms": ms}
        if automatic:
            row["variants"] = [{"ms": ms}]
        if sample is not None:
            row["sample"] = sample
        cfg = {
            **take.settings,
            "song": "박튠 " + labels[instrument]
            if current["locale"] == "ko"
            else "BakTune " + instrument.title(),
            "aligned": True,
            "project": job.name,
            "locale": current["locale"],
            "sources": [
                {"file": track["file"], "name": f"Capture {i:02}.wav"}
                for i, track in enumerate(take.tracks, 1)
            ],
            "matrix": monitor_matrix([t["channels"] for t in take.tracks]),
            "groups": channel_groups(take.tracks, instrument),
            "parts": take.parts,
            "sections": [row],
        }
        path = job / "config.json"
        path.write_text(json.dumps(cfg))
        quality = {}
        plan = prepare(
            path,
            job / "review",
            quality_out=quality,
            automatic=automatic,
            preview_guards=guards,
        )
        if automatic and quality["1"]["B"]["status"] != "PASS":
            _verify(take.stamps)
            return {
                "status": "keep",
                "reason": "quality_check",
                "quality": quality["1"],
            }
        studio = job / "review/studio"
        stamps = {
            **take.stamps,
            studio / "index.html": revision(studio / "index.html"),
            studio / "01/data.js": revision(studio / "01/data.js"),
        }
        _verify(stamps)
        return {
            "id": job.name,
            "instrument": instrument,
            "url": host(studio, verify=lambda: _verify(stamps)),
            **(
                {"applied_samples": plan["sections"]["1"]["versions"]["B"][0][1]}
                if automatic
                else {}
            ),
            "labels": plan["sections"]["1"]["labels"],
            "quality": quality["1"],
            **current,
        }
