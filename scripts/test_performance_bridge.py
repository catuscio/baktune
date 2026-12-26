"""Exercise the installed stdio contract with synthetic recordings and a private HOME."""

import csv
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import ClassVar
from unittest.mock import patch
from urllib.request import urlopen

import numpy as np
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from analyze import analyze as drum_analysis
from analyze import revision
from performance_analysis import analyze as note_analysis
from performance_bridge import Report
from studio import audio_io

RECORDING_TOOLS = {
    "inventory",
    "open_player",
    "current_project",
    "propose_sections",
    "suggest_song_note",
    "request_cancel",
    "screen_performance",
    "performance_events",
    "measure_window",
    "window_events",
    "preview_performance",
}


class HeaderReuse(unittest.IsolatedAsyncioTestCase):
    async def test_quiet_hat_stays_dry_during_automatic_snare_preview(self):
        from dataclasses import replace

        from core.fusion import fuse
        from mcp_server import bridge
        from track_index import identity

        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        source = root / "input"
        source.mkdir()
        rate = 48000
        snare = 47232
        hat = snare + round(0.061 * rate)
        rng = np.random.default_rng(233)
        pcm = rng.normal(0, 0.004, (2 * rate, 3))
        for position, channel in [(snare, 0), (rate, 2)]:
            pcm[position : position + 800, channel] += rng.uniform(
                -0.7, 0.7, 800
            ) * np.exp(-np.arange(800) / 280)
        for at, size, frequency, level in [
            (24000, 2400, 250, 0.84),
            (snare + round(0.058 * rate), 480, 14100, 0.070),
        ]:
            pcm[at : at + size, 1] += (
                level
                * np.sin(2 * np.pi * frequency * np.arange(size) / rate)
                * np.hanning(size)
            )
        ids = []
        for channel, role in enumerate(("snare", "hat", "backing")):
            path = source / f"{role}.wav"
            audio_io.write(path, pcm[:, channel], rate, subtype="FLOAT")
            ids.append(identity(path))
        args = {
            "instrument": "drums",
            "recordings": ids[:2],
            "roles": ["snare", "hat"],
            "reference": ids[2],
            "confirmed": True,
            "bpm": 120,
        }
        for mode in ("visible", "protected", "hidden"):

            def filtered(*args, mode=mode, **kwargs):
                result = []
                for tag, event in fuse(*args, **kwargs):
                    marker = event
                    if tag == "hat1" and mode != "visible":
                        marker = replace(
                            event,
                            confidence=0.55,
                            editable=False,
                            protected=mode == "protected",
                            guard_neighbors=mode == "hidden",
                        )
                    result.append((tag, marker))
                return result

            server = bridge(source, root / mode, session=root)
            with (
                self.subTest(mode=mode),
                patch("core.fusion.fuse", side_effect=filtered),
            ):
                screen = await server.call_tool("screen_performance", args)
                assert isinstance(screen, tuple)
                page = await server.call_tool(
                    "performance_events", {"id": screen[1]["id"], "first": 1, "last": 1}
                )
                assert isinstance(page, tuple)
                events = {
                    row[0]: dict(zip(page[1]["columns"], row, strict=True))
                    for row in page[1]["rows"]
                }
                self.assertEqual(events[snare]["suggested_samples"], 461)
                self.assertEqual(events[snare]["edit_basis"], "preview_needed")
                self.assertEqual(events[snare]["detection_basis"], "marker")
                self.assertEqual(hat in events, mode == "visible")
                if hat in events:
                    self.assertEqual(events[hat]["suggested_samples"], 0)
                response = await server.call_tool(
                    "preview_performance",
                    {
                        **args,
                        "first": 1,
                        "last": 1,
                        "bar": 1,
                        "beat": 3,
                        "sample": snare,
                    },
                )
                assert isinstance(response, tuple)
                self.assertEqual(response[1]["status"], "keep")
                self.assertEqual(response[1]["reason"], "quality_check")
                self.assertNotIn("url", response[1])

    async def test_window_model_excludes_pickup_at_a_tempo_change(self):
        from mcp_server import bridge
        from track_index import identity

        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        source = root / "input"
        source.mkdir()
        path = source / "song.wav"
        rate = 24000
        audio_io.write(path, np.zeros(10 * rate), rate, subtype="PCM_24")
        server = bridge(source, root / "reports", session=root)
        with (
            patch(
                "models.registry.signature",
                return_value=[("ensemble", "s"), ("ensemble", "f"), ("runtime", "r")],
            ),
            patch("models.registry.active", return_value={"ensemble": "digest"}),
            patch(
                "models.runtime.infer",
                return_value={"bpm": 90, "beats": [0.5], "downbeats": [0.5]},
            ),
        ):
            for instrument, role in (
                ("drums", "kick"),
                ("guitar", "guitar"),
                ("bass", "bass"),
            ):
                args = {
                    "instrument": instrument,
                    "roles": [role],
                    "bpm": 120,
                    "tempo_changes": ["1:120:4/4", "3:90:7/8"],
                    "recordings": [identity(path)],
                    "first": 3,
                    "last": 4,
                }
                result = await server.call_tool("measure_window", args)
                assert isinstance(result, tuple)
                evidence = result[1]["model_evidence"]["beats"]
                self.assertEqual(evidence["status"], "agree")
                self.assertEqual(evidence["start_sample"], 4 * rate)
                self.assertEqual(evidence["beats"], [round(4.5 * rate)])

    async def test_ordered_group_is_local_and_still_checks_revisions(self):
        from mcp.server.fastmcp.exceptions import ToolError

        import performance_bridge
        from mcp_server import bridge
        from track_index import identity

        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        source = root / "input"
        source.mkdir()
        paths = [source / f"{i}.wav" for i in range(2)]
        for path in paths:
            audio_io.write(path, np.zeros(24000), 24000, subtype="PCM_24")
        args = {
            "instrument": "drums",
            "bpm": 120,
            "recordings": [identity(p) for p in paths],
            "roles": ["kick", "snare"],
            "confirmed": True,
        }
        screen = "screen_performance"
        with patch.object(
            performance_bridge, "_headers", wraps=performance_bridge._headers
        ) as looked_up:
            one = bridge(source, root / "first", session=root)
            two = bridge(source, root / "second", session=root)
            first = await one.call_tool(screen, args)
            self.assertEqual(first, await one.call_tool(screen, args))
            await one.call_tool(screen, {**args, "bpm": 137})
            self.assertEqual(looked_up.call_count, 1)
            with self.assertRaisesRegex(ToolError, "Confirm simultaneous"):
                await one.call_tool(screen, {**args, "confirmed": False})
            await two.call_tool(screen, args)
            self.assertEqual(looked_up.call_count, 2)
            reverse = {**args, "recordings": list(reversed(args["recordings"]))}
            await one.call_tool(screen, reverse)
            await one.call_tool(screen, args)
            self.assertEqual(looked_up.call_count, 4)
            replacement = source / "replacement.wav"
            paths[0].rename(replacement)
            paths[0].symlink_to(replacement)
            with self.assertRaisesRegex(ToolError, "Source or report changed"):
                await one.call_tool(screen, args)
            self.assertEqual(looked_up.call_count, 4)


