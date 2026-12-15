"""Expire previous stdio sessions when the musician changes installations."""

from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP


class PairedMCP(FastMCP):
    def __init__(
        self,
        name: str,
        *,
        home: Path,
        folder: Path | None,
        instructions: str,
        runtime: Path | None = None,
    ):
        super().__init__(name, instructions=instructions)
        self._runtime_dir = runtime or Path(__file__).resolve().parents[1]
        self._home_dir = home
        self._song_scope = str(folder) if folder else ""
        self._installed_runtime = self._runtime_dir.parent == home

    def _ensure_current(self):
        if not self._installed_runtime:
            # The developer CLI uses an explicit root without installer state.
            return
        for key, expected in (
            ("active", str(self._runtime_dir)),
            ("folder.txt", self._song_scope),
        ):
            marker = self._home_dir / key
            try:
                if not marker.is_symlink() and marker.read_text() == expected:
                    continue
            except OSError:
                pass
            raise ValueError("BakTune connection changed. Restart the AI app.")

    async def call_tool(self, name: str, arguments: dict[str, Any]):
        self._ensure_current()
        result = await super().call_tool(name, arguments)
        self._ensure_current()
        return result
