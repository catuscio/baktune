"""Read the built-in desktop example. This endpoint never accepts paths or changes."""

import json
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from agent_player import register_player


def status(home: Path) -> dict[str, Any]:
    manifest = json.loads(Path(__file__).with_name("paper_v1.json").read_bytes())
    path = home / "Paper Lanterns.baktune" / "decisions" / "snapshot.json"
    if not path.exists():
        return {"opened": False, "selections_complete": False, "sections": []}
    if path.resolve() != path or path.stat().st_size > 4_194_304:
        raise ValueError("Invalid desktop review")
    data = json.loads(path.read_bytes())
    if (
        data.get("schema") != 2
        or data.get("project") != "drum-tighten:example:paper-v1"
        or data.get("mode") != "review"
        or set(data["saved"]) != set(manifest)
    ):
        raise ValueError("Unexpected demo identity")
    sections = []
    for key, versions in manifest.items():
        row = data["saved"][key] or {}
        version = row.get("approved")
        valid = (
            version in versions
            and versions[version] == [row.get("sha256"), row.get("drySha256")]
            and not (row.get("unknown") or row.get("invalid"))
        )
        sections.append(
            {
                "section": int(key),
                "selected": version if valid else None,
                "revisit": bool(row.get("flag")),
                "needs_choice": not valid or bool(row.get("flag")),
            }
        )
    revision = data["revision"]
    if type(revision) is not int or revision < 0:
        raise ValueError("Invalid revision")
    return {
        "opened": True,
        "song": "Paper Lanterns",
        "revision": revision,
        "selections_complete": not any(r["needs_choice"] for r in sections),
        "sections": sections,
    }


def register(server: FastMCP, home: Path):
    @server.tool()
    def demo_decisions() -> dict[str, Any]:
        """Read Paper Lanterns desktop selections only. Revisit blocks delivery. This is not a dry export verification."""
        return status(home)


if __name__ == "__main__":
    app = FastMCP("BakTune Demo")
    register(app, Path.home().resolve() / "Library/Application Support/BakTune")
    register_player(app, Path.home().resolve() / "Library/Application Support/BakTune")
    app.run(transport="stdio")
