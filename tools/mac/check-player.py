"""Exercise an installed plugin in the disposable home from check-install.sh."""

import json
import os
import signal
import subprocess
import sys
from pathlib import Path

home = Path(sys.argv[1]).resolve()
if home.parent != Path("/private/tmp") or not home.name.startswith("bktune-install."):
    raise ValueError("Use a disposable install test home")
root = home / "Library/Application Support/BakTune"
mode = "folder" if (root / "folder.txt").read_text() else "demo"
env = {
    "HOME": str(home),
    "CFFIXED_USER_HOME": str(home),
    "PATH": "/usr/bin:/bin",
    "LANG": "en_US.UTF-8",
}
with subprocess.Popen(
    [str(root / "launch")],
    cwd=home,
    env=env,
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    text=True,
) as proc:
    assert proc.stdin and proc.stdout

    def request(method, params, n):
        req = {"jsonrpc": "2.0", "method": method, "params": params}
        if n:
            req["id"] = n
        assert proc.stdin and proc.stdout
        print(json.dumps(req), file=proc.stdin, flush=True)
        if n:
            result = json.loads(proc.stdout.readline())
            assert result["id"] == n, result
            return result["result"]
        return None

    try:
        signal.alarm(35)
        request(
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "BakTune QA", "version": "1"},
            },
            1,
        )
        request("notifications/initialized", {}, 0)
        names = {item["name"] for item in request("tools/list", {}, 2)["tools"]}
        assert "open_player" in names
        assert ("inventory" in names) == (mode == "folder")
        if mode == "demo":
            assert names == {"demo_decisions", "open_player"}
        reply = request("tools/call", {"name": "open_player", "arguments": {}}, 3)
        assert reply.get("structuredContent") == {"opened": True, "mode": mode}, reply
        print("PASS agent → native player", mode)
    finally:
        signal.alarm(0)
        # Only stop the isolated player child started by this test server.
        children = subprocess.run(
            ["/usr/bin/pgrep", "-P", str(proc.pid), "-x", "BakTune"],
            capture_output=True,
            text=True,
            check=False,
        )
        for child in children.stdout.split():
            os.kill(int(child), signal.SIGTERM)
        proc.terminate()
