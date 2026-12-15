"""Check the staged installation before changing any user settings."""

import asyncio
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def probe():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        song = home / "빈 곡"
        song.mkdir()
        params = StdioServerParameters(
            command=sys.executable,
            args=[
                "-Es",
                "scripts/mcp_server.py",
                "--root",
                str(song),
                "--output",
                str(home / "out"),
            ],
            env={"HOME": str(home)},
        )
        async with (
            asyncio.timeout(45),
            stdio_client(params) as streams,
            ClientSession(*streams) as session,
        ):
            await session.initialize()
            result = await session.call_tool("inventory", {})
            if result.isError:
                raise RuntimeError("MCP inventory failed")
            demo = await session.call_tool("demo_decisions", {})
            if (
                demo.isError
                or not demo.structuredContent
                or demo.structuredContent.get("opened") is not False
            ):
                raise RuntimeError("MCP demo check failed")


if __name__ == "__main__":
    asyncio.run(probe())
