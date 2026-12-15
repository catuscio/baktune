"""Mac feasibility probe. Disposable extension, native messaging and demo MCP.

No page access, external messages, account, user profile or audio input.
Pass the absolute path to a Chrome for Testing executable. Run from checkout.
"""

import argparse
import asyncio
import hashlib
import json
import os
import shlex
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
HOST = "org.baktune.probe"


async def demo():
    params = StdioServerParameters(
        command=sys.executable,
        args=["-EsB", str(ROOT / "scripts/desktop_review.py")],
        env={"HOME": str(Path.home()), "PATH": "/usr/bin:/bin"},
    )
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        await session.initialize()
        reply = await session.call_tool("demo_decisions", {})
        if reply.isError or not reply.structuredContent:
            raise RuntimeError("Cannot read synthetic decisions")
        return {"complete": reply.structuredContent["selections_complete"]}


def native(origin):
    home = Path.home()
    if (
        not (home / ".bak-probe").is_file()
        or origin != (home / ".bak-probe").read_text()
    ):
        raise PermissionError("Use the temporary extension")
    stream = sys.stdin.buffer
    size = struct.unpack("=I", stream.read(4))[0]
    if size > 128 or json.loads(stream.read(size)) != {"action": "demo_decisions"}:
        raise ValueError("Only the synthetic example is available")
    payload = json.dumps(asyncio.run(demo())).encode()
    sys.stdout.buffer.write(struct.pack("=I", len(payload)) + payload)
    sys.stdout.buffer.flush()


WORKER = """
chrome.runtime.onInstalled.addListener(() => {
  chrome.runtime.sendNativeMessage("org.baktune.probe", {action:"demo_decisions"}, reply => {
    const error=chrome.runtime.lastError?.message;
    chrome.downloads.download({
      url:"data:text/plain;charset=utf-8,"+encodeURIComponent(error || JSON.stringify(reply)),
      filename:"baktune-probe.txt",saveAs:false
    });
  });
});
"""


def check(binary):
    if binary.name != "Google Chrome for Testing" or not binary.is_file():
        raise ValueError("Use a dedicated Chrome for Testing binary")
    with tempfile.TemporaryDirectory(prefix="bkt-browser-") as tmp:
        home = Path(tmp).resolve()
        profile = home / "profile"
        ext = home / "extension"
        hosts = profile / "NativeMessagingHosts"
        downloads = home / "Downloads"
        for folder in (ext, hosts, downloads, profile / "Default"):
            folder.mkdir(parents=True)
        (profile / "Default/Preferences").write_text(
            json.dumps(
                {
                    "download": {
                        "default_directory": str(downloads),
                        "prompt_for_download": False,
                    }
                }
            )
        )
        slug = (
            hashlib.sha256(os.fsencode(ext))
            .hexdigest()[:32]
            .translate(str.maketrans("0123456789abcdef", "abcdefghijklmnop"))
        )
        origin = f"chrome-extension://{slug}/"
        (home / ".bak-probe").write_text(origin)
        (ext / "manifest.json").write_text(
            json.dumps(
                {
                    "manifest_version": 3,
                    "version": "1.0",
                    "name": "BakTune synthetic transport test",
                    "permissions": ["nativeMessaging", "downloads"],
                    "background": {"service_worker": "worker.js"},
                }
            )
        )
        (ext / "worker.js").write_text(WORKER)
        host = home / "probe"
        host.write_text(
            "#!/bin/sh\nexport HOME="
            + shlex.quote(str(home))
            + "\nexec "
            + shlex.join(
                [sys.executable, "-EsB", str(Path(__file__).resolve()), "--native"]
            )
            + ' "$1"\n'
        )
        host.chmod(0o700)
        (hosts / (HOST + ".json")).write_text(
            json.dumps(
                {
                    "name": HOST,
                    "description": "Demo only",
                    "path": str(host),
                    "type": "stdio",
                    "allowed_origins": [origin],
                }
            )
        )
        args = [
            str(binary),
            "--headless",
            f"--user-data-dir={profile}",
            f"--load-extension={ext}",
            f"--disable-extensions-except={ext}",
            "--no-first-run",
            "--disable-background-networking",
            "--no-default-browser-check",
            "about:blank",
        ]
        result = downloads / "baktune-probe.txt"
        with subprocess.Popen(
            args,
            env={
                "HOME": str(home),
                "CFFIXED_USER_HOME": str(home),
                "PATH": "/usr/bin:/bin",
            },
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ) as proc:
            try:
                for _ in range(120):
                    if result.exists() and result.stat().st_size:
                        if result.read_text() != '{"complete":false}':
                            raise RuntimeError(result.read_text()[:120])
                        print(
                            "PASS Chrome extension → native messaging → demo MCP → Chrome"
                        )
                        return
                    if proc.poll() is not None:
                        break
                    time.sleep(0.15)
                raise RuntimeError("No response from the temporary extension")
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--native", action="store_true", help=argparse.SUPPRESS)
    cli.add_argument("target")
    args = cli.parse_args()
    if args.native:
        native(args.target)
    else:
        check(Path(args.target))
