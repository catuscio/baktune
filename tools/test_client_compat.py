"""Launch the installed profile command through MCP without AI accounts."""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
import wave
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.name == "posix", "The Mac launcher needs Bash")
class ClientProfiles(unittest.IsolatedAsyncioTestCase):
    async def test_launcher_switches_between_demo_and_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve() / "박튠 테스트"
            home.mkdir()
            support = home / "Library/Application Support"
            app = support / "BakTune"
            folder = home / "합성 녹음"
            folder.mkdir()
            env = {"HOME": str(home), "PATH": "/usr/bin:/bin"}

            def install(mode):
                subprocess.run(
                    [
                        sys.executable,
                        "-Es",
                        "tools/connect.py",
                        mode,
                        "codex",
                        "claude",
                        "desktop",
                    ],
                    cwd=ROOT,
                    env=env,
                    check=True,
                    timeout=20,
                )
                # CI may use a virtual environment outside of the checkout.
                runtime = home / "test release"
                if not runtime.exists():
                    runtime.mkdir()
                    (runtime / ".venv").symlink_to(sys.prefix)
                    (runtime / "scripts").symlink_to(ROOT / "scripts")
                (app / "active").write_text(str(runtime))

            await asyncio.to_thread(install, "--demo")
            profiles = [
                tomllib.loads((home / ".codex/config.toml").read_text())["mcp_servers"],
                json.loads((home / ".claude.json").read_text())["mcpServers"],
                json.loads((support / "Claude/claude_desktop_config.json").read_text())[
                    "mcpServers"
                ],
            ]
            hashes = json.loads((ROOT / "scripts/paper_v1.json").read_bytes())
            snapshot = app / "Paper Lanterns.baktune/decisions/snapshot.json"
            snapshot.parent.mkdir(parents=True)
            state = {
                "project": "drum-tighten:example:paper-v1",
                "schema": 2,
                "mode": "review",
                "revision": 2,
                "saved": {
                    k: {
                        "approved": v,
                        "sha256": hashes[k][v][0],
                        "drySha256": hashes[k][v][1],
                    }
                    for k, v in (("1", "C"), ("2", "A"))
                },
            }
            snapshot.write_text(json.dumps(state))
            for profile in profiles:
                params = StdioServerParameters(**profile["baktune"], env=env, cwd=home)
                async with (
                    asyncio.timeout(40),
                    stdio_client(params) as streams,
                    ClientSession(*streams) as session,
                ):
                    await session.initialize()
                    self.assertEqual(
                        [t.name for t in (await session.list_tools()).tools],
                        ["demo_decisions"],
                    )
                    read = await session.call_tool("demo_decisions", {})
                    self.assertFalse(read.isError)
                    data = read.structuredContent or {}
                    self.assertTrue(data["selections_complete"])
                    self.assertEqual(
                        [x["selected"] for x in data["sections"]], ["C", "A"]
                    )
            with wave.open(str(folder / "테스트.wav"), "wb") as audio:
                audio.setparams((1, 3, 48000, 0, "NONE", ""))
                audio.writeframes(bytes(1440))
            await asyncio.to_thread(install, str(folder))
            params = StdioServerParameters(**profiles[0]["baktune"], env=env, cwd=home)
            async with (
                asyncio.timeout(40),
                stdio_client(params) as streams,
                ClientSession(*streams) as session,
            ):
                await session.initialize()
                listing = await session.call_tool("inventory", {})
                self.assertFalse(listing.isError)
                self.assertEqual(
                    (listing.structuredContent or {})["result"],
                    [
                        {
                            "file": "테스트.wav",
                            "frames": 480,
                            "rate": 48000,
                            "channels": 1,
                            "format": "PCM_24",
                        }
                    ],
                )
            self.assertEqual(json.loads(snapshot.read_text()), state)
