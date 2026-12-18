"""Check the staged installation before changing any user settings."""

import asyncio
import os
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def probe(*, demo=False):
    # Exercise the selected connection in isolation. Never pass the musician's
    # folder (or its filenames) to the synthetic MCP test.
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        song = home / "빈 곡"
        song.mkdir()
        params = StdioServerParameters(
            command=sys.executable,
            args=["-EsB", "scripts/desktop_review.py"]
            if demo
            else [
                "-EsB",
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
            tool = "demo_decisions" if demo else "inventory"
            result = await session.call_tool(tool, {})
            if result.isError or (
                demo and (result.structuredContent or {}).get("opened") is not False
            ):
                raise RuntimeError(f"MCP {tool} check failed")


def song_status(
    folder: Path, expected: str | None = None, count: str | None = None
) -> str:
    """Check the approved directory again after staging, before changing settings."""
    from projects import scan

    def matches():
        stamp = folder.stat()
        return not folder.is_symlink() and (
            expected is None or expected == f"{stamp.st_dev}:{stamp.st_ino}"
        )

    try:
        if not matches():
            return "changed"
        tracks = scan(folder)["tracks"]
        if not matches() or (count is not None and str(len(tracks)) != count):
            return "changed"
    except (FileNotFoundError, NotADirectoryError):
        return "changed"
    except (ValueError, OSError):
        return "unreadable"
    if not tracks:
        return "empty"
    if not any(track["frames"] for track in tracks):
        return "invalid"
    return "ready" if any(track["eligible"] for track in tracks) else "analysis"


if __name__ == "__main__":
    choice = sys.argv[1] if len(sys.argv) > 1 else None
    asyncio.run(probe(demo=choice == "--demo"))
    if choice and choice not in {"--demo", "--update", "--connect"}:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
        state = song_status(
            Path(choice),
            os.environ.get("BAKTUNE_SONG_ID"),
            os.environ.get("BAKTUNE_SONG_COUNT"),
        )
        if state not in {"ready", "analysis"}:
            raise SystemExit(f"BAKTUNE_SONG_{state}")
        if state == "analysis":
            print("BAKTUNE_SONG_analysis")