class WindowReads(unittest.TestCase):
    def test_event_cursor_resumes_verified_csv_and_handles_changed_queries(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        path = root / "hits.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(
                [
                    "sample",
                    "bar",
                    "beat",
                    "sub",
                    "source",
                    "vs_grid_ms",
                    "vs_backing_ms",
                    "flags",
                ]
            )
            for i in range(45):
                writer.writerow(
                    [i, i // 5 + 1, 2, "1e", "스네어", -i / 4, "", "fill,\n겹침"]
                )
        report = Report(path, {path: revision(path)}, "drums", 48000, None)
        pages = []
        visited = []
        original = csv.DictReader

        class Observed(original):
            def __next__(self):
                row = super().__next__()
                visited.append(int(row["sample"]))
                return row

        with patch("performance_bridge.csv.DictReader", Observed):
            first = report.page(2, 7, 0, 4)
            self.assertEqual(first["total"], 30)
            self.assertEqual(first["next"], 4)
            pages.extend(first["rows"])
            visited.clear()
            second = report.page(2, 7, 4, 7)
            self.assertEqual(visited, list(range(9, 16)))
            pages.extend(second["rows"])
            last = report.page(2, 7, second["next"], 32)
            self.assertIsNone(last["next"])
            pages.extend(last["rows"])
        self.assertEqual([r[0] for r in pages], list(range(5, 35)))
        self.assertEqual(pages[4][4:], ["스네어", -2.25, None, "fill,\n겹침"])
        self.assertEqual(report.page(2, 7, 0, 4), first)
        self.assertEqual(report.page(1, 3, 4, 1)["rows"][0][0], 4)
        self.assertEqual(report.page(1, 3, 2, 2)["next"], 4)
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "changed"):
            report.page(1, 3, 4, 1)

    def test_late_passage_seeks_instead_of_scanning_the_song(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        path, config = root / "one.wav", root / "request.json"
        rate = 24000
        audio_io.write(path, np.zeros(32 * rate), rate, subtype="PCM_24")
        reader = audio_io.reader
        reads = []

        @contextmanager
        def observed(source):
            with reader(source) as stream:
                original = stream.read

                def read(size=-1, **kwargs):
                    start = stream.tell()
                    data = original(size, **kwargs)
                    reads.append((start, start + len(data)))
                    return data

                with patch.object(stream, "read", side_effect=read):
                    yield stream

        window = (28 * rate, 30 * rate)
        with patch.object(audio_io, "reader", observed):
            for instrument in ("drums", "guitar", "bass"):
                reads.clear()
                role = "drum" if instrument == "drums" else instrument
                config.write_text(
                    json.dumps(
                        {
                            "instrument": instrument,
                            "tracks": {role: [path.name]},
                            "bpm": 120,
                            "downbeat_sec": 0,
                        }
                    )
                )
                if instrument == "drums":
                    drum_analysis(
                        config, root / instrument, window=window, announce=False
                    )
                else:
                    note_analysis(config, root / instrument, window=window)
                self.assertTrue(reads)
                self.assertTrue(all(27 * rate <= a < b <= 31 * rate for a, b in reads))


class Recording(unittest.IsolatedAsyncioTestCase):
    rate = 44100
    bars: ClassVar = {"first": 2, "last": 2}
    tempo: ClassVar = {
        "bpm": 120,
        "tempo_changes": ["1:120:4/4", "2:120:7/8"],
        "downbeat_frame": 2205,
    }

    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.folder = self.home / "원본"
        self.folder.mkdir()
        self.base = self.home / "Library/Application Support/BakTune"
        self.runtime = self.base / "runtime.test"
        source = Path(__file__).resolve().parents[1]
        shutil.copytree(
            source / "scripts",
            self.runtime / "scripts",
            ignore=shutil.ignore_patterns("__pycache__", "test_*.py"),
        )
        for name in ("SKILL.md", "references", "assets"):
            (self.runtime / name).symlink_to(source / name)
        (self.base / "active").write_text(str(self.runtime))
        # Only tool registration is tested. No app is installed or launched.
        (self.runtime / ".player.json").write_text("{}")

        r = self.rate
        tone = np.zeros(r * 6)
        t = np.arange(r // 6) / r
        for start in (2.038, 2.30, 2.55, 2.80, 3.05, 3.30, 3.55, 4.30):
            i = round(start * r)
            tone[i : i + len(t)] = 0.3 * np.sin(2 * np.pi * 220 * t) * np.exp(-24 * t)
        audio_io.write(
            self.folder / "01.wav",
            np.column_stack([tone, -tone * 0.7]),
            r,
            subtype="FLOAT",
        )
        audio_io.write(self.folder / "02.wav", -tone, r, subtype="PCM_24")
        audio_io.write(
            self.folder / "03.wav", np.roll(tone, -528)[: 3 * r], r, subtype="PCM_24"
        )
        audio_io.write(self.folder / "04.wav", tone, r, subtype="PCM_24")

    @asynccontextmanager
    async def connect(self, *, demo=False):
        (self.base / "folder.txt").write_text("" if demo else str(self.folder))
        params = StdioServerParameters(
            command=sys.executable,
            env={"HOME": str(self.home)},
            cwd=self.runtime,
            args=[
                "-EsB",
                "scripts/desktop_review.py" if demo else "scripts/mcp_server.py",
            ],
        )
        async with stdio_client(params) as streams, ClientSession(*streams) as client:
            await client.initialize()
            self.client = client
            if not demo:
                page = (await self.call("inventory", compact=True))["result"][0]
                self.ids = [row[0] for row in page["tracks"]]
            yield client

    async def call(self, tool, *, blocked=False, **args):
        response = await self.client.call_tool(tool, args)
        self.assertEqual(response.isError, blocked, str(response.content)[:256])
        result = response.structuredContent or {}
        self.assertNotIn(str(self.home), json.dumps(result))
        return result

    def job(self, key):
        (path,) = (self.base / "Reviews").glob(f"session-*/{key}")
        return path

    def options(self, instrument):
        roles = {
            "drums": ["kick", "kick"],
            "guitar": ["lead", "other"],
            "bass": ["bass", "other"],
        }
        return {
            **self.tempo,
            "instrument": instrument,
            "recordings": self.ids[:2],
            "confirmed": True,
            "roles": roles[instrument],
            "reference": self.ids[2],
        }

    async def test_recording_and_demo_are_disjoint_and_scope_expires(self):
        async with self.connect() as client:
            tools = (await client.list_tools()).tools
            self.assertEqual({tool.name for tool in tools}, RECORDING_TOOLS)
            self.assertNotIn(
                "strings(",
                str(await client.get_prompt("workflow", {"instrument": "guitar"})),
            )
            for name in (
                "song_export",
                "song_save",
                "approve",
                "screen_drums",
                "strings",
            ):
                await self.call(name, blocked=True)
            (self.base / "folder.txt").write_text("")
            await self.call("inventory", blocked=True)
        async with self.connect(demo=True) as client:
            self.assertEqual(
                {t.name for t in (await client.list_tools()).tools},
                {"demo_decisions", "open_player"},
            )

    async def test_shared_measurement_schema_and_absolute_frame_pages(self):
        async with self.connect():
            for instrument in ("drums", "guitar", "bass"):
                with self.subTest(instrument=instrument):
                    opts = self.options(instrument)
                    report = await self.call("screen_performance", **opts)
                    self.assertEqual(
                        await self.call("screen_performance", **opts), report
                    )
                    self.assertEqual(report["sources"]["reference1"], self.ids[2])
                    self.assertEqual(set(report["sources"].values()), set(self.ids[:3]))
                    self.assertTrue(report["polarity"])
                    whole = await self.call(
                        "performance_events", id=report["id"], **self.bars
                    )
                    window = await self.call(
                        "measure_window", limit=1, **self.bars, **opts
                    )
                    cached = await self.call(
                        "measure_window", limit=2, **self.bars, **opts
                    )
                    self.assertEqual(window["id"], cached["id"])
                    self.assertEqual(len(cached["rows"]), 2)
                    self.assertEqual(window["next"], 1)
                    more = await self.call(
                        "window_events", id=window["id"], offset=window["next"]
                    )
                    self.assertIsNone(more["next"])
                    self.assertEqual(window["columns"], whole["columns"])
                    rows = window["rows"] + more["rows"]
                    self.assertEqual(
                        [r[:6] for r in rows], [r[:6] for r in whole["rows"]]
                    )
                    self.assertTrue(all(r[1] == 2 and 1 <= r[2] <= 7 for r in rows))
                    self.assertEqual(rows[0][2:4], [1, "1"])
                    self.assertLess(
                        rows[0][5], 0
                    )  # An early downbeat survives the seek.
                    samples = [r[0] for r in rows]
                    starts = (2.038, 2.30, 2.55, 2.80, 3.05, 3.30, 3.55)
                    for sample in samples:
                        at = min(starts, key=lambda t: abs(t * self.rate - sample))
                        self.assertAlmostEqual(sample / self.rate, at, delta=0.005)
                    self.assertTrue(
                        any(
                            p != round(round(p / self.rate, 4) * self.rate)
                            for p in samples
                        )
                    )
                    self.assertAlmostEqual(rows[0][6], 12, delta=2.1)
                    self.assertIsNone(
                        rows[-1][6]
                    )  # Reference ended before the last event.
                    await self.call(
                        "performance_events", id=window["id"], blocked=True, **self.bars
                    )
                    await self.call("window_events", id=report["id"], blocked=True)

    async def test_changed_revision_rejects_whole_and_window_reports(self):
        async with self.connect():
            opts = self.options("drums")
            full = await self.call("screen_performance", **opts)
            regrid = await self.call(
                "screen_performance", **{**opts, "downbeat_frame": 0}
            )
            self.assertNotEqual(full["id"], regrid["id"])
            section = await self.call("measure_window", **opts, **self.bars)
            path = self.job(full["id"]) / "report/hits.csv"
            path.write_bytes(path.read_bytes())
            await self.call(
                "performance_events", id=full["id"], blocked=True, **self.bars
            )
            stale = full["id"]
            full = await self.call("screen_performance", **opts)
            self.assertNotEqual(full["id"], stale)
            await self.call("performance_events", id=stale, blocked=True, **self.bars)
            companion = self.folder / "02.wav"
            audio_io.write(
                companion, np.zeros(self.rate * 6), self.rate, subtype="PCM_24"
            )
            await self.call("window_events", id=section["id"], blocked=True)
            await self.call(
                "performance_events", id=full["id"], blocked=True, **self.bars
            )
            await self.call("screen_performance", blocked=True, **opts)
            fresh = (await self.call("inventory", compact=True))["result"][0]
            changed = fresh["tracks"][1][0]
            self.assertNotEqual(changed, self.ids[1])
            opts["recordings"][1] = changed
            updated = await self.call("screen_performance", **opts)
            self.assertIn("kick2 no clear attacks", updated["warnings"])
            ref = self.folder / "03.wav"
            ref.unlink()
            await self.call(
                "performance_events", id=updated["id"], blocked=True, **self.bars
            )

    async def test_only_confirmed_aligned_recordings_and_bounded_pages(self):
        async with self.connect():
            opts = self.options("bass")
            for invalid in (
                {"confirmed": False},
                {"recordings": []},
                {"roles": ["kick", "kick"]},
                {"recordings": self.ids[1:3], "reference": None},
                {"reference": self.ids[0]},
                {"style": "arpeggio"},
                {"downbeat_frame": -1},
                {"bpm": 110},
                {"recordings": ["../outside.wav", self.ids[1]]},
                {"recordings": [self.ids[0], self.ids[0]]},
            ):
                await self.call(
                    "screen_performance", blocked=True, **{**opts, **invalid}
                )
            for invalid in ({"limit": 129}, {"last": 80}, {"first": 0}, {"last": 1}):
                await self.call(
                    "measure_window", blocked=True, **{**opts, **self.bars, **invalid}
                )
            await self.call("window_events", blocked=True, id="../outside")

    async def test_an_ended_reference_cannot_supply_a_match(self):
        audio_io.write(
            self.folder / "03.wav",
            np.zeros(self.rate // 2),
            self.rate,
            subtype="PCM_16",
        )
        async with self.connect():
            for instrument in ("drums", "guitar", "bass"):
                opts = self.options(instrument)
                report = await self.call("measure_window", **self.bars, **opts)
                self.assertTrue(report["rows"])
                self.assertTrue(all(row[6] is None for row in report["rows"]))
            # A read-only 16-bit reference is not an editable capture.
            await self.call(
                "preview_performance",
                instrument="bass",
                recordings=self.ids[2:3],
                bpm=120,
                tempo_changes=["1:120:1/4"],
                first=1,
                last=1,
                bar=1,
                beat=1.5,
                ms=2,
                blocked=True,
            )

    async def test_automatic_preview_requires_verified_whole_song_sample(self):
        async with self.connect():
            opts = self.options("drums")
            report = await self.call("screen_performance", **opts)
            page = await self.call("performance_events", id=report["id"], **self.bars)
            events = [
                dict(zip(page["columns"], values, strict=True))
                for values in page["rows"]
            ]
            args = {**opts, **self.bars, "bar": 2, "beat": 3}
            keep = await self.call("preview_performance", sample=1, **args)
            self.assertEqual(keep, {"status": "keep", "reason": "no_safe_proposal"})
            event = next(e for e in events if e["beat"] == 3)
            self.assertTrue(event["suggested_samples"])
            auto = await self.call(
                "preview_performance", sample=event["sample"], **args
            )
            if "url" in auto:
                self.assertEqual(auto["quality"]["B"]["status"], "PASS")
                self.assertEqual(set(auto["labels"]), {"A", "B"})
            else:
                self.assertEqual(auto["reason"], "quality_check")
                self.assertNotEqual(auto["quality"]["B"]["status"], "PASS")

    async def test_disposable_preview_uses_shared_renderer_and_excludes_doubles(self):
        before = {p: revision(p) for p in self.folder.iterdir()}
        async with self.connect():
            for instrument in ("drums", "guitar", "bass"):
                opts = self.options(instrument)
                events = await self.call("measure_window", **self.bars, **opts)
                sample = next(r[0] for r in events["rows"] if r[2:4] == [3, "1"])
                args = {
                    **opts,
                    **self.bars,
                    "bar": 2,
                    "beat": 3,
                    "ms": -12,
                    "sample": sample,
                    "backing": {"Independent": self.ids[3]},
                }
                await self.call(
                    "preview_performance",
                    blocked=True,
                    **{**args, "sample": sample + 10000},
                )
                preview = await self.call("preview_performance", locale="ko-KR", **args)
                self.assertEqual(preview["labels"]["A"], "원본")
                self.assertEqual(preview["locale"], "ko")
                self.assertEqual(set(preview["labels"]), {"A", "B", "C"})
                self.assertEqual(
                    preview["quality"]["A"], {"status": "N/A", "warnings": []}
                )
                self.assertEqual(set(preview["quality"]["B"]), {"status", "warnings"})
                self.assertTrue(preview["url"].startswith("http://127.0.0.1:"))
                with urlopen(preview["url"], timeout=3) as response:
                    text = response.read().decode()
                    self.assertIn("const project=", text)
                plan = json.loads(
                    (self.job(preview["id"]) / "review/plan.json").read_bytes()
                )
                self.assertEqual(plan["instrument"], instrument)
                self.assertEqual(len(plan["sources"]), 2)
                self.assertEqual(len(plan["matrix"]), 3)
                self.assertEqual(
                    [part.get("reference", False) for part in plan["parts"]],
                    [True, False],
                )
                versions = plan["sections"]["1"]["versions"]
                self.assertEqual(versions["A"], [])
                self.assertEqual(versions["B"][0][1], round(-12 * self.rate / 1000))
                if instrument == "drums":
                    layer = self.job(preview["id"]) / "review/studio/01/data.js"
                    layer.write_text("changed")
                    with self.assertRaises(OSError):
                        urlopen(preview["url"], timeout=3)
            self.assertFalse((self.base / "DesktopLink").exists())
            (self.base / "folder.txt").write_text("")
            with self.assertRaises(OSError):
                urlopen(preview["url"], timeout=3)
        self.assertEqual(before, {p: revision(p) for p in self.folder.iterdir()})
        self.assertFalse(list((self.base / "Reviews").glob("session-*")))

    async def test_preview_expires_on_source_change(self):
        async with self.connect():
            result = await self.call(
                "preview_performance",
                instrument="guitar",
                bpm=120,
                recordings=self.ids[:1],
                first=2,
                last=2,
                bar=2,
                beat=2,
                ms=7,
            )
            (self.folder / "01.wav").unlink()
            with self.assertRaises(OSError):
                urlopen(result["url"], timeout=3)
