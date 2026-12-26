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
chat = sys.argv[2:] == ["--chat"]
mode = "folder" if not chat and (root / "folder.txt").read_text() else "demo"
env = {
    "HOME": str(home),
    "CFFIXED_USER_HOME": str(home),
    "PATH": "/usr/bin:/bin",
    "LANG": "en_US.UTF-8",
}
with subprocess.Popen(
    [str(root / "launch"), *(["--chat"] if chat else [])],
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
        signal.alarm(65)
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
        if chat:
            assert {
                "connection_status",
                "choose_recordings",
                "inventory",
                "suggest_setup",
                "inspect_passage",
                "demo_decisions",
                "propose_sections",
            } <= names
            assert "approve" not in names
            status = request(
                "tools/call", {"name": "connection_status", "arguments": {}}, 4
            )
            assert status["structuredContent"] == {"mode": "unselected"}
            help_page = request(
                "tools/call",
                {
                    "name": "connection_status",
                    "arguments": {"guide": "shortcuts", "language": "ko"},
                },
                10,
            )["structuredContent"]
            assert help_page["mode"] == "unselected"
            assert "⌘S" in help_page["guide"] and "단축키" in help_page["guide"]
            pack_help = request(
                "tools/call",
                {
                    "name": "connection_status",
                    "arguments": {
                        "guide": "packs",
                        "language": "ko",
                        "include_packs": True,
                    },
                },
                11,
            )["structuredContent"]
            assert pack_help["mode"] == "unselected"
            assert "추가 팩 다운로드" in pack_help["guide"]
            catalog = pack_help["packs"]
            assert all(item["state"] == "absent" for item in catalog["files"].values())
            assert not any(m["enabled"] for m in catalog["modes"].values())
            assert not (root / "AnalysisPacks").exists()
            denied = request("tools/call", {"name": "inventory", "arguments": {}}, 5)
            assert denied.get("isError")
            choice = request(
                "tools/call",
                {"name": "choose_recordings", "arguments": {"source": "example"}},
                6,
            )
            assert choice["structuredContent"] == {"mode": "example"}
            assert not request(
                "tools/call", {"name": "demo_decisions", "arguments": {}}, 7
            ).get("isError")
        elif mode == "demo":
            assert names == {"demo_decisions", "open_player"}
        else:
            assert "inventory" in names
        reply = request("tools/call", {"name": "open_player", "arguments": {}}, 3)
        assert reply.get("structuredContent") == {"opened": True, "mode": mode}, reply
        if chat:
            revoke = request(
                "tools/call",
                {"name": "choose_recordings", "arguments": {"source": "disconnect"}},
                8,
            )
            assert revoke["structuredContent"] == {"mode": "unselected"}
            assert request(
                "tools/call", {"name": "open_player", "arguments": {}}, 9
            ).get("isError")
            assert not list((root / "Connections").iterdir())
        print("PASS agent → native player", "chat" if chat else "legacy", mode)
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
