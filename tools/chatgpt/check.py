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
from mcp.types import TextContent


def check_transport(directory: Path, home: Path):
    # An overlong line must be discarded in full, including a valid JSON suffix.
    lines = [
        b"{",
        b'{"method":"notifications/initialized"}',
        b" " * (1024 * 1024 + 1) + b'{"id":0,"method":"ping"}',
        b'{"id":"ok","method":"ping"}',
        b'{"id":2,"method":"unsupported"}',
        b'{"id":3,"method":"initialize","params":{"protocolVersion":"2025-03-26"}}',
        b'{"id":4,"method":"initialize","params":{"protocolVersion":"unknown"}}',
    ]
    output = subprocess.run(
        [directory / "bin/BakTuneDemo"],
        env={"HOME": str(home)},
        cwd=directory,
        input=b"\n".join(lines),
        stdout=subprocess.PIPE,
        check=True,
        timeout=10,
    ).stdout
    replies = [json.loads(line) for line in output.splitlines()]
    assert [r["id"] for r in replies] == ["ok", 2, 3, 4]
    assert replies[0] == {"id": "ok", "jsonrpc": "2.0", "result": {}}
    assert replies[1]["error"]["code"] == -32601
    assert replies[2]["result"]["protocolVersion"] == "2025-03-26"
    assert replies[3]["result"]["protocolVersion"] == "2025-11-25"


async def check(archive: Path):
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        directory = home / "Plugin Folder"
        subprocess.run(
            ["/usr/bin/ditto", "-x", "-k", str(archive), str(directory)], check=True
        )
        check_transport(directory, home)
        config = json.loads((directory / "mcp.json").read_text())["mcpServers"][
            "baktune-demo"
        ]
        assert config.pop("type") == "stdio"
        for field in ["command", "cwd"]:
            config[field] = config[field].replace("${PLUGIN_ROOT}", str(directory))
        params = StdioServerParameters(**config, env={"HOME": str(home)})
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            names = [tool.name for tool in tools]
            assert names == ["demo_decisions"]
            assert tools[0].annotations and tools[0].annotations.readOnlyHint

            async def review():
                result = await session.call_tool(names[0], {})
                assert not result.isError and result.structuredContent
                (content,) = result.content
                assert isinstance(content, TextContent)
                assert json.loads(content.text) == result.structuredContent
                return result.structuredContent

            async def rejected():
                result = await session.call_tool(names[0], {})
                assert result.isError and not result.structuredContent
                (content,) = result.content
                assert isinstance(content, TextContent)
                assert (
                    content.text == "Reopen the BakTune example to check your choices."
                )

            assert await review() == {
                "opened": False,
                "selections_complete": False,
                "sections": [],
            }
            data = (
                home
                / "Library/Application Support/BakTune/Paper Lanterns.baktune/decisions/snapshot.json"
            )
            data.parent.mkdir(parents=True)
            manifest = directory / "bin/paper_v1.json"
            hashes = json.loads(manifest.read_bytes())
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
            complete = json.dumps(state)
            data.write_text(complete)
            result = await review()
            assert result["selections_complete"] and [
                x["selected"] for x in result["sections"]
            ] == ["C", "A"]
            for change in [
                {"flag": True},
                {"sha256": "changed"},
                {"drySha256": "changed"},
                {"invalid": True},
                {"unknown": True},
                {"approved": "X"},
                None,
            ]:
                row = {**saved["1"], **change} if change else None
                data.write_text(json.dumps({**state, "saved": {**saved, "1": row}}))
                result = await review()
                assert not result["selections_complete"]
                revisit = change == {"flag": True}
                assert result["sections"][0] == {
                    "section": 1,
                    "selected": "C" if revisit else None,
                    "revisit": revisit,
                    "needs_choice": True,
                }
            for change in [
                {"project": "other"},
                {"mode": "edit"},
                {"schema": 3},
                {"revision": -1},
                {"saved": {"1": None, "3": None}},
                {"saved": {**saved, "1": {"flag": "false"}}},
            ]:
                data.write_text(json.dumps({**state, **change}))
                await rejected()
            data.write_text("{")
            await rejected()
            data.write_text(complete.ljust(4 * 1024 * 1024))
            assert (await review())["selections_complete"]
            with data.open("a") as f:
                f.write(" ")
            await rejected()
            data.write_text(complete)
            manifest.write_text("{}")
            await rejected()
            manifest.write_text(json.dumps(hashes))
            assert (await review())["selections_complete"]

            # Both links lead to a valid snapshot. Only their paths are unsafe.
            other = data.rename(home / "other.json")
            data.symlink_to(other)
            await rejected()
            data.unlink()
            other.rename(data)
            moved = data.parent.rename(home / "moved")
            data.parent.symlink_to(moved, target_is_directory=True)
            await rejected()
            try:
                await session.call_tool(names[0], {"file": "not-allowed"})
            except McpError as err:
                assert err.error.code == -32602
            else:
                raise AssertionError("Expected unknown arguments to fail")
            print(
                "PASS · extracted stdio example, protocol, C/A, revisit, hashes, "
                "size limits, invalid snapshots, symlinks, unexpected argument"
            )


if __name__ == "__main__":
    asyncio.run(check(Path(sys.argv[1]).resolve()))
