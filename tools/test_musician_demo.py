"""Paper Lanterns from a Korean musician's first listen to a dry handoff.

The fixture stands in for desktop saves. The only agent operation is a read.
The separate CLI checks exercise developer delivery, unavailable to demo MCP.
"""

import asyncio
import base64
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import wave
import zipfile
from pathlib import Path

import numpy as np
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def pcm(data):
    with wave.open(io.BytesIO(base64.b64decode(data))) as stream:
        return np.frombuffer(stream.readframes(stream.getnframes()), dtype="<i2")


def tracks(studio, section):
    source = (studio / f"{section:02}/data.js").read_text()
    info, audio = source.removeprefix("const info=").split(",audio=", 1)
    metadata = json.loads(info)
    return metadata, {
        row["key"]: data
        for row, data in zip(metadata["tracks"], json.loads(audio), strict=True)
    }


@unittest.skipUnless(os.name == "posix", "Uses a temporary Mac HOME for demo MCP")
class MusicianDemo(unittest.IsolatedAsyncioTestCase):
    async def test_first_listen_revisit_and_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            params = StdioServerParameters(
                command=sys.executable,
                args=["-Es", str(SCRIPTS / "desktop_review.py")],
                cwd=home,
                env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
            )
            async with (
                asyncio.timeout(60),
                stdio_client(params) as streams,
                ClientSession(*streams) as client,
            ):
                await client.initialize()
                self.assertEqual(
                    {tool.name for tool in (await client.list_tools()).tools},
                    {"demo_decisions"},
                )
                await self.exercise(client, home)

    async def exercise(self, client, home):
        demo = home / "합주 예제/paper-v1"
        snapshot = (
            home
            / "Library/Application Support/BakTune/Paper Lanterns.baktune/decisions/snapshot.json"
        )
        release = home / "release"
        plan = demo / "plan.json"

        async def run(script, *args, blocked=False):
            result = await asyncio.to_thread(
                subprocess.run,
                [sys.executable, "-Es", SCRIPTS / script, *args],
                cwd=home,
                env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
                capture_output=True,
                text=True,
                timeout=20,
            )
            if blocked:
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("approval", result.stderr)
                self.assertFalse(release.exists())
            else:
                self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout

        async def feedback():
            before = snapshot.read_bytes() if snapshot.exists() else None
            result = await client.call_tool("demo_decisions", {})
            self.assertFalse(result.isError, str(result.content)[:300])
            self.assertEqual(
                snapshot.read_bytes() if snapshot.exists() else None, before
            )
            return result.structuredContent or {}

        await run("demo.py", demo, "--locale", "ko")
        first = await feedback()
        self.assertFalse(first["selections_complete"])
        self.assertEqual(first["sections"], [])
        self.assertFalse(snapshot.exists())

        spec = json.loads(plan.read_text())
        saved = {"1": None, "2": None}
        state = {
            "schema": 2,
            "mode": "review",
            "project": spec["project"],
            "saved": saved,
            "revision": 0,
        }
        snapshot.parent.mkdir(parents=True)
        snapshot.with_name("write.lock").touch()  # Created on the first desktop save.

        def player_fixture(section, version, revisit=False):
            # Use the generated listening and microphone hashes, independently
            # checked against the desktop manifest by demo_decisions.
            info, _ = tracks(demo / "studio", section)
            previous = saved[str(section)] or {}
            row = {
                "approved": version,
                "flag": revisit,
                "sha256": next(
                    t["sha256"] for t in info["tracks"] if t["key"] == version
                ),
                "drySha256": info["dryHashes"][version],
            }
            event = dict(
                row,
                before=previous.get("approved"),
                beforeSha256=previous.get("sha256"),
            )
            saved[str(section)] = dict(
                row, history=[*previous.get("history", []), event]
            )
            state["revision"] = sum(
                len((entry or {}).get("history", [])) for entry in saved.values()
            )
            state["last"] = section
            snapshot.write_text(json.dumps(state))

        player_fixture(1, "C")
        partial = await feedback()
        self.assertEqual([s["selected"] for s in partial["sections"]], ["C", None])
        self.assertFalse(partial["selections_complete"])
        build = ("delivery.py", "build", plan, snapshot, release)
        await run(*build, blocked=True)

        player_fixture(2, "A")
        player_fixture(1, "C", revisit=True)
        flagged = await feedback()
        self.assertFalse(flagged["selections_complete"])
        self.assertEqual(
            [s["needs_choice"] for s in flagged["sections"]], [True, False]
        )
        self.assertTrue(flagged["sections"][0]["revisit"])
        await run(*build, blocked=True)

        player_fixture(1, "C")
        complete = await feedback()
        self.assertEqual(complete["revision"], 4)
        self.assertTrue(complete["selections_complete"])
        self.assertEqual([s["selected"] for s in complete["sections"]], ["C", "A"])
        self.assertFalse(release.exists())

        await run(*build)
        archive = release / "Drums.zip"
        await run(
            "delivery.py",
            "verify",
            release / "Drums/group.json",
            archive,
            "--receipt",
            release / "receipt.json",
        )
        with zipfile.ZipFile(archive) as package:
            self.assertEqual(package.namelist(), [s["name"] for s in spec["sources"]])
            self.assertEqual(len(package.namelist()), 4)
        for source in spec["sources"]:
            original = (demo / source["file"]).read_bytes()
            self.assertEqual(hashlib.sha256(original).hexdigest(), source["sha256"])

        await run("final_player.py", plan, release, home / "listen")
        for section in (1, 2):
            info, preview = tracks(demo / "studio", section)
            final_info, final = tracks(home / "listen", section)
            self.assertEqual(set(preview), {"A", "B", "C", "guitar", "bass"})
            self.assertEqual(set(final), {"B", "guitar", "bass"})
            for name in ("guitar", "bass"):
                # The final mix recalculates shared headroom and requantizes to PCM16.
                expected = pcm(preview[name]) * (final_info["gain"] / info["gain"])
                self.assertGreater(np.max(np.abs(expected)), 0)
                np.testing.assert_allclose(pcm(final[name]), expected, rtol=0, atol=1)
            if section == 1:
                self.assertEqual(info["localCuts"][0][2], -26)
                self.assertEqual(info["alternatives"]["C"]["cuts"][0][2], -13)
