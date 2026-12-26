"""An installed stdio connection starts with no recording access."""

import asyncio
import contextlib
import json
import secrets
import shutil
from pathlib import Path
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import StrictBool

from agent_player import launch_env, paired_binary, register_player
from connection import SUPPORT, active, progress, reporting
from core.tracks import suggest_role
from desktop_review import register as register_example
from live_review import measuring, take_arguments
from local_agent import PairedMCP
from mcp_server import bridge
from models import registry
from session_guidance import GUIDE, GuideTopic, controls
from session_setup import beat_settings, retire_estimate, suggest
from tempo_estimate import Estimate, estimate
from track_index import TrackIndex

RUNTIME = Path(__file__).resolve().parents[1]
GUIDANCE = (
    """Use BakTune only. If unavailable, help reconnect it. Never fall back to a DAW.
Only on explicit requests to send product feedback, use prepare_feedback with a short plain summary. Never include chat, paths, names, email or logs. Never claim delivery.
Do not request uploads or paste local paths.\n"""
    + GUIDE
)


async def open_feedback(home: Path, message: str) -> None:
    """Pass the draft over stdin to the verified app, outside any song scope."""
    env = launch_env(RUNTIME, home)
    env.pop("BAKTUNE_AGENT_RUNTIME", None)
    proc = await asyncio.create_subprocess_exec(
        str(paired_binary(RUNTIME)),
        "--feedback-draft",
        cwd=home,
        env=env,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    ready = False
    try:
        assert proc.stdin and proc.stdout
        proc.stdin.write(message.encode())
        await proc.stdin.drain()
        proc.stdin.close()
        async with asyncio.timeout(15):
            ready = await proc.stdout.readline() == b"DRAFT_READY\n"
        if not ready:
            raise ValueError("Reopen BakTune to review feedback.")
    finally:
        if not ready and proc.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                proc.terminate()
            await proc.wait()


async def choose_native(home: Path) -> Path | None:
    """The installed app supplies the selection. The agent cannot submit a path."""
    binary = paired_binary(RUNTIME)
    proc = await asyncio.create_subprocess_exec(
        str(binary),
        "--choose-song",
        cwd=home,
        env=launch_env(RUNTIME, home),
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        async with asyncio.timeout(180):
            output, _ = await proc.communicate()
    finally:
        if proc.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                proc.terminate()
            await proc.wait()
    if proc.returncode:
        raise ValueError("Reopen BakTune to check the folder picker.")
    result = json.loads(output)
    if result == {"cancelled": True}:
        return None
    if result.get("issue"):
        raise ValueError("Choose a dedicated local folder containing one song's WAVs.")
    folder = Path(result["selected"])
    if not folder.is_absolute() or folder.resolve() != folder:
        raise ValueError("Select the original folder.")
    stamp = folder.stat()
    if result["identity"] != f"{stamp.st_dev}:{stamp.st_ino}":
        raise ValueError("That folder changed. Choose it again.")
    return folder


def _pack_status() -> dict[str, Any]:
    """Read only the fixed local catalog. Never forward paths or diagnostics."""
    try:
        before = registry.snapshot()
        listing = registry.listing()
        if registry.snapshot() != before:
            return {"status": "unavailable"}
    except (OSError, ValueError, RuntimeError):
        return {"status": "unavailable"}

    rows = {item["key"]: item for item in listing["packs"]}
    supported = listing["supported"]
    ready = supported and rows["runtime"]["state"] == "installed"
    files = {}
    for key in registry.PACKS:
        item = rows[key]
        entry = {
            "state": item["state"],
            "download": item["download"],
            "available": ready and item["state"] == "installed",
        }
        if key != "runtime":
            entry["enabled"] = item["enabled"]
        files[key] = entry
    modes = {
        key: {
            "enabled": listing["modes"][key],
            "available": all(files[k]["available"] for k in registry.dependencies(key)),
        }
        for key in registry.MODES
    }
    return {"supported": supported, "files": files, "modes": modes}


def _measure_tempo(index):
    settings = beat_settings()
    try:
        result = estimate(index)
    except (OSError, RuntimeError, ValueError, ArithmeticError):
        # A failed pulse check must not prevent manual setup.
        return Estimate(), settings[0]
    if settings != beat_settings() or not registry.models_match(
        result.summary(), "beats", settings[0], cached=False
    ):
        # Drop results that straddle a change, even when the user switched back.
        return Estimate(), None
    retry = result.evidence and result.evidence.get("status") == "dsp_fallback"
    return result, None if retry else settings[0]


class Conversation(FastMCP):
    """Keep the tool list stable even in clients that cache it on startup."""

    def __init__(self, home: Path, catalog: FastMCP):
        super().__init__("BakTune", instructions=GUIDANCE)
        self.home = home
        self.catalog = catalog
        self.session: Path | None = None
        self.selected: PairedMCP | None = None
        self.mode = "unselected"
        self.tempo = Estimate()
        self.tempo_index: TrackIndex | None = None
        self.tempo_key: tuple | None = None
        self.switch = asyncio.Lock()

        @self.tool()
        async def prepare_feedback(message: str) -> dict[str, str]:
            """Only when explicitly asked to share product feedback. Open an editable local draft without choosing a song. Summarize the experience only. No chat transcripts, identifiers, paths or contact info. Only the musician can send."""
            await open_feedback(self.home, message)
            return {
                "status": "draft_ready",
                "next_step": "Review in BakTune. Nothing sent.",
            }

        @self.tool()
        async def choose_recordings(
            source: Literal["folder", "example", "disconnect"] = "folder",
        ) -> dict[str, Any]:
            """Start or change songs using the Mac picker. No paths. Cancel preserves previous scope. Returns role hints and a local tempo estimate. Saving or opening a matching ready project automatically links its summary to this connection. Prefer the musician's BPM, else use a suggested tempo, ask once for ambiguous, conflicted or unknown. Use inventory(compact=true,offset=next) for more. Disconnect revokes access."""
            return await self.choose(source)

        @self.tool()
        def connection_status(
            guide: GuideTopic | None = None,
            language: Literal["ko", "en"] = "en",
            include_packs: StrictBool = False,
        ) -> dict[str, Any]:
            """Check the connection or explain BakTune controls, shortcuts and privacy. Use guide='packs' for download and setup help, language='ko' or 'en'. Only when asked about local installation or activation, pass include_packs=true to verify pack files and settings. Availability means prerequisites are present. See model_evidence for actual use. No picker, song access, downloads, setting changes or inference."""
            result: dict[str, Any] = {"mode": self.mode}
            if guide:
                result["guide"] = controls(guide, language)
            if include_packs:
                result["packs"] = _pack_status()
            return result

        @self.tool()
        async def suggest_setup(
            instrument: Literal["drums", "guitar", "bass"],
            recordings: list[str],
            bpm: float | None = None,
            reference: str | None = None,
            roles: dict[str, str] | None = None,
            style: str | None = None,
        ) -> dict[str, Any]:
            """Suggest settings after confirming one performance. Omit bpm to use the automatic suggestion or pass the musician's BPM. If requires_bpm, ask once. Use @IDs only, analysis track first. Reference is a distinct @ID or omit for grid. Correct roles by @ID (kick, snare, bottom, hat, ride, tom, oh, room, drum, guitar, lead, rhythm, bass, vocal, backing, other, skip). Optional guitar style picked/strum/arpeggio/legato/slide or bass finger/picked/slap/slide. Open the player for confirmation. No save or edit."""
            if self.mode != "folder" or not self.session or not self.selected:
                raise ValueError("Choose a recording folder first.")
            self.selected._ensure_current()
            automatic = bpm is None
            settings = None
            if automatic:
                settings = beat_settings()
                if self.tempo_key != settings[0]:
                    retire_estimate(self.session)
                    index = self.tempo_index
                    if index is None:
                        raise ValueError("Choose a recording folder first.")
                    try:
                        for source in self.tempo.sources:
                            index.resolve(source)
                    except (OSError, ValueError) as exc:
                        raise ValueError(
                            "The recordings changed. Refresh the inventory."
                        ) from exc
                    self.tempo, self.tempo_key = await asyncio.to_thread(
                        _measure_tempo, index
                    )
                    self.selected._ensure_current()
                bpm = self.tempo.bpm
                if bpm is None:
                    return {"requires_bpm": True, "tempo": self.tempo.summary()}
            result = suggest(
                self.session,
                instrument,
                recordings,
                bpm,
                reference,
                roles,
                style,
                estimated_from=self.tempo.sources if automatic else (),
                settings=settings,
            )
            progress(self.session, "setup", RUNTIME)
            return {
                **result,
                "bpm": bpm,
                "estimated": automatic,
                "next_step": "Call open_player for review. Explain that saving or opening a ready project for this connected folder automatically links its summary and track names. Wait for the musician.",
            }

        @self.tool()
        async def inspect_passage(token: str, first: int, last: int) -> dict[str, Any]:
            """Inspect up to 20s of the musician's shared setup and mark these bars in the open player. Use current_project token. Returns measured events with source sample, positive late ms and optional reference. Does not change playback."""
            if not self.selected or not self.session or self.mode != "folder":
                raise ValueError("Choose recordings first.")
            with measuring(self.session, token, first, last) as active_song:
                args = take_arguments(active_song)
                result = await self.selected.call_tool(
                    "measure_window", {**args, "first": first, "last": last}
                )
                if not isinstance(result, tuple):
                    raise ValueError("Open this passage again.")
                return result[1]

    def verify(self):
        if not active(self.home, RUNTIME):
            raise ValueError("BakTune changed. Restart your assistant.")
        if self.session and not active(self.session, RUNTIME):
            self.close_session()
            raise ValueError("Connection closed. Choose recordings again.")

    def close_session(self):
        session = self.session
        self.session = self.selected = None
        self.mode = "unselected"
        self.tempo = Estimate()
        self.tempo_index = self.tempo_key = None
        if session and session.resolve() == session and session.is_dir():
            # Never walk through a replaced connection directory during cleanup.
            # Drop the capability before removing transient player and link files.
            (session / "folder.txt").unlink(missing_ok=True)
            shutil.rmtree(session, ignore_errors=True)

    async def choose(self, source: str) -> dict[str, Any]:
        self.verify()
        if source == "disconnect":
            self.close_session()
            return {"mode": self.mode}
        if source not in {"folder", "example"}:
            raise ValueError("Choose folder or example")
        root = await choose_native(self.home) if source == "folder" else None
        self.verify()
        if source == "folder" and root is None:
            return {"cancelled": True}
        result: dict[str, Any] = {"mode": source}
        if root and (root.is_relative_to(self.home) or self.home.is_relative_to(root)):
            raise ValueError("Choose a dedicated song folder outside BakTune.")
        parent = self.home / "Connections"
        if parent.resolve() != parent:
            raise ValueError("Invalid connection directory.")
        parent.mkdir(exist_ok=True, mode=0o700)
        session = parent / secrets.token_hex(16)
        session.mkdir(mode=0o700)
        tempo = Estimate()
        index = tempo_key = None
        try:
            (session / "folder.txt").write_text(str(root) if root else "")
            if root is None:
                server = PairedMCP(
                    "BakTune", home=session, folder=None, instructions=GUIDANCE
                )
                register_example(server, self.home)
                register_player(server, session)
            else:
                progress(session, "tempo", RUNTIME)
                index = TrackIndex(root)
                page = index.compact()
                if not page["total"]:
                    raise ValueError("No recordings. Choose a WAV folder.")
                tempo, tempo_key = await asyncio.to_thread(_measure_tempo, index)
                result.update(page)
                result["suggested_roles"] = [
                    suggest_role(Path(name).stem) for _, name, _ in page["tracks"]
                ]
                result["tempo"] = tempo.summary()
                result["next_step"] = (
                    "Confirm only missing parts of the setup. Prefer a supplied BPM. "
                    "Otherwise omit bpm for a suggested tempo, ask between ambiguous candidates "
                    "or ask for BPM if conflicted or unknown. Use suggest_setup then open_player. "
                    "Use current_project after the musician saves or opens a ready project for this folder. Its summary links automatically."
                )
                server = bridge(
                    root, session / "Reviews", session=session, runtime=RUNTIME
                )
                progress(session, "recordings", RUNTIME)
            self.verify()
        except BaseException:
            shutil.rmtree(session, ignore_errors=True)
            raise
        self.close_session()
        self.session = session
        self.selected = server
        self.mode = source
        self.tempo = tempo
        self.tempo_index = index
        self.tempo_key = tempo_key
        return result

    async def list_tools(self):
        return [*(await super().list_tools()), *(await self.catalog.list_tools())]

    async def list_prompts(self):
        return await self.catalog.list_prompts()

    async def get_prompt(self, name, arguments=None):
        self.verify()
        server = (
            self.selected if self.selected and self.mode == "folder" else self.catalog
        )
        return await server.get_prompt(name, arguments)

    async def call_tool(self, name: str, arguments: dict[str, Any]):
        async with self.switch:
            self.verify()
            if name == "prepare_feedback":
                message = arguments.get("message")
                if (
                    set(arguments) != {"message"}
                    or type(message) is not str
                    or not 1 <= len(message) <= 2000
                    or message != message.strip()
                    or any(c != "\n" and not c.isprintable() for c in message)
                    or any(c in message for c in ("@", "/Users/", "file://", ":\\"))
                ):
                    raise ValueError(
                        "Provide only a short, anonymous feedback summary."
                    )
                return await super().call_tool(name, arguments)
            if (
                name == "connection_status"
                and type(arguments.get("include_packs", False)) is not bool
            ):
                raise ValueError("include_packs must be a boolean.")
            if (
                name == "connection_status"
                and set(arguments) - {"guide", "language", "include_packs"}
            ) or (name == "choose_recordings" and set(arguments) - {"source"}):
                raise ValueError("No paths or extra arguments are accepted.")
            handler = super().call_tool
            if name not in {
                "connection_status",
                "choose_recordings",
                "suggest_setup",
                "inspect_passage",
            }:
                if self.selected is None:
                    raise ValueError(
                        "Use choose_recordings first. Wait for the musician."
                    )
                if name == "demo_decisions" and self.mode != "example":
                    raise ValueError("Select the example first.")
                handler = self.selected.call_tool
            folder = self.session if self.mode == "folder" else None
            with reporting(folder, RUNTIME, name):
                result = await handler(name, arguments)
                self.verify()
            if folder and name == "open_player":
                progress(folder, "player", RUNTIME)
            return result


def main():
    import tempfile

    if not active(SUPPORT, RUNTIME):
        raise ValueError("Open BakTune and reconnect your assistant.")
    # Only schemas are read from this catalog, never invoke its tool handlers.
    with tempfile.TemporaryDirectory(prefix="baktune-catalog-") as temp:
        empty = Path(temp).resolve()
        catalog = bridge(empty, empty / "out")
        register_example(catalog, SUPPORT)
        server = Conversation(SUPPORT, catalog)
        try:
            server.run(transport="stdio")
        finally:
            server.close_session()


if __name__ == "__main__":
    main()
