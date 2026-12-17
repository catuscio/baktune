"""Exercise the local desktop ↔ MCP boundary using synthetic tracks only."""

import asyncio
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


@unittest.skipUnless(os.name == "posix", "Desktop projects need POSIX file locks")
class Handoff(unittest.IsolatedAsyncioTestCase):
    async def test_shared_proposal_to_musician_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            env = {"HOME": str(home), "PATH": "/usr/bin:/bin"}
            async with asyncio.timeout(60):
                seed = await asyncio.create_subprocess_exec(
                    sys.executable,
                    "-Es",
                    SCRIPTS / "demo.py",
                    home / "demo",
                    cwd=home,
                    env=env,
                    stdout=asyncio.subprocess.DEVNULL,
                )
                self.assertEqual(await seed.wait(), 0)
                folder = home / "demo/raw"
                support = home / "Library/Application Support/BakTune"
                support.mkdir(parents=True)
                (support / "folder.txt").write_text(str(folder))
                worker = await asyncio.create_subprocess_exec(
                    sys.executable,
                    "-Es",
                    SCRIPTS / "desktop_worker.py",
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    limit=16 * 1024 * 1024,
                    cwd=home,
                    env=env,
                )
                try:
                    params = StdioServerParameters(
                        command=sys.executable,
                        args=["-Es", str(SCRIPTS / "mcp_server.py")],
                        cwd=home,
                        env=env,
                    )
                    async with (
                        stdio_client(params) as streams,
                        ClientSession(*streams) as client,
                    ):
                        await client.initialize()
                        await self.exercise(
                            client, worker, folder, home / "Test.baktune"
                        )
                finally:
                    if worker.returncode is None:
                        worker.terminate()
                    await worker.wait()

    async def exercise(self, client, worker, folder, project):
        async def desktop(action, *, blocked=False, **args):
            row = {"action": action, "project": str(project), **args}
            worker.stdin.write(json.dumps(row).encode() + b"\n")
            await worker.stdin.drain()
            result = json.loads(await worker.stdout.readline())
            self.assertEqual("error" in result, blocked, str(result.get("error")))
            return result

        async def mcp(name, **args):
            result = await client.call_tool(name, args)
            self.assertFalse(result.isError, str(result.content)[:250])
            return result.structuredContent or {}

        full = (await client.get_prompt("workflow")).messages
        for instrument in ("band", "drums", "guitar", "bass"):
            prompt = await client.get_prompt("workflow", {"instrument": instrument})
            if instrument == "band":
                self.assertEqual(prompt.messages, full)
            text = prompt.messages[0].content
            self.assertEqual(text.type, "text")
            if text.type == "text":
                self.assertIn("Never infer approval", text.text)
                self.assertIn("## Reading the result", text.text)
                for title in ("Drums", "Guitar", "Bass"):
                    self.assertEqual(
                        f"## {title}\n" in text.text,
                        instrument in ("band", title.lower()),
                    )

        def fingerprints():
            return {
                p.name: hashlib.sha256(p.read_bytes()).digest()
                for p in folder.glob("*.wav")
            }

        originals = fingerprints()
        listing = await mcp("inventory")
        self.assertEqual({t["file"] for t in listing["result"]}, set(originals))
        files = (await desktop("scan", folder=str(folder)))["tracks"]
        ids = [t["id"] for t in files]
        roles = dict(zip(ids, ("kick", "snare", "oh", "oh"), strict=True))
        state = await desktop(
            "create", folder=str(folder), bpm=120, microphones=ids, roles=roles
        )
        analysis = await desktop("analyze")
        summary = {
            "token": "before",
            "locale": "en",
            "language": "en-US",
            "id": state["id"],
            "revision": state["revision"],
            "bpm": 120,
            "choices": [],
            "complete": False,
            "analysis": analysis["candidates"][:32],
        }
        await desktop("share", summary=summary)
        status = await desktop("share_status")
        self.assertEqual(status["project"], str(project))
        self.assertEqual(status["token"], "before")
        self.assertFalse(status["seen"])
        shared = await mcp("current_project")
        self.assertEqual(shared, summary)
        self.assertNotIn(str(folder), json.dumps(shared))
        self.assertTrue((await desktop("share_status"))["seen"])
        moves = [
            {"first": 1, "last": 2, "bar": 1, "beat": 4, "ms": -76},
            {"first": 3, "last": 4, "bar": 3, "beat": 3, "ms": 19},
        ]
        pending = await mcp(
            "propose_sections",
            token=shared["token"],
            sections=moves,
            layout="<p>Snare <move 1> Kick <move 2></p>",
        )
        self.assertTrue(pending["pending_user_review"])
        reply = (await desktop("inbox"))["reply"]
        self.assertEqual(reply["sections"], moves)
        self.assertIn("-76 ms", reply["view"])
        self.assertIn("+19 ms", reply["view"])
        view = await desktop(
            "song_prepare", sections=reply["sections"], revision=state["revision"]
        )
        self.assertEqual(await desktop("share_status"), {})
        self.assertTrue((await client.call_tool("current_project", {})).isError)
        self.assertFalse(await desktop("inbox", token="before"))
        for action in ("song_save", "song_export"):
            self.assertTrue(
                (await client.call_tool(action, {"review": view["review"]})).isError
            )
        self.assertFalse((await desktop("song_open"))["complete"])

        # Only the separate desktop client supplies synthetic musician decisions.
        choices = []
        for section, code in ((1, "C"), (2, "A")):
            req = {"review": view["review"], "revision": view["revision"]}
            await desktop(
                "share",
                review=view["review"],
                reviewRevision=view["revision"],
                summary={
                    **summary,
                    "token": f"temp-{section}",
                    "revision": view["projectRevision"],
                },
            )
            self.assertEqual((await mcp("current_project"))["token"], f"temp-{section}")
            await desktop("song_export", blocked=True, **req)
            data = await desktop("song_data", section=section, **req)
            self.assertTrue(data["audio"])
            pick = {
                "approved": code,
                "sha256": view["player"]["hashes"][str(section)][code],
                "drySha256": data["info"]["dryHashes"][code],
                "flag": False,
            }
            event = {
                **pick,
                "before": None,
                "beforeSha256": None,
                "at": "2026-01-01T00:00:00Z",
            }
            view = await desktop(
                "song_save",
                section=section,
                **req,
                row={**pick, "unknown": False, "history": [event]},
            )
            self.assertEqual(await desktop("share_status"), {})
            self.assertTrue((await client.call_tool("current_project", {})).isError)
            await desktop(
                "share",
                blocked=True,
                review=view["review"],
                reviewRevision=req["revision"],
                summary={
                    **summary,
                    "token": "stale-view",
                    "revision": view["projectRevision"],
                },
            )
            choices.append(
                {
                    "section": str(section),
                    "selected": view["saved"][str(section)]["approved"],
                }
            )

        self.assertTrue(view["complete"])
        await desktop(
            "share",
            summary={
                **summary,
                "token": "after",
                "choices": choices,
                "revision": view["projectRevision"],
                "complete": True,
            },
        )
        stale = await client.call_tool(
            "propose_sections", {"token": "before", "sections": moves}
        )
        self.assertTrue(stale.isError)
        self.assertIsNone((await desktop("inbox"))["reply"])
        self.assertEqual(
            [c["selected"] for c in (await mcp("current_project"))["choices"]],
            ["C", "A"],
        )
        await desktop("unshare", blocked=True, token="before")
        self.assertEqual((await mcp("current_project"))["token"], "after")
        await desktop("unshare", token="after")
        self.assertTrue((await client.call_tool("current_project", {})).isError)
        result = await desktop(
            "song_export", review=view["review"], revision=view["revision"]
        )
        self.assertTrue(result["verified"])
        self.assertTrue((Path(result["export"]) / "Drums.zip").is_file())
        self.assertEqual(fingerprints(), originals)
