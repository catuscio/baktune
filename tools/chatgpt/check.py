"""Unpack and exercise the local plugin with a disposable HOME via the Python SDK."""

import asyncio
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import McpError


async def check(archive: Path):
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        directory = home / "Plugin Folder"
        subprocess.run(
            ["/usr/bin/ditto", "-x", "-k", str(archive), str(directory)], check=True
        )
        config = json.loads((directory / "mcp.json").read_text())["mcpServers"][
            "baktune-demo"
        ]
        assert config.pop("type") == "stdio"
        for field in ["command", "cwd"]:
            config[field] = config[field].replace("${PLUGIN_ROOT}", str(directory))
        params = StdioServerParameters(**config, env={"HOME": str(home)})
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            names = [tool.name for tool in (await session.list_tools()).tools]
            assert names == ["demo_decisions"]

            async def review():
                result = await session.call_tool(names[0], {})
                assert not result.isError and result.structuredContent
                return result.structuredContent

            assert not (await review())["opened"]
            data = (
                home
                / "Library/Application Support/BakTune/Paper Lanterns.baktune/decisions/snapshot.json"
            )
            data.parent.mkdir(parents=True)
            hashes = json.loads((directory / "bin/paper_v1.json").read_bytes())
            saved = {}
            for i, v in [("1", "C"), ("2", "A")]:
                wet, dry = hashes[i][v]
                saved[i] = {
                    "approved": v,
                    "sha256": wet,
                    "drySha256": dry,
                    "flag": False,
                }
            state = {
                "project": "drum-tighten:example:paper-v1",
                "mode": "review",
                "schema": 2,
                "revision": 2,
                "saved": saved,
            }
            data.write_text(json.dumps(state))
            result = await review()
            assert result["selections_complete"] and [
                x["selected"] for x in result["sections"]
            ] == ["C", "A"]
            saved["1"]["flag"] = True
            data.write_text(json.dumps(state))
            assert not (await review())["selections_complete"]
            saved["1"].update(flag=False, drySha256="changed")
            data.write_text(json.dumps(state))
            assert not (await review())["selections_complete"]
            data.unlink()
            data.symlink_to(directory / "plugin.json")
            assert (await session.call_tool(names[0], {})).isError
            try:
                await session.call_tool(names[0], {"file": "not-allowed"})
            except McpError as err:
                assert err.error.code == -32602
            else:
                raise AssertionError("Expected unknown arguments to fail")
            print(
                "PASS · extracted stdio example, C/A, revisit, invalid hash, symlink, unexpected argument"
            )


if __name__ == "__main__":
    asyncio.run(check(Path(sys.argv[1]).resolve()))
