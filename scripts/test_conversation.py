"""Native selection authority, role suggestions, and live proposal fences."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from mcp.server.fastmcp.exceptions import ToolError

import agent_session
import projects
from agent_session import Conversation
from connection import active, installation
from live_review import envelope, validate_reply
from mcp_server import bridge
from project_link import exchange
from session_setup import fingerprint, proposal
from studio import audio_io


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

    async def pick(self):
        page = await self.call("choose_recordings")
        self.assertNotIn(str(self.root), json.dumps(page))
        self.assertEqual(
            page["suggested_roles"], ["bass", "guitar", "kick", "kick", "other"]
        )
        return [row[0] for row in page["tracks"]]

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
        with self.assertRaises(ToolError):
            await self.call("inspect_passage", token="wrong", first=1, last=2)
        page = await self.call("inspect_passage", token="token", first=1, last=2)
        self.assertTrue(page["rows"])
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
