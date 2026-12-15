"""Foreground Mac worker. The cloud never supplies an executable, path or URL."""

import asyncio
import json
import os
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .protocol import commands

ROOT = Path.home() / "Library/Application Support/BakTune"


def https(url):
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.fragment
    ):
        raise ValueError("Expected HTTPS")
    return url


async def login(http, resource):
    client = os.environ["DEVICE_CLIENT"]
    issuer = https(os.environ["ISSUER"])
    info = (
        (await http.get(issuer.rstrip("/") + "/.well-known/openid-configuration"))
        .raise_for_status()
        .json()
    )
    if info["issuer"] != issuer:
        raise ValueError("Issuer mismatch")
    request = {"client_id": client, "resource": resource, "scope": "device"}
    auth = (
        (await http.post(https(info["device_authorization_endpoint"]), data=request))
        .raise_for_status()
        .json()
    )
    print(
        "Authorize this Mac · 이 Mac 연결",
        https(auth["verification_uri"]),
        auth["user_code"],
        flush=True,
    )
    interval = max(2, auth.get("interval", 5))
    stop = time.monotonic() + min(900, auth["expires_in"])
    while time.monotonic() < stop:
        await asyncio.sleep(interval)
        reply = await http.post(
            https(info["token_endpoint"]),
            data={
                "client_id": client,
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                "device_code": auth["device_code"],
                "resource": resource,
            },
        )
        if reply.is_success:
            return reply.json()["access_token"]
        if reply.json().get("error") == "slow_down":
            interval += 5
        elif reply.json().get("error") != "authorization_pending":
            break
    raise ValueError("Pairing cancelled or expired")


def config():
    marker = ROOT / "web-only"
    if marker.is_symlink() or marker.read_bytes() != b"1":
        raise ValueError("Web-only installation required")
    return tuple((ROOT / key).read_bytes() for key in ("active", "folder.txt"))


async def execute(session, packet):
    command = commands.validate_python(packet["command"])
    args = command.model_dump(exclude={"action"}, exclude_none=True)
    result = await session.call_tool(command.action, args)
    if result.isError:
        return {
            "error": "Cannot run for this scope or selection. Check the paired Mac."
        }
    data = result.structuredContent
    if not isinstance(data, dict):
        return {"error": "Unsupported local response"}
    if command.action == "inventory":
        for page in data["result"]:
            for track in page["tracks"]:
                track[1] = Path(track[1]).name
    encoded = json.dumps(data, allow_nan=False)
    if (
        len(encoded) > 60000
        or str(Path.home()) in encoded
        or "/Users/" in encoded
        or "file://" in encoded
    ):
        return {"error": "Review locally or narrow the request."}
    return data


async def work(http, resource, token, session, bound):
    endpoint = resource.removesuffix("/mcp") + "/device"

    async def send(**body):
        r = await http.post(
            endpoint, headers={"Authorization": "Bearer " + token}, json=body
        )
        return r.raise_for_status().json()

    device = (await send(action="connect"))["device"]
    print("Connected · 연결됨", device, flush=True)
    seen = set()
    try:
        failures = 0
        while config() == bound:
            try:
                packet = await send(action="poll", device=device)
                failures = 0
            except httpx.TransportError:
                failures += 1
                if failures > 4:
                    raise
                await asyncio.sleep(2**failures)
                continue
            if not packet:
                await asyncio.sleep(2)
                continue
            remaining = packet["expires"] - time.time()
            if packet["id"] in seen or not 0 < remaining <= 91 or config() != bound:
                break
            seen.add(packet["id"])
            try:
                async with asyncio.timeout(remaining):
                    result = await execute(session, packet)
            except (KeyError, ValueError, TypeError, IndexError):
                result = {"error": "Invalid command or incompatible runtime."}
            if config() != bound:
                break
            await send(action="reply", device=device, id=packet["id"], result=result)
    finally:
        try:
            await send(action="disconnect", device=device)
        except httpx.HTTPError:
            print("Offline. Pairing will expire.")


async def main():
    resource = https(os.environ["RESOURCE"])
    if urlsplit(resource).path != "/mcp" or not resource.endswith("/mcp"):
        raise ValueError("Expected /mcp")
    bound = config()
    print(
        "Share WAV names, timing metrics and shared project summaries until you quit. No audio upload."
    )
    print("종료할 때까지 WAV 이름, 타이밍 수치와 공유한 프로젝트 요약이 전달됩니다.")
    async with httpx.AsyncClient(trust_env=False, timeout=10) as http:
        token = await login(http, resource)
        if bound != config():
            raise ValueError("Reconfirm the changed folder")
        params = StdioServerParameters(command=str(ROOT / "launch"))
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            await work(http, resource, token, session, bound)


if __name__ == "__main__":
    asyncio.run(main())
