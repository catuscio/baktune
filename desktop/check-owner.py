"""Check macOS launch forwarding using only a disposable, unconnected demo."""

import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path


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
                    alien.sendall(b"null")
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
        finally:
            owner.kill()
    print("PASS: setup, authenticated handoff, scope rejection and duplicate player")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="/private/tmp") as home:
        check(Path(sys.argv[1]).resolve(strict=True), Path(home))
