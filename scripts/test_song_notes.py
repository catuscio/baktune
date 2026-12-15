"""Recover local musical context through new MCP sessions, never as an edit."""

import tempfile
import unittest
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

from project_link import exchange, register_project


class Notes(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.folder = self.home / "song"
        self.folder.mkdir()
        self.bind(self.folder)
        self.share("project-A", "one")

    def bind(self, folder):
        (self.home / "folder.txt").write_text(str(folder))
        self.server = FastMCP("test")
        register_project(self.server, self.home, folder)

    def share(self, song, token):
        return exchange(
            {
                "action": "share",
                "summary": {"id": song, "token": token, "choices": [{"selected": "B"}]},
            },
            self.home,
        )

    async def call(self, name="current_project", **args):
        result = await self.server.call_tool(name, args)
        assert isinstance(result, tuple)
        return result[1]

    def decide(self, item, decision, token="one"):
        return exchange(
            {
                "action": "song_note",
                "token": token,
                "note_id": item["id"],
                "status": item["status"],
                "decision": decision,
            },
            self.home,
        )["song_notes"]

    async def test_proposal_and_notes_are_independent(self):
        rows = [{"first": 2, "last": 3, "bar": 2, "beat": 2, "ms": 8}]
        await self.call("propose_sections", token="one", sections=rows)
        args = {"text": "리드 기타가 기준", "first": 2, "last": 3, "token": "one"}
        item = await self.call("suggest_song_note", **args)
        self.assertEqual(item["status"], "hypothesis")
        self.assertEqual(await self.call("suggest_song_note", **args), item)
        self.assertEqual(
            exchange({"action": "inbox"}, self.home)["reply"]["sections"], rows
        )
        with self.assertRaises(ToolError):
            await self.call("song_note", decision="confirm")
        self.assertEqual((await self.call())["song_notes"], [item])
        confirmed = self.decide(item, "confirm")[0]
        with self.assertRaises(ValueError):
            self.decide(item, "forget")
        self.assertEqual(confirmed, {**item, "status": "confirmed"})
        self.assertEqual(await self.call("suggest_song_note", **args), confirmed)
        self.bind(self.folder)
        recovered = await self.call()
        self.assertEqual(recovered["song_notes"], [confirmed])
        self.assertEqual(recovered["choices"], [{"selected": "B"}])
        self.assertEqual(self.decide(confirmed, "forget"), [])
        self.assertNotIn("song_notes", await self.call())

    async def test_scope_and_revocation(self):
        item = await self.call("suggest_song_note", token="one", text="Six singles")
        exchange({"action": "unshare"}, self.home)
        with self.assertRaises(ToolError):
            await self.call()
        self.assertFalse(self.share("project-B", "two")["song_notes"])
        with self.assertRaises(ToolError):
            await self.call("suggest_song_note", token="one", text="old")
        self.bind(self.home / "another")
        self.assertFalse(self.share("project-A", "three")["song_notes"])
        self.bind(self.folder)
        self.assertEqual(self.share("project-A", "four")["song_notes"], [item])
        with self.assertRaises(ValueError):
            self.decide(item, "confirm")
        self.assertEqual((await self.call())["song_notes"], [item])

    async def test_bad_notes(self):
        for kwargs in (
            {"text": " "},
            {"text": "x" * 301},
            {"text": "two\nlines"},
            {"text": "x", "first": 3},
            {"text": "x", "first": 3, "last": 2},
        ):
            with self.assertRaises(ToolError):
                await self.call("suggest_song_note", token="one", **kwargs)
        self.assertNotIn("song_notes", await self.call())
