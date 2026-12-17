"""Open only the paired Mac player, never an agent-supplied path or command."""

import hashlib
import json
import os
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Any

from connection import active, installation

if TYPE_CHECKING:
    from mcp.server.fastmcp import FastMCP


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def paired_binary(runtime):
    info = json.loads((runtime / ".player.json").read_bytes())
    player = Path(info["player"])
    if (
        player.parts[-3:] != ("Contents", "MacOS", "BakTune")
        or player.resolve() != player
        or not player.is_file()
        or digest(player) != info["sha256"]
        or digest(player.parents[1] / "Info.plist") != info["build"]
    ):
        raise ValueError(
            "Open BakTune and update the plugin after moving or replacing the app."
        )
    return player


def launch_env(runtime, home):
    env = {
        k: os.environ[k]
        for k in ("HOME", "LANG", "TMPDIR", "CFFIXED_USER_HOME")
        if k in os.environ
    }
    env.update(PATH="/usr/bin:/bin", BAKTUNE_AGENT_RUNTIME=str(runtime))
    if installation(home) != home:
        env["BAKTUNE_CONNECTION"] = home.name
    return env


def register_player(server: "FastMCP", home: Path, root: Path | None = None):
    base = installation(home)
    runtime = Path(__file__).resolve().parents[1]
    receipt = runtime / ".player.json"
    if not receipt.is_file() or runtime.parent != base:
        return

    def check_pairing() -> None:
        if not active(home, runtime) or (home / "folder.txt").read_text() != (
            str(root) if root else ""
        ):
            raise ValueError("Connection changed. Restart your agent.")

    @server.tool()
    def open_player() -> dict[str, Any]:
        """Open the paired Mac player for this agent's recording folder or demo. Does not edit or approve."""
        check_pairing()
        player = paired_binary(runtime)
        env = launch_env(runtime, home)
        env["BAKTUNE_AGENT_SCOPE"] = str(root) if root else "demo"
        process = subprocess.Popen(
            [str(player), "--player"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            cwd=home,
            env=env,
        )
        assert process.stdout is not None
        ready = threading.Event()

        def watch():
            assert process.stdout is not None
            with process.stdout as stream:
                for line in stream:
                    if line.strip() == b"BAKTUNE_READY":
                        ready.set()
            process.wait()

        threading.Thread(target=watch, daemon=True).start()
        if not ready.wait(15):
            raise RuntimeError(
                "Player did not confirm readiness. Check the selected folder for WAV files and the plugin installation."
            )
        # A reconnect can complete while the player starts, even to the same folder.
        # Publish readiness only under the lock used by tools/connect.py.
        if os.name == "posix":
            import fcntl

            with os.fdopen(
                os.open(base / ".setup.lock", os.O_RDONLY | os.O_NOFOLLOW)
            ) as lock:
                fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
                check_pairing()
                with tempfile.NamedTemporaryFile(dir=base, delete=False) as signal:
                    signal.write(os.fsencode(runtime))
                Path(signal.name).replace(base / "player-ready")
        return {"opened": True, "mode": "folder" if root else "demo"}
