"""Check macOS launch forwarding using only a disposable home and synthetic WAV."""

import os
import select
import socket
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path


def closed_reader(binary, args, env):
    """Simulate a disconnected launcher's stdout before the first signal."""
    reader, writer = os.pipe()
    os.close(reader)
    with os.fdopen(writer, "wb") as output:
        child = subprocess.run(
            [binary, *args],
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.PIPE,
            check=False,
            env=env,
            timeout=18,
        )
    assert b"panicked" not in child.stderr and b"Broken pipe" not in child.stderr
    return child.returncode


def check_draft(binary, env, owner, runtime):
    """A draft must acknowledge the text without taking over the player."""
    with subprocess.Popen(
        [binary, "--feedback-draft"],
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as draft:
        try:
            assert draft.stdin and draft.stdout
            draft.stdin.write(b"Test draft only")
            draft.stdin.close()
            assert select.select([draft.stdout], [], [], 12)[0], (
                "Draft startup timed out"
            )
            assert draft.stdout.readline().strip() == b"DRAFT_READY"
            assert draft.poll() is None and owner.poll() is None
            repeat = subprocess.run(
                [binary, "--player"],
                check=True,
                env=env
                | {
                    "BAKTUNE_AGENT_RUNTIME": str(runtime),
                    "BAKTUNE_AGENT_SCOPE": "demo",
                },
                capture_output=True,
                timeout=15,
            )
            assert b"BAKTUNE_READY" in repeat.stdout
        finally:
            draft.kill()


def check_switch(binary, env, root, runtime):
    """The paused example may hand off, a real recording session may not."""
    key = "ab" * 16
    connection = root / "Connections" / key
    connection.mkdir(parents=True)
    song = Path(env["HOME"]) / "Session"
    song.mkdir()
    with wave.open(str(song / "Snare.wav"), "wb") as audio:
        audio.setparams((1, 3, 48000, 0, "NONE", ""))
        audio.writeframes(bytes(4 * 48000 * 3))
    (connection / "folder.txt").write_text(str(song))
    paired = env | {"BAKTUNE_AGENT_RUNTIME": str(runtime)}
    actual = paired | {
        "BAKTUNE_AGENT_SCOPE": str(song),
        "BAKTUNE_CONNECTION": key,
    }
    for request, accepted in (
        (actual, True),
        (paired | {"BAKTUNE_AGENT_SCOPE": "demo"}, False),
        (actual, True),
    ):
        child = subprocess.run(
            [binary, "--player"],
            check=False,
            env=request,
            capture_output=True,
            timeout=18,
        )
        assert (child.returncode == 0) == accepted, child.stderr
        assert (b"BAKTUNE_READY" in child.stdout) == accepted


def check(binary, base):
    root = base / "Library/Application Support/BakTune"
    runtime = root / "runtime.12345678"
    runtime.mkdir(parents=True)
    (root / "active").write_text(str(runtime))
    (root / "folder.txt").write_text("")
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(base),
        "CFFIXED_USER_HOME": str(base),
        "LANG": "en_US.UTF-8",
        "TMPDIR": str(base),
    }
    # A replacement must abandon its hidden boot if its updater disappeared.
    with tempfile.TemporaryDirectory(dir="/private/tmp") as hidden:
        boot = env | {"HOME": hidden, "CFFIXED_USER_HOME": hidden, "TMPDIR": hidden}
        assert closed_reader(binary, ["--await-update"], boot) == 1
    with subprocess.Popen([binary], env=env, stdin=subprocess.DEVNULL) as owner:
        try:
            deadline = time.monotonic() + 12
            while not (path := next((base / ".baktune-run").glob("*.sock"), None)):
                assert owner.poll() is None and time.monotonic() < deadline
                time.sleep(0.1)
            with socket.socket(socket.AF_UNIX) as alien:
                alien.settimeout(8)
                alien.connect(os.fspath(path))
                try:
                    # A well-formed setup request must still fail peer authentication.
                    alien.sendall((4).to_bytes(4, "big") + b"null")
                    alien.shutdown(socket.SHUT_WR)
                    assert alien.recv(1) != b"\x01"
                except (BrokenPipeError, ConnectionResetError):
                    pass
            for scope in (None, "/wrong", "demo", "demo"):
                child_env = env.copy()
                args = [binary]
                if scope:
                    child_env.update(
                        BAKTUNE_AGENT_RUNTIME=str(runtime), BAKTUNE_AGENT_SCOPE=scope
                    )
                    args.append("--player")
                child = subprocess.run(
                    args, check=False, env=child_env, capture_output=True, timeout=18
                )
                assert (child.returncode == 0) == (scope != "/wrong"), child.stderr
                assert (b"BAKTUNE_READY" in child.stdout) == (scope == "demo")
                assert owner.poll() is None
            demo = env | {
                "BAKTUNE_AGENT_RUNTIME": str(runtime),
                "BAKTUNE_AGENT_SCOPE": "demo",
            }
            # Exercise back-to-back launches with the owner still open.
            for attempt in range(16):
                assert closed_reader(binary, ["--player"], demo) == 0, attempt
            check_draft(binary, env, owner, runtime)
            check_switch(binary, env, root, runtime)
            assert owner.poll() is None
        finally:
            owner.kill()
    print(
        "PASS: setup, authenticated handoff, scope rejection, duplicate player, "
        "closed launcher pipes, isolated feedback draft, demo handoff and real session protection"
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="/private/tmp") as home:
        check(Path(sys.argv[1]).resolve(strict=True), Path(home))
