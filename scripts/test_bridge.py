"""Run a real stdio client and server against disposable recordings."""

import sys
import tempfile
import unittest
from pathlib import Path
from urllib.request import urlopen

import numpy as np
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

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
                self.assertEqual(len((await session.list_tools()).tools), 5)

                guidance = await session.get_prompt("workflow", {"instrument": "drums"})
                self.assertIn("BakTune", str(guidance.messages))

                async def call(name, **args):
                    response = await session.call_tool(name, args)
                    self.assertFalse(response.isError, str(response.content)[:300])
                    return response.structuredContent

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
                await call("screen_drums", bpm=120, tracks={"kick": ["kick.wav"]})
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
                    await call("demo"),
                ]:
                    assert result is not None
                    with urlopen(result["url"], timeout=3) as response:
                        self.assertIn(b"BakTune", response.read())
                    with urlopen(
                        result["url"].replace("index.html?1", "01/data.js"), timeout=3
                    ) as response:
                        self.assertIn(b"const info=", response.read()[:30])
