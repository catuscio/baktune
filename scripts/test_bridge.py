"""Run a real stdio client and server against disposable recordings."""

import sys
import tempfile
import unittest
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.request import urlopen

import numpy as np
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from project_link import exchange, running
from studio import audio_io


@asynccontextmanager
async def connect(root: Path):
    params = StdioServerParameters(
        command=sys.executable,
        env={"HOME": str(root.parent)},
        args=[
            str(Path(__file__).with_name("mcp_server.py").resolve()),
            "--root",
            str(root),
            "--output",
            str(root.parent / "output"),
        ],
    )
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        await session.initialize()
        yield session


class SessionTest(unittest.IsolatedAsyncioTestCase):
    async def test_independent_performances_and_repeated_roles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "input"
            root.mkdir()
            rate = 24000
            x = np.zeros(rate * 2)
            x[6000:9000] = 0.2 * np.sin(np.arange(3000) * 0.23)
            names = []
            for i in range(39):
                name = f"任意-{i}.wav"
                data = np.column_stack([x, -x]) if i in (0, 3) else np.roll(x, i)
                audio_io.write(root / name, data, rate, subtype="PCM_24")
                names.append(name)
            async with connect(root) as session:
                args = {
                    "target": names[0],
                    "linked": names[1:14],
                    "backing": {f"take-{i}": name for i, name in enumerate(names[14:])},
                    "reference": "take-0",
                    "first": 1,
                    "last": 1,
                    "bpm": 120,
                    "compact": True,
                }
                for instrument in ("guitar", "bass"):
                    answer = await session.call_tool(
                        "strings", {**args, "instrument": instrument}
                    )
                    self.assertFalse(answer.isError, str(answer.content)[:240])
                    assert answer.structuredContent is not None
                    self.assertGreater(answer.structuredContent["total"], 0)
                screen = await session.call_tool(
                    "screen_drums",
                    {
                        "bpm": 120,
                        "tracks": {
                            "kick": names[1:3],
                            "room": names[3:5],
                            "vocal": names[5:6],
                        },
                    },
                )
                self.assertFalse(screen.isError)
                assert screen.structuredContent is not None
                pairs = {tuple(r[:2]) for r in screen.structuredContent["polarity"]}
                self.assertTrue(
                    {("kick1", "kick2"), ("kick2", "room1.R"), ("kick1", "room2")}
                    <= pairs
                )
                invalid = await session.call_tool(
                    "review_drums",
                    {
                        "bpm": 120,
                        "microphones": [names[0]],
                        "backing": {"same": names[0]},
                        "first": 1,
                        "last": 1,
                        "edits": [[600, 10, 100, "half"], [24000, 0, 100, "half"]],
                    },
                )
                self.assertTrue(invalid.isError)

    async def test_inventory_pagination(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "input"
            root.mkdir()
            names = [f"track-{i:03}.wav" for i in range(129)]
            for name in names:
                audio_io.write(root / name, np.zeros(48), 48000, subtype="PCM_24")
            async with connect(root) as session:
                tools = (await session.list_tools()).tools
                inventory = next(t for t in tools if t.name == "inventory")
                help_text = inventory.description or ""
                self.assertIn("compact=true", help_text)
                self.assertIn("offset >= 0", help_text)
                self.assertRegex(help_text, r"1[-–]128\b")
                self.assertIn("default 32", help_text)

                async def page(**args):
                    response = await session.call_tool(
                        "inventory", {"compact": True, **args}
                    )
                    self.assertFalse(response.isError)
                    assert response.structuredContent
                    return response.structuredContent["result"][0]

                self.assertEqual(len((await page())["tracks"]), 32)
                self.assertEqual(len((await page(limit=1))["tracks"]), 1)
                first = await page(limit=128)
                self.assertEqual((first["total"], first["next"]), (129, 128))
                last = await page(offset=first["next"], limit=128)
                self.assertIsNone(last["next"])
                self.assertEqual(
                    [t[1] for t in first["tracks"] + last["tracks"]], names
                )
                for args in ({"limit": 0}, {"limit": 129}, {"offset": -1}):
                    with self.subTest(args=args):
                        response = await session.call_tool(
                            "inventory", {"compact": True, **args}
                        )
                        self.assertTrue(response.isError)

    async def test_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "input"
            root.mkdir()
            x = np.zeros(88200)
            x[20000:30000] = np.sin(np.arange(10000) * 0.12) * 0.3
            for p in [root / "kick.wav", root / "bass.wav", Path(tmp) / "outside.wav"]:
                audio_io.write(p, x, 44100, subtype="PCM_24")
            (root / "link.wav").symlink_to(Path(tmp) / "outside.wav")
            async with connect(root) as session:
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
                # A pickup close to the downbeat must survive a cached regrid.
                rows = []
                for grid in (
                    {"downbeat_sec": 0.48},
                    {"downbeat_frame": 21168, "tempo_changes": ["1:120:4/4"]},
                ):
                    report = await call(
                        "screen_drums", bpm=120, tracks={"kick": [kick_id]}, **grid
                    )
                    result = await call("drum_hits", id=report["id"], first=1, last=1)
                    rows.append(result["rows"])
                self.assertEqual(rows[0], rows[1])
                self.assertLess(float(rows[0][0][0]), 0.48)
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
