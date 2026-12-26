"""Native selection authority, role suggestions, and live proposal fences."""

import hashlib
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from typing import get_args
from unittest.mock import patch

import numpy as np
from mcp.server.fastmcp.exceptions import ToolError

import agent_player
import agent_session
import desktop_worker
import projects
from agent_session import Conversation
from connection import active, installation
from live_review import envelope, validate_reply
from mcp_server import bridge
from models import registry
from project_link import exchange
from session_guidance import GuideTopic
from session_setup import fingerprint, proposal
from studio import audio_io
from tempo_estimate import Estimate


class ConversationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = root
        self.home = root / "support"
        self.home.mkdir()
        self.song = root / "song"
        self.song.mkdir()
        runtime = self.home / "runtime.test"
        runtime.mkdir()
        (self.home / "active").write_text(str(runtime))
        self.enterContext(patch.object(agent_session, "RUNTIME", runtime))
        self.enterContext(patch.object(projects, "APP", self.home))
        self.enterContext(patch.object(projects, "DEFAULT_CACHE", root / "cache"))
        self.dialog = self.enterContext(
            patch.object(agent_session, "choose_native", return_value=self.song)
        )
        self.catalog = bridge(root, self.home / "out", session=self.home)
        self.server = Conversation(self.home, self.catalog)
        self.addCleanup(self.server.close_session)
        t = np.arange(24000 * 6) / 24000
        a = np.sin(2 * np.pi * 97 * t) * np.exp(-20 * (t % 0.5)) * 0.4
        for i, name in enumerate(["KickIn", "KickOut", "GtrDI", "BassAmp", "Track"]):
            audio_io.write(
                self.song / (name + ".wav"),
                np.roll(a, 120 * i),
                24000,
                subtype="PCM_24",
            )

    async def call(self, name, **args):
        result = await self.server.call_tool(name, args)
        assert isinstance(result, tuple)
        return result[1]

    async def test_paired_catalog_and_example_scope(self):
        runtime = agent_session.RUNTIME
        # Simulate registration only. No native player or feedback UI is launched.
        with patch.object(
            agent_player, "__file__", str(runtime / "scripts/agent_player.py")
        ):
            self.assertNotIn(
                "open_player", {t.name for t in await self.catalog.list_tools()}
            )
            (runtime / ".player.json").write_text("{}")
            catalog = bridge(self.song, self.home / "paired", session=self.home)
            self.assertEqual(len(await catalog.list_tools()), 11)
            agent_session.register_example(catalog, self.home)
            server = Conversation(self.home, catalog)
            self.addCleanup(server.close_session)
            names = [t.name for t in await server.list_tools()]
            self.assertEqual(len(names), 17)
            self.assertEqual(len(set(names)), len(names))
            self.assertIn("prepare_feedback", names)
            self.assertNotIn("send_feedback", names)
            with self.assertRaises(ValueError):
                await server.call_tool("demo_decisions", {})
            await server.call_tool("choose_recordings", {"source": "example"})
            self.assertEqual(names, [t.name for t in await server.list_tools()])
            assert server.selected is not None
            self.assertEqual(
                {t.name for t in await server.selected.list_tools()},
                {"open_player", "demo_decisions"},
            )
            with patch.object(agent_session, "open_feedback") as draft:
                await server.call_tool("prepare_feedback", {"message": "Small buttons"})
                draft.assert_awaited_once_with(self.home, "Small buttons")
            self.assertEqual(server.mode, "example")
            self.dialog.assert_not_called()

    async def test_feedback_draft_without_song(self):
        tools = {t.name for t in await self.server.list_tools()}
        self.assertIn("prepare_feedback", tools)
        self.assertNotIn("send_feedback", tools)
        with patch.object(agent_session, "open_feedback") as draft:
            for payload in (
                {"message": "x", "send": True},
                {"message": "x", "email": "a@b.com"},
                {"message": " "},
                {"message": "a" * 2001},
                {"message": "/Users/me/song"},
                {"message": "a@b.com"},
                {"message": "x\r\nBcc: y"},
            ):
                with self.assertRaises(ValueError):
                    await self.call("prepare_feedback", **payload)
            draft.assert_not_called()
            reply = await self.call("prepare_feedback", message="버튼이 작아요")
            draft.assert_awaited_once_with(self.home, "버튼이 작아요")
            self.assertEqual(reply["status"], "draft_ready")
            self.dialog.assert_not_called()
            self.assertIsNone(self.server.session)

    async def pick(self):
        page = await self.call("choose_recordings")
        self.assertNotIn(str(self.root), json.dumps(page))
        self.assertEqual(
            page["suggested_roles"], ["bass", "guitar", "kick", "kick", "other"]
        )
        return [row[0] for row in page["tracks"]]

    async def test_localized_ui_help_needs_no_folder_or_project(self):
        tools = {item.name: item for item in await self.server.list_tools()}
        schema = tools["connection_status"].inputSchema["properties"]
        self.assertEqual(schema["include_packs"]["type"], "boolean")
        self.assertIs(schema["include_packs"]["default"], False)
        topics = get_args(GuideTopic)
        self.assertEqual(set(schema["guide"]["anyOf"][0]["enum"]), set(topics))
        self.assertEqual(schema["language"]["enum"], ["ko", "en"])
        for language, labels in [
            (
                "ko",
                [
                    "GitHub",
                    "추가 팩 다운로드",
                    "녹음",
                    "최신 제안",
                    "초안",
                    "따로 보기",
                    "+12 dB",
                    "승인",
                    "공유 중단",
                    "⌘S",
                ],
            ),
            (
                "en",
                [
                    "GitHub",
                    "Download packs",
                    "WAV",
                    "latest valid proposal",
                    "Draft",
                    "Separate",
                    "+12 dB",
                    "Approve",
                    "Stop sharing",
                    "⌘S",
                ],
            ),
        ]:
            all_help = await self.call(
                "connection_status", guide="all", language=language
            )
            self.assertEqual(all_help["mode"], "unselected")
            self.assertEqual(all_help["guide"].count('<a id="'), len(labels))
            for topic, label in zip(topics[:-1], labels, strict=True):
                help_page = await self.call(
                    "connection_status", guide=topic, language=language
                )
                self.assertEqual(set(help_page), {"mode", "guide"})
                text = help_page["guide"]
                self.assertIn(label, text)
                self.assertIn(text, all_help["guide"])
                self.assertNotIn('<a id="', text)
                self.assertNotIn(str(self.root), text)
        for args in ({"guide": "../../song"}, {"language": "fr"}, {"guide": ""}):
            with self.assertRaises(ToolError):
                await self.call("connection_status", **args)
        with self.assertRaises(ValueError):
            await self.call("connection_status", path=str(self.song))
        self.dialog.assert_not_called()
        self.assertIsNone(self.server.session)
        self.assertEqual(await self.call("connection_status"), {"mode": "unselected"})
        await self.pick()
        home = self.server.session
        assert home is not None
        before = (home / "progress").stat().st_mtime_ns
        help_page = await self.call("connection_status", guide="player")
        self.assertEqual(help_page["mode"], "folder")
        self.assertIn("Swipe", help_page["guide"])
        self.assertNotIn("KickIn.wav", help_page["guide"])
        self.assertEqual((home / "progress").stat().st_mtime_ns, before)
        self.assertFalse((home / "DesktopLink/reply.json").exists())
        await self.call("choose_recordings", source="example")
        self.assertEqual(
            (await self.call("connection_status", guide="player"))["mode"], "example"
        )
        self.dialog.assert_called_once()

    async def test_pack_help_never_inspects_files_or_changes_settings(self):
        with (
            patch.object(registry, "listing", side_effect=AssertionError),
            patch.object(registry, "snapshot", side_effect=AssertionError),
            patch.object(registry, "manage", side_effect=AssertionError),
        ):
            for language, label in (
                ("en", "Optional analysis packs"),
                ("ko", "선택 분석 팩"),
            ):
                page = await self.call(
                    "connection_status", guide="packs", language=language
                )
                self.assertEqual(set(page), {"guide", "mode"})
                for text in (
                    label,
                    "ONNX Runtime",
                    "Drum-Bleed-1.zip",
                    "drum-bleed-1.onnx",
                ):
                    self.assertIn(text, page["guide"])
            self.assertEqual(
                await self.call("connection_status", include_packs=False),
                {"mode": "unselected"},
            )
            for value in ("true", 1, 0, None, [], {}):
                with self.assertRaisesRegex(ValueError, "boolean"):
                    await self.call("connection_status", include_packs=value)
            for key in ("path", "enable", "download", "import"):
                with self.assertRaisesRegex(ValueError, "extra arguments"):
                    await self.call(
                        "connection_status", include_packs=True, **{key: "small"}
                    )
        self.dialog.assert_not_called()

    async def test_pack_status_separates_files_selection_and_availability(self):
        root = self.root / "packs"
        self.enterContext(patch.object(registry, "ROOT", root))
        catalog = {
            key: replace(
                pack, size=len(key), digest=hashlib.sha256(key.encode()).hexdigest()
            )
            for key, pack in registry.PACKS.items()
        }
        self.enterContext(patch.object(registry, "PACKS", catalog))
        supported = self.enterContext(
            patch.object(registry, "supported", return_value=True)
        )
        self.enterContext(patch.object(registry, "manage", side_effect=AssertionError))
        self.enterContext(patch("models.runtime.infer", side_effect=AssertionError))
        self.enterContext(patch("studio.audio_io.reader", side_effect=AssertionError))

        async def status():
            result = await self.call("connection_status", include_packs=True)
            self.assertEqual(result["mode"], "unselected")
            payload = json.dumps(result)
            self.assertNotIn(str(self.root), payload)
            for pack in catalog.values():
                for private in (pack.filename, pack.digest, "https://"):
                    self.assertNotIn(private, payload)
            return result["packs"]

        empty = await status()
        self.assertTrue(
            all(item["state"] == "absent" for item in empty["files"].values())
        )
        self.assertFalse(root.exists())
        root.mkdir(mode=0o700)
        for key, pack in catalog.items():
            (root / pack.filename).write_bytes(key.encode())
        active = root / "active.json"
        active.write_text(
            json.dumps({key: registry._selection(key) for key in ("ensemble", "bass")})
        )
        before = {p: p.stat().st_mtime_ns for p in root.iterdir()}
        result = await status()
        self.assertEqual({p: p.stat().st_mtime_ns for p in root.iterdir()}, before)
        self.assertNotIn("enabled", result["files"]["runtime"])
        self.assertFalse(result["files"]["drums"]["download"])
        for key in ("small", "full", "guitar"):
            self.assertTrue(result["files"][key]["available"])
            self.assertFalse(result["files"][key]["enabled"])
        for key in ("ensemble", "bass"):
            self.assertEqual(result["modes"][key], {"available": True, "enabled": True})
        (root / catalog["full"].filename).write_bytes(b"bad!")
        broken = await status()
        self.assertEqual(broken["files"]["full"]["state"], "invalid")
        self.assertEqual(
            broken["modes"]["ensemble"], {"available": False, "enabled": True}
        )
        self.assertTrue(broken["modes"]["bass"]["available"])
        (root / catalog["runtime"].filename).unlink()
        missing = await status()
        self.assertFalse(missing["modes"]["bass"]["available"])
        self.assertFalse(missing["files"]["small"]["available"])
        (root / catalog["runtime"].filename).write_bytes(b"runtime")
        supported.return_value = False
        unsupported = await status()
        self.assertFalse(unsupported["supported"])
        self.assertFalse(unsupported["modes"]["bass"]["available"])
        self.dialog.assert_not_called()
        self.assertIsNone(self.server.session)

    async def test_pack_status_withholds_errors_and_inconsistent_results(self):
        with patch.object(registry, "listing", side_effect=OSError(str(self.song))):
            reply = await self.call("connection_status", include_packs=True)
            self.assertEqual(
                reply, {"mode": "unselected", "packs": {"status": "unavailable"}}
            )
        with (
            patch.object(registry, "snapshot", side_effect=[((), 1), ((), 2)]),
            patch.object(registry, "listing", return_value={}),
        ):
            retry = await self.call("connection_status", include_packs=True)
            self.assertEqual(retry, reply)

    async def test_comparison_progress_waits_for_worker_success(self):
        await self.pick()
        home = self.server.session
        assert home is not None
        marker = home / "progress"

        def prepare(req):
            self.assertEqual(marker.read_text(), "runtime.test\npreparing")
            if req.get("cancel"):
                raise ValueError("cancelled")
            return {}

        with (
            patch.object(desktop_worker, "HOME", home),
            patch.object(desktop_worker, "RUNTIME", agent_session.RUNTIME),
            patch.object(desktop_worker, "select_project"),
            patch.object(projects, "dispatch", side_effect=prepare),
        ):
            with self.assertRaisesRegex(ValueError, "cancelled"):
                desktop_worker.execute({"action": "song_prepare", "cancel": True})
            self.assertEqual(marker.read_text(), "runtime.test\ncomparison_stopped")
            desktop_worker.execute({"action": "song_prepare"})
            self.assertEqual(marker.read_text(), "runtime.test\ncomparison")

    async def test_tempo_is_an_editable_draft_bound_to_this_choice(self):
        page = await self.call("choose_recordings")
        self.assertEqual(
            page["tempo"], {"status": "suggested", "bpm": 120, "candidates": [120]}
        )
        args = {"instrument": "bass", "recordings": [page["tracks"][0][0]]}
        home = self.server.session
        assert home is not None
        status = home / "progress"
        self.assertEqual(status.read_text(), "runtime.test\nrecordings")
        self.dialog.return_value = None
        self.assertEqual(await self.call("choose_recordings"), {"cancelled": True})
        result = await self.call("suggest_setup", **args)
        self.assertTrue(result["estimated"])
        self.assertEqual(result["bpm"], 120)
        self.assertTrue(result["requires_confirmation"])
        self.assertTrue(proposal(home, projects.scan(self.song))["estimated"])
        self.assertEqual(status.read_text(), "runtime.test\nsetup")
        # A different track helped estimate the tempo. It has now changed.
        (self.song / "KickIn.wav").write_bytes((self.song / "Track.wav").read_bytes())
        with self.assertRaisesRegex(ToolError, "recordings changed"):
            await self.call("suggest_setup", **args)
        override = await self.call("suggest_setup", bpm=119, **args)
        self.assertFalse(override["estimated"])
        self.assertEqual(proposal(home, projects.scan(self.song))["bpm"], 119)
        await self.call("choose_recordings", source="disconnect")
        self.assertFalse(status.exists())
        self.assertIsNone(self.server.tempo.bpm)

    async def test_unclear_tempo_or_failed_detector_keeps_manual_setup(self):
        await self.pick()
        self.assertEqual(self.server.tempo.bpm, 120)
        self.enterContext(
            patch("models.registry.signature", return_value=[("small", "digest")])
        )
        for check, status in [
            (Estimate((72, 144)), "ambiguous"),
            (
                Estimate(
                    (120,),
                    evidence={"pack": "small", "status": "half_double", "bpm": 60},
                ),
                "conflicted",
            ),
            (
                Estimate(
                    (120,), evidence={"pack": "small", "status": "different", "bpm": 95}
                ),
                "conflicted",
            ),
            (OSError(), "unknown"),
        ]:
            with patch.object(agent_session, "estimate", side_effect=[check]):
                page = await self.call("choose_recordings")
            self.assertEqual(page["tempo"]["status"], status)
            self.assertIsNone(page["tempo"]["bpm"])
            args = {"instrument": "bass", "recordings": [page["tracks"][0][0]]}
            result = await self.call("suggest_setup", **args)
            self.assertEqual(result, {"requires_bpm": True, "tempo": page["tempo"]})
            home = self.server.session
            assert home is not None
            self.assertFalse((home / "DesktopLink/setup.json").exists())
            manual = await self.call("suggest_setup", bpm=72, **args)
            self.assertEqual(manual["bpm"], 72)
            self.assertFalse(manual["estimated"])

    async def test_automatic_tempo_tracks_beat_pack_and_retries_failed_inference(self):
        selected = self.enterContext(
            patch("models.registry.signature", return_value=[])
        )
        page = await self.call("choose_recordings")
        args = {"instrument": "bass", "recordings": [page["tracks"][0][0]]}
        helper = self.enterContext(patch("tempo_estimate.runtime.beats"))
        helper.return_value = {"pack": "small", "status": "different", "bpm": 95}
        selected.return_value = [("guitar", "g"), ("runtime", "r")]
        self.assertEqual((await self.call("suggest_setup", **args))["bpm"], 120)
        helper.assert_not_called()
        selected.return_value = [("small", "s"), ("runtime", "r")]
        manual = await self.call("suggest_setup", bpm=119, **args)
        self.assertEqual(manual["bpm"], 119)
        helper.assert_not_called()
        for _ in range(2):
            result = await self.call("suggest_setup", **args)
            self.assertTrue(result["requires_bpm"])
            self.assertEqual(result["tempo"]["status"], "conflicted")
        self.assertEqual(helper.call_count, 1)
        selected.return_value = [("small", "s"), ("runtime", "repaired")]
        helper.return_value = {"pack": "small", "status": "dsp_fallback"}
        self.assertEqual((await self.call("suggest_setup", **args))["bpm"], 120)
        helper.return_value = {"pack": "small", "status": "half_double", "bpm": 60}
        self.assertTrue((await self.call("suggest_setup", **args))["requires_bpm"])
        selected.return_value = []
        helper.return_value = None
        self.assertEqual((await self.call("suggest_setup", **args))["bpm"], 120)
        self.assertIsNone(self.server.tempo.evidence)
        self.assertEqual(helper.call_count, 4)

    async def test_player_hint_expires_on_beat_changes_and_worker_recovery(self):
        selected = self.enterContext(
            patch("models.registry.signature", return_value=[])
        )
        page = await self.call("choose_recordings")
        args = {"instrument": "bass", "recordings": [page["tracks"][0][0]]}
        home = self.server.session
        assert home is not None
        scan = projects.scan(self.song)

        await self.call("suggest_setup", **args)
        selected.return_value = [("runtime", "r"), ("guitar", "g")]
        self.assertEqual(proposal(home, scan)["bpm"], 120)
        selected.return_value = [("runtime", "r"), ("ensemble", "s"), ("ensemble", "f")]
        self.assertIsNone(proposal(home, scan))
        with patch("tempo_estimate.runtime.beats") as model:
            model.return_value = {"pack": "ensemble", "status": "different", "bpm": 95}
            self.assertTrue((await self.call("suggest_setup", **args))["requires_bpm"])
            selected.return_value = []
            self.assertIsNone(proposal(home, scan))

            selected.return_value = [("runtime", "r"), ("small", "s")]
            model.return_value = {"pack": "small", "status": "dsp_fallback"}
            self.assertTrue((await self.call("suggest_setup", **args))["estimated"])
            self.assertEqual(proposal(home, scan)["bpm"], 120)
            model.return_value = {"pack": "small", "status": "half_double", "bpm": 60}
            self.assertTrue((await self.call("suggest_setup", **args))["requires_bpm"])
            self.assertIsNone(proposal(home, scan))

            await self.call("suggest_setup", bpm=119, **args)
            selected.return_value = [("runtime", "other"), ("small", "s")]
            self.assertTrue((await self.call("suggest_setup", **args))["requires_bpm"])
            self.assertEqual(proposal(home, scan)["bpm"], 119)
            self.assertFalse(proposal(home, scan)["estimated"])

    async def test_automatic_draft_needs_provenance_and_stable_setup_settings(self):
        page = await self.call("choose_recordings")
        args = {"instrument": "bass", "recordings": [page["tracks"][0][0]]}
        home = self.server.session
        assert home is not None
        await self.call("suggest_setup", **args)
        path = home / "DesktopLink/setup.json"
        legacy = json.loads(path.read_text())
        del legacy["beat_key"]
        path.write_text(json.dumps(legacy))
        self.assertIsNone(proposal(home, projects.scan(self.song)))
        with (
            patch("models.registry.snapshot", side_effect=[((), 1), ((), 3)]),
            self.assertRaisesRegex(ToolError, "Beat settings changed"),
        ):
            await self.call("suggest_setup", **args)
        self.assertEqual(json.loads(path.read_text()), legacy)

    async def test_tempo_rejects_mid_measurement_switch_and_stale_source(self):
        key = (("small", "s"),)
        with (
            patch("models.registry.snapshot", side_effect=[(key, 1), (key, 3)]),
            patch(
                "tempo_estimate.runtime.beats",
                return_value={"pack": "small", "status": "agree", "bpm": 120},
            ),
        ):
            page = await self.call("choose_recordings")
        self.assertEqual(page["tempo"]["status"], "unknown")
        args = {"instrument": "bass", "recordings": [page["tracks"][0][0]]}
        self.assertEqual((await self.call("suggest_setup", **args))["bpm"], 120)
        (self.song / "KickIn.wav").touch()
        with (
            patch("models.registry.signature", return_value=list(key)),
            self.assertRaisesRegex(ToolError, "recordings changed"),
        ):
            await self.call("suggest_setup", **args)

    async def test_unshared_chat_gets_only_a_next_step_and_no_project_actions(self):
        await self.pick()
        home = self.server.session
        assert home is not None
        link = home / "DesktopLink"
        for bound in (False, True):
            if bound:
                # A legacy snapshot lacking the player project binding cannot
                # substitute for a verified share in a picker session.
                exchange(
                    {"action": "share", "summary": {"token": "old", "name": "private"}},
                    home,
                )
            response = await self.call("current_project")
            self.assertEqual(set(response), {"status", "next_step"})
            self.assertEqual(response["status"], "not_shared")
            self.assertIn("screen_performance", response["next_step"])
            self.assertNotIn("private", json.dumps(response))
            with self.assertRaises(ToolError):
                await self.call("suggest_song_note", token="old", text="test note")
            with self.assertRaises(ToolError):
                await self.call(
                    "propose_sections",
                    token="old",
                    sections=[{"first": 1, "last": 1, "bar": 1, "beat": 2, "ms": -5}],
                )
            self.assertFalse((link / "reply.json").exists())

    async def test_folder_analysis_points_to_distinct_bars_using_matched_reference(
        self,
    ):
        bass, guitar, kick, *_ = await self.pick()
        home = self.server.session
        assert home is not None
        for part, key, ref in [
            ("drums", kick, guitar),
            ("guitar", guitar, kick),
            ("bass", bass, kick),
        ]:
            result = await self.call(
                "screen_performance",
                instrument=part,
                recordings=[key],
                bpm=120,
                reference=ref,
            )
            self.assertEqual(result["bars_with_starts"], 3)
            cues = result["where_to_listen"]
            self.assertCountEqual([x["bar"] for x in cues], [1, 2, 3])
            self.assertIn("compare the original", result["next_step"])
            self.assertNotIn(str(self.root), json.dumps(result))
            self.assertTrue(all(isinstance(x["reference_ms"], float) for x in cues))
            self.assertTrue(any(x.get("local_ms") == 0 for x in cues))
            page = await self.call(
                "performance_events", id=result["id"], first=1, last=3
            )
            measured = {row[0]: row[5:7] for row in page["rows"]}
            for cue in cues:
                self.assertEqual(
                    measured[cue["sample"]], [cue["ms"], cue["reference_ms"]]
                )
            self.assertEqual((home / "progress").read_text(), "runtime.test\nmeasured")
            self.assertEqual(
                (await self.call("current_project"))["status"], "not_shared"
            )
        self.assertFalse((home / "DesktopLink/reply.json").exists())

    async def test_silence_does_not_offer_an_edit(self):
        audio_io.write(
            self.song / "KickIn.wav", np.zeros(24000 * 6), 24000, subtype="PCM_24"
        )
        _, _, kick, *_ = await self.pick()
        result = await self.call(
            "screen_performance", instrument="drums", recordings=[kick], bpm=120
        )
        self.assertEqual(result["where_to_listen"], [])
        self.assertIn("No clear attacks", result["next_step"])

    async def test_whole_song_cue_and_local_difference_survive_small_grid_shift(self):
        rate = 24000
        samples = np.zeros(40 * rate)
        t = np.arange(rate // 8) / rate
        hit = 0.3 * np.sin(2 * np.pi * 97 * t) * np.exp(-24 * t)
        for at in np.arange(0.5, 40, 0.5):
            # A single late beat in bar 14, beyond the first page of events.
            i = round(rate * (at + (0.04 if at == 26.5 else 0)))
            samples[i : i + len(hit)] = hit
        audio_io.write(self.song / "KickIn.wav", samples, rate, subtype="PCM_24")
        _, _, kick, *_ = await self.pick()
        peaks = []
        for origin in [0, round(rate * 0.011)]:
            result = await self.call(
                "screen_performance",
                instrument="drums",
                recordings=[kick],
                roles=["kick"],
                bpm=120,
                downbeat_frame=origin,
            )
            cues = result["where_to_listen"]
            self.assertEqual(result["bars_with_starts"], 20)
            self.assertEqual(len({x["bar"] for x in cues}), 5)
            self.assertEqual(cues[0]["bar"], 14)
            self.assertIsNone(cues[0]["reference_ms"])
            peaks.append(cues[0])
        before, after = peaks
        self.assertEqual(before["sample"], after["sample"])
        self.assertAlmostEqual(before["ms"] - after["ms"], 11)
        self.assertEqual(before["local_ms"], after["local_ms"])
        self.assertAlmostEqual(before["local_ms"], 40, delta=2)

    async def test_closed_until_real_choice_and_independent_sessions(self):
        (self.home / "folder.txt").write_text(str(self.song))
        tools = [t.name for t in await self.server.list_tools()]
        self.assertEqual(len(set(tools)), len(tools))
        self.assertIn("inspect_passage", tools)
        self.assertEqual(await self.call("connection_status"), {"mode": "unselected"})
        for name, args in [
            ("choose_recordings", {"path": str(self.song)}),
            ("inventory", {}),
            ("open_player", {}),
        ]:
            with self.assertRaises(ValueError):
                await self.call(name, **args)
        self.dialog.assert_not_called()
        await self.pick()
        first = self.server.session
        self.assertEqual(installation(first), self.home)
        self.assertTrue(active(first, agent_session.RUNTIME))
        other = Conversation(self.home, self.catalog)
        self.addCleanup(other.close_session)
        with self.assertRaises(ValueError):
            await other.call_tool("inventory", {})
        await other.call_tool("choose_recordings", {"source": "example"})
        self.assertNotEqual(other.session, first)
        with self.assertRaises(ToolError):
            await other.call_tool("inventory", {})
        self.dialog.return_value = None
        self.assertEqual(await self.call("choose_recordings"), {"cancelled": True})
        self.assertEqual(first, self.server.session)
        self.assertEqual(tools, [t.name for t in await self.server.list_tools()])
        await self.call("choose_recordings", source="disconnect")
        assert first is not None and other.session is not None
        self.assertFalse(first.exists())
        self.assertFalse(active(first, agent_session.RUNTIME))
        with self.assertRaises(ValueError):
            exchange({"action": "share_status"}, first)
        self.assertFalse(first.exists())
        self.assertTrue(other.session.is_dir())
        self.assertEqual((self.home / "folder.txt").read_text(), str(self.song))
        (self.home / "active").unlink()
        with self.assertRaises(ValueError):
            await self.call("connection_status")

    async def test_replaced_connection_is_not_followed_during_cleanup(self):
        await self.pick()
        first = self.server.session
        assert first is not None
        old = first.rename(first.with_suffix(".retired"))
        first.symlink_to(old, target_is_directory=True)
        with self.assertRaises(ValueError):
            await self.call("inventory")
        self.assertIsNone(self.server.session)
        self.assertEqual((old / "folder.txt").read_text(), str(self.song))

    async def test_hint_is_bounded_unconfirmed_and_expires_on_replacement(self):
        bass, guitar, kick, second, unknown = await self.pick()
        args = {
            "instrument": "drums",
            "recordings": [kick, second],
            "bpm": 120,
            "reference": guitar,
        }
        for invalid in (
            {"recordings": [kick, kick]},
            {"recordings": ["KickIn.wav"]},
            {"recordings": [unknown]},
            {"recordings": [kick, bass]},
            {"reference": kick},
            {"roles": {kick: "lead"}},
            {"bpm": 0},
        ):
            with self.assertRaises(ToolError):
                await self.call("suggest_setup", **(args | invalid))
        for group in (
            args,
            {
                "instrument": "guitar",
                "recordings": [guitar],
                "reference": kick,
                "bpm": 123,
            },
            {"instrument": "bass", "recordings": [bass], "bpm": 108},
        ):
            result = await self.call("suggest_setup", **group)
            self.assertTrue(result["requires_confirmation"])
            hint = proposal(self.server.session, projects.scan(self.song))
            self.assertEqual(hint["instrument"], group["instrument"])
            self.assertNotIn("confirmed", hint)
            self.assertNotIn("project", hint)
            self.assertNotIn(str(self.song), json.dumps(hint))
        saved = fingerprint(projects.scan(self.song))
        (self.song / "BassAmp.wav").touch()
        self.assertIsNone(proposal(self.server.session, projects.scan(self.song)))
        with self.assertRaisesRegex(ValueError, "폴더"):
            projects.dispatch(
                {
                    "action": "create",
                    "folder": self.song,
                    "bpm": 120,
                    "snapshot": saved,
                    "project": self.root / "fresh.baktune",
                }
            )

    async def test_model_status_snapshot_rejects_private_data_and_reads_legacy(self):
        await self.pick()
        home = self.server.session
        assert home is not None
        p = projects.dispatch(
            {
                "action": "create",
                "folder": self.song,
                "bpm": 120,
                "project": str(self.root / "test.baktune"),
                "microphones": [projects.scan(self.song)["tracks"][2]["id"]],
            }
        )
        summary = {"token": "safe", "id": p["id"], "revision": p["revision"]}
        request = {"action": "share", "project": p["project"], "summary": summary}
        exchange(request, home)
        self.assertNotIn("model_evidence", await self.call("current_project"))
        beats = {"pack": "small", "status": "half_double"}
        valid = {"beats": beats, "guitar": {"pack": "guitar", "status": "dsp_fallback"}}
        drums = {"pack": "drums", "status": "evidence"}
        summary["model_evidence"] = {"drums": {**drums, "status": "dsp_fallback"}}
        exchange(request, home)
        self.assertEqual(
            (await self.call("current_project"))["model_evidence"],
            summary["model_evidence"],
        )
        valid["drums"] = drums
        valid["bass"] = {"pack": "bass", "status": "evidence"}
        valid["beats"] = {"pack": "ensemble", "status": "different"}
        summary["model_evidence"] = valid
        exchange(request, home)
        self.assertEqual((await self.call("current_project"))["model_evidence"], valid)
        path = str(self.song)
        for bad in (
            None,
            [],
            {},
            {"extra": path},
            {**valid, "source": path},
            {"beats": {**beats, "beats": [25]}},
            {"beats": {**beats, "path": path}},
            {"beats": {**beats, "pack": path}},
            {"beats": {**beats, "status": path}},
            {"beats": {"pack": "small", "status": ["agree"]}},
            {"beats": valid["guitar"]},
            {"guitar": beats},
            {"bass": {**valid["bass"], "review_samples": [100]}},
            {"guitar": {**valid["guitar"], "sustained": 3}},
            {"bass": valid["guitar"]},
            {"drums": valid["guitar"]},
            {"drums": {**drums, "path": path}},
            {"drums": {**drums, "status": "agree"}},
        ):
            summary["model_evidence"] = bad
            with self.assertRaisesRegex(ValueError, "pack status"):
                exchange(request, home)
        self.assertEqual((await self.call("current_project"))["model_evidence"], valid)
        file = home / "DesktopLink/shared.json"
        snapshot = json.loads(file.read_bytes())
        snapshot["data"]["model_evidence"]["beats"]["path"] = path
        file.write_text(json.dumps(snapshot))
        result = await self.call("current_project")
        self.assertEqual(result["token"], "safe")
        self.assertNotIn("model_evidence", result)
        self.assertNotIn(path, json.dumps(result))

    async def test_inspect_uses_the_shared_group_and_stale_proposals_fail(self):
        _, guitar, kick, second, _ = await self.pick()
        await self.call(
            "suggest_setup",
            instrument="drums",
            recordings=[kick, second],
            bpm=120,
            reference=guitar,
        )
        home = self.server.session
        assert home is not None
        hint = proposal(home, projects.scan(self.song))
        p = projects.dispatch(
            {
                **hint,
                "action": "create",
                "project": str(self.root / "unit.baktune"),
                "folder": str(self.song),
                "confirmed": True,
            }
        )
        opts = {"token": "token", "project": p["project"]}
        summary = {k: p[k] for k in ("name", "id", "revision", "bpm", "instrument")}
        summary.update(
            token=opts["token"],
            rate=24000,
            frames=24000 * 6,
            targets=["KickIn.wav", "KickOut.wav"],
            reference="GtrDI.wav",
            tracks=[{"name": t["name"], "role": t["role"]} for t in p["tracks"]],
        )
        exchange({"action": "share", "project": p["project"], "summary": summary}, home)
        self.assertEqual((await self.call("current_project"))["token"], "token")
        with self.assertRaises(ToolError):
            await self.call("inspect_passage", token="wrong", first=1, last=2)
        self.assertEqual((home / "progress").read_text(), "runtime.test\ninterrupted")
        page = await self.call("inspect_passage", token="token", first=1, last=2)
        self.assertTrue(page["rows"])
        self.assertIn("next_step", page)
        self.assertEqual((home / "progress").read_text(), "runtime.test\nmeasured")
        inbox = exchange({"action": "inbox", **opts}, home)
        cue = inbox["activity"]
        self.assertEqual(cue["stage"], "measured")
        self.assertNotIn("peaks", json.dumps(page))
        wave = envelope({**opts, "id": cue["id"]}, home)
        self.assertEqual(wave["markers"], [0, 0.5])
        self.assertLessEqual(len(wave["peaks"]), 640)
        self.assertEqual(wave["source"], "KickIn.wav")
        rows = [{"first": 1, "last": 2, "bar": 1, "beat": 2, "ms": -5}]
        await self.call("propose_sections", token="token", sections=rows)
        self.assertEqual((home / "progress").read_text(), "runtime.test\nproposed")
        inbox = exchange({"action": "inbox", **opts}, home)
        request = {
            **opts,
            "proposal": inbox["reply"]["id"],
            "revision": p["revision"],
            "sections": rows,
        }
        validate_reply(request, home)
        with self.assertRaises(ValueError):
            validate_reply({**request, "sections": []}, home)
        await self.call("propose_sections", token="token", sections=rows)
        with self.assertRaises(ValueError):
            validate_reply(request, home)
        exchange({"action": "unshare", **opts}, home)
        closed = await self.call("current_project")
        self.assertEqual(closed["status"], "not_shared")
        self.assertNotIn("token", closed)
        with self.assertRaises(ToolError):
            await self.call("propose_sections", token="token", sections=rows)
        with self.assertRaises(ValueError):
            envelope({**opts, "id": cue["id"]}, home)
        self.assertFalse(projects.open_project(p["project"])["versions"])

    def test_rank_orders_bars_by_reference_and_does_not_collapse_hits(self):
        rows = [
            {"ms": 29, "source": "snare1", "bar": 1, "lead": 2},
            {"ms": -20, "source": "kick1", "bar": 1, "lead": 4},
            {"ms": 1, "source": "kick1", "bar": 78, "lead": "41"},
        ]
        ranked, count = projects.listening_candidates(iter(rows), "lead")
        self.assertEqual(count, 2)
        self.assertEqual(ranked, [rows[2], rows[1], rows[0]])
        rows = [{"ms": 0.5, "source": "bass1", "bar": i} for i in range(1, 201)]
        rows[-1]["ms"] = -17
        ranked, count = projects.listening_candidates(iter(rows))
        self.assertEqual(
            (count, ranked[0]["bar"], ranked[0]["local_ms"]), (200, 200, -17.5)
        )
