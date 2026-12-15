"""Run a real stdio client and server against disposable recordings."""

import sys
import tempfile
import unittest
from pathlib import Path
from urllib.request import urlopen

import numpy as np
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from project_link import exchange, running
from studio import audio_io


class SessionTest(unittest.IsolatedAsyncioTestCase):
    async def test_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "input"
            root.mkdir()
            x = np.zeros(88200)
            x[20000:30000] = np.sin(np.arange(10000) * 0.12) * 0.3
            for p in [root / "kick.wav", root / "bass.wav", Path(tmp) / "outside.wav"]:
                audio_io.write(p, x, 44100, subtype="PCM_24")
            (root / "link.wav").symlink_to(Path(tmp) / "outside.wav")
            params = StdioServerParameters(
                command=sys.executable,
                env={"HOME": tmp},
                args=[
                    str(Path(__file__).with_name("mcp_server.py").resolve()),
                    "--root",
                    str(root),
                    "--output",
                    str(Path(tmp) / "output"),
                ],
            )
            async with (
                stdio_client(params) as streams,
                ClientSession(*streams) as session,
            ):
                await session.initialize()
                names = {tool.name for tool in (await session.list_tools()).tools}
                self.assertTrue(
                    {"current_project", "suggest_song_note", "propose_sections"}
                    <= names
                )
                self.assertNotIn("song_note", names)

                guidance = await session.get_prompt("workflow", {"instrument": "drums"})
                self.assertIn("BakTune", str(guidance.messages))

                async def call(name, **args):
                    response = await session.call_tool(name, args)
                    self.assertFalse(response.isError, str(response.content)[:300])
                    return response.structuredContent

                home = Path(tmp) / "Library/Application Support/BakTune"
                home.mkdir(parents=True, exist_ok=True)
                (home / "folder.txt").write_text(str(root))
                self.assertTrue(
                    (await session.call_tool("current_project", {})).isError
                )
                summary = {
                    "token": "one",
                    "locale": "ko",
                    "language": "ja-JP",
                    "id": "sample",
                    "choices": [{"selected": "C"}],
                }
                exchange({"action": "share", "summary": summary}, home)
                self.assertEqual(await call("current_project"), summary)
                row = {"first": 1, "last": 2, "bar": 1, "beat": 4, "ms": 12}
                localized = "<p>少し後ろへ <move 1> · Guitar A</p>"
                await call(
                    "propose_sections",
                    token="one",
                    sections=[row],
                    layout=localized,
                    language="ja-JP",
                )
                inbox = exchange({"action": "inbox"}, home)["reply"]
                self.assertIn('lang="ja-JP"', inbox["view"])
                self.assertIn("少し後ろへ", inbox["view"])
                self.assertIn("Guitar A", inbox["view"])
                self.assertIn("+12 ms", inbox["view"])
                await call(
                    "propose_sections",
                    token="one",
                    sections=[row],
                    layout="<p>Mismatch</p>",
                    language="en",
                )
                self.assertFalse(exchange({"action": "inbox"}, home)["reply"]["view"])
                result = await call("demo")
                self.assertIsNotNone(result)
                assert result
                self.assertEqual(result["language"], "ja-JP")
                self.assertEqual(result["locale"], "ko")
                with urlopen(result["url"], timeout=3) as response:
                    self.assertIn(b'<html lang="ko">', response.read())
                self.assertEqual(
                    exchange({"action": "inbox"}, home)["reply"]["sections"], [row]
                )
                for token, move in [("one", 0), ("old", 12)]:
                    self.assertTrue(
                        (
                            await session.call_tool(
                                "propose_sections",
                                {"token": token, "sections": [{**row, "ms": move}]},
                            )
                        ).isError
                    )
                with running({"job": "abc", "action": "analyze", "token": "one"}, home):
                    await call("request_cancel", token="one", job="abc")
                    self.assertTrue((home / "Jobs/abc.cancel").exists())
                self.assertTrue(
                    (
                        await session.call_tool(
                            "request_cancel", {"token": "one", "job": "abc"}
                        )
                    ).isError
                )
                exchange({"action": "unshare"}, home)
                self.assertTrue(
                    (await session.call_tool("current_project", {})).isError
                )
                page = (await call("inventory", compact=True))["result"][0]
                self.assertEqual(page["total"], 2)
                bass_id, kick_id = [row[0] for row in page["tracks"]]
                checked = await call("inventory", check=[bass_id, kick_id])
                self.assertEqual(
                    checked["result"][0]["files"], ["bass.wav", "kick.wav"]
                )
                listing = await session.call_tool("inventory", {})
                self.assertIn("bass.wav", str(listing.content))
                self.assertNotIn("link.wav", str(listing.content))
                args = {
                    "instrument": "bass",
                    "first": 1,
                    "last": 1,
                    "target": "bass.wav",
                    "bpm": 120,
                }
                for name in ["../outside.wav", "link.wav", str(root / "bass.wav")]:
                    response = await session.call_tool(
                        "strings", {**args, "target": name}
                    )
                    self.assertTrue(response.isError)
                result = await call("strings", **args)
                assert result is not None
                self.assertIsNone(result["url"])
                compact = await call(
                    "strings", **args, compact=True, markers=[20000, 25000]
                )
                self.assertNotIn("rank", compact)
                self.assertEqual(compact["total"], 2)
                more = await call("string_notes", id=compact["id"], offset=1)
                self.assertEqual(more["rows"], compact["rows"][1:])
                self.assertTrue(
                    (
                        await session.call_tool("string_notes", {"id": "../outside"})
                    ).isError
                )
                screen = await call("screen_drums", bpm=120, tracks={"kick": [kick_id]})
                page = await call(
                    "drum_hits", id=screen["id"], first=1, last=1, limit=1
                )
                self.assertLessEqual(len(page["rows"]), 1)
                self.assertTrue(
                    (
                        await session.call_tool(
                            "drum_hits", {"id": "../outside", "first": 1, "last": 1}
                        )
                    ).isError
                )
                for result in [
                    await call("strings", **args, variants=[{"ms": 12}]),
                    await call(
                        "review_drums",
                        bpm=120,
                        microphones=["kick.wav", "bass.wav"],
                        first=1,
                        last=1,
                        edits=[
                            [1000, 100, 300, "power"],
                            [60000, 0, 300, "linear_sum"],
                        ],
                    ),
                    await call("demo", locale="en-GB"),
                ]:
                    assert result is not None
                    with urlopen(result["url"], timeout=3) as response:
                        self.assertIn(b"BakTune", response.read())
                    with urlopen(
                        result["url"].replace("index.html?1", "01/data.js"), timeout=3
                    ) as response:
                        self.assertIn(b"const info=", response.read()[:30])
                (root / "bass.wav").touch()
                self.assertTrue(
                    (
                        await session.call_tool("string_notes", {"id": compact["id"]})
                    ).isError
                )
                (root / "kick.wav").touch()
                self.assertTrue(
                    (
                        await session.call_tool(
                            "drum_hits", {"id": screen["id"], "first": 1, "last": 1}
                        )
                    ).isError
                )
