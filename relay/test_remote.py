"""Exercise the real Streamable HTTP transport with ephemeral signing keys."""

import asyncio
import sys
import tempfile
import time
import unittest
import wave
from pathlib import Path
from zipfile import ZipFile

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import ValidationError

from .device import execute
from .package import package
from .protocol import Inventory, commands
from .server import Broker, Verify, build

ISSUER = "https://id.example"
BASE = "https://relay.example"
RESOURCE = BASE + "/mcp"


class Remote(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def token(self, user, role, **override):
        body = {
            "iss": ISSUER,
            "sub": user,
            "aud": RESOURCE,
            "exp": int(time.time()) + 300,
            "iat": int(time.time()),
            "scope": role,
            "client_id": role,
            **override,
        }
        return {
            "Authorization": "Bearer " + jwt.encode(body, self.key, algorithm="RS256")
        }

    async def test_http(self):
        app = build(
            Verify(ISSUER, RESOURCE, self.key.public_key(), "device", {"agent"})
        )
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url=BASE
            ) as http,
        ):

            async def mac(user="one", **data):
                return await http.post(
                    "/device", json=data, headers=self.token(user, "device")
                )

            async def call(user, name, **args):
                return await http.post(
                    "/mcp",
                    headers={
                        "Accept": "application/json, text/event-stream",
                        **self.token(user, "agent"),
                    },
                    json={
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "tools/call",
                        "params": {"name": name, "arguments": args},
                    },
                )

            self.assertEqual((await http.post("/mcp")).status_code, 401)
            for headers in (
                self.token("one", "agent"),
                self.token("one", "device", aud=ISSUER),
                self.token("one", "device", client_id="agent"),
                self.token("one", "device", exp=1),
            ):
                self.assertEqual(
                    (
                        await http.post(
                            "/device", headers=headers, json={"action": "connect"}
                        )
                    ).status_code,
                    401,
                )
            device = (await mac(action="connect")).json()["device"]
            self.assertNotIn(device, (await call("two", "devices")).text)
            self.assertIn(device, (await call("one", "devices")).text)
            self.assertEqual(
                (await mac("two", action="poll", device=device)).status_code, 409
            )
            task = asyncio.create_task(
                call("one", "music", device=device, request={"action": "inventory"})
            )
            packet = {}
            for _ in range(50):
                await asyncio.sleep(0.01)
                packet = (await mac(action="poll", device=device)).json()
                if packet:
                    break
            if not packet:
                self.fail((await task).text)
            self.assertTrue(packet["command"]["compact"])
            self.assertEqual((await mac(action="poll", device=device)).json(), {})
            with tempfile.TemporaryDirectory() as folder:
                root = Path(folder).resolve()
                source = root / "song"
                source.mkdir()
                with wave.open(str(source / "test.wav"), "wb") as f:
                    f.setparams((1, 3, 48000, 0, "NONE", ""))
                    f.writeframes(bytes(144000))
                path = Path(__file__).resolve().parents[1] / "scripts/mcp_server.py"
                params = StdioServerParameters(
                    command=sys.executable,
                    args=[
                        "-Es",
                        str(path),
                        "--root",
                        str(source),
                        "--output",
                        str(root / "reviews"),
                    ],
                    env={"HOME": str(root)},
                )
                async with (
                    stdio_client(params) as streams,
                    ClientSession(*streams) as session,
                ):
                    await session.initialize()
                    actual = await execute(session, packet)
                self.assertEqual(actual["result"][0]["tracks"][0][1], "test.wav")
                self.assertNotIn(str(root), str(actual))
            reply = {
                "action": "reply",
                "id": packet["id"],
                "device": device,
                "result": actual,
            }
            self.assertEqual((await mac(**reply)).status_code, 200)
            self.assertEqual((await mac(**reply)).status_code, 409)
            self.assertIn("test.wav", (await task).text)
            await mac(action="disconnect", device=device)
            self.assertNotIn(device, (await call("one", "devices")).text)

    async def test_disconnect(self):
        broker = Broker()
        device = broker.poll("A", {"action": "connect"}, 40)["device"]
        pending = asyncio.create_task(
            broker.send("A", device, Inventory(action="inventory"), 15)
        )
        await asyncio.sleep(0)
        with self.assertRaises(ValueError):
            await broker.send("A", device, Inventory(action="inventory"), 15)
        broker.drop(("A", device))
        self.assertIn("error", await pending)

    def test_package(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "web.zip"
            package(
                out, RESOURCE, ISSUER + "/authorize", ISSUER + "/token", "public-id"
            )
            with ZipFile(out) as archive:
                self.assertEqual(
                    set(archive.namelist()),
                    {"plugin.json", "mcp.json", "skills/baktune/SKILL.md"},
                )
                self.assertIn(b"public-id", archive.read("mcp.json"))
            with self.assertRaises(ValueError):
                package(
                    out,
                    RESOURCE,
                    ISSUER + "/authorize?token=x",
                    ISSUER + "/token",
                    "app",
                )

    def test_allowlist(self):
        for data in [
            {"action": "approve"},
            {"action": "export"},
            {"action": "open_player", "path": "/tmp"},
            {"action": "screen_drums", "tracks": {"kick": ["../file.wav"]}, "bpm": 120},
            {"action": "inventory", "compact": False},
        ]:
            with self.assertRaises(ValidationError):
                commands.validate_python(data)
