"""Optional installed-client test. Uses a temporary HOME, no model turn or user config."""

import asyncio
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


async def codex_check(binary, home, env, share):
    process = await asyncio.create_subprocess_exec(
        binary,
        "app-server",
        "--stdio",
        cwd=home,
        env=env,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        limit=8 * 1024 * 1024,
    )
    assert process.stdin is not None and process.stdout is not None
    writer, reader = process.stdin, process.stdout
    seq = 0

    async def request(method, **params):
        nonlocal seq
        seq += 1
        writer.write(
            json.dumps({"id": seq, "method": method, "params": params}).encode() + b"\n"
        )
        await writer.drain()
        while line := await reader.readline():
            msg = json.loads(line)
            if msg.get("id") == seq and "method" not in msg:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']['code']}")
                return msg["result"]
        raise RuntimeError(f"Client stopped at {method}")

    try:
        await request(
            "initialize",
            clientInfo={"name": "baktune_test", "version": "1"},
            capabilities={"experimentalApi": True},
        )
        writer.write(b'{"method":"initialized"}\n')
        started = await request(
            "thread/start",
            ephemeral=True,
            cwd=str(home),
            sandbox="read-only",
            approvalPolicy="never",
        )
        thread = started["thread"]["id"]
        params = {"server": "baktune", "threadId": thread}
        for _ in range(20):
            listing = await request("mcpServerStatus/list", threadId=thread)
            if any(
                row["name"] == "baktune" and "inventory" in row["tools"]
                for row in listing["data"]
            ):
                break
            await asyncio.sleep(0.25)
        else:
            raise RuntimeError("BakTune inventory not found")

        async def call(name, **args):
            response = await request(
                "mcpServer/tool/call", **params, tool=name, arguments=args
            )
            if response.get("isError"):
                raise RuntimeError(
                    f"{name} failed. Check the local MCP server and loopback permissions."
                )
            return response["structuredContent"]

        if share is None:
            assert await call("connection_status") == {"mode": "unselected"}
            assert await call("choose_recordings", source="example") == {
                "mode": "example"
            }
            assert not (await call("demo_decisions"))["opened"]
            assert await call("choose_recordings", source="disconnect") == {
                "mode": "unselected"
            }
            print("PASS Codex chat registration, example and disconnect")
            return

        async def inventory():
            page = (await call("inventory", compact=True))["result"][0]
            assert all(f[0] == 48000 for f in page["formats"])
            return {name: key for key, name, _ in page["tracks"]}

        files = await inventory()
        assert len(files) == 4
        drums = {
            "instrument": "drums",
            "bpm": 120,
            "recordings": list(files.values()),
            "roles": ["kick", "snare", "oh", "oh"],
            "confirmed": True,
        }
        report = await call("screen_performance", **drums)
        hits = await call("performance_events", id=report["id"], first=1, last=2)
        assert hits["rows"] and "sample" in hits["columns"]
        token = await share("drums", list(files), drums["roles"])
        hint = await call("current_project")
        assert hint["token"] == token and hint["instrument"] == "drums"
        assert str(home) not in json.dumps(hint)
        rows = [{"first": 1, "last": 2, "bar": 1, "beat": 4, "ms": -26}]
        result = await call("propose_sections", token=hint["token"], sections=rows)
        assert result["pending_user_review"]
        reply = home / "Library/Application Support/BakTune/DesktopLink/reply.json"
        assert json.loads(reply.read_text())["sections"] == rows
        preview = await call("preview_performance", **drums, **rows[0])
        assert preview["url"].startswith("http://127.0.0.1:")
        reviews = home / "Library/Application Support/BakTune/Reviews"
        (studio,) = reviews.glob(f"session-*/{preview['id']}/review/studio")
        assert (studio / "index.html").is_file()
        assert (studio / "01/data.js").read_text().startswith("const info=")
        print(
            "PASS Codex app-server inventory, analysis, pending proposal and A/B preview"
        )
        # Add two isolated, synthetic performances only after checking the original kit.
        import wave
        from math import pi, sin

        for instrument, frequency in (("guitar", 220), ("bass", 55)):
            filename = f"{instrument}.wav"
            samples = bytearray(96000 * 3)
            for start in (12000, 36000, 60000):
                for index in range(9000):
                    pos = 3 * (start + index)
                    sample = round(1_800_000 * sin(2 * pi * frequency * index / 48000))
                    samples[pos : pos + 3] = sample.to_bytes(3, "little", signed=True)
            with wave.open(str(home / "demo/raw" / filename), "wb") as output:
                output.setparams(
                    (1, 3, 48000, len(samples) // 3, "NONE", "not compressed")
                )
                output.writeframes(bytes(samples))
            track = (await inventory())[filename]
            fields = {
                "instrument": instrument,
                "recordings": [track],
                "bpm": 120,
                "first": 1,
                "last": 1,
                "reference": drums["recordings"][0],
            }
            analysis = await call("measure_window", **fields, limit=1)
            assert analysis["sample_rate"] == 48000 and analysis["rows"]
            more = await call(
                "window_events", id=analysis["id"], offset=analysis["next"]
            )
            assert more["rows"]
            token = await share(instrument, [filename], [instrument], next(iter(files)))
            hint = await call("current_project")
            assert hint["token"] == token and hint["instrument"] == instrument
            assert "binding" not in hint and str(home) not in json.dumps(hint)
            move = {"first": 1, "last": 1, "bar": 1, "beat": 2.5, "ms": -76}
            sent = await call("propose_sections", token=token, sections=[move])
            assert sent["pending_user_review"]
            play = await call(
                "preview_performance", **fields, bar=1, beat=2.5, ms=-76, locale="ko"
            )
            assert set(play["labels"]) == {"A", "B", "C"} and play["locale"] == "ko"
            assert play["url"].startswith("http://127.0.0.1:")
            (plan,) = reviews.glob(f"session-*/{play['id']}/review/plan.json")
            assert (
                json.loads(plan.read_bytes())["sections"]["1"]["versions"]["B"][0][1]
                == -3648
            )
            print(f"PASS Codex {instrument} analysis, kick reference and A/B/C preview")

    finally:
        writer.close()
        if process.returncode is None:
            process.terminate()
        await process.wait()


async def main():
    codex = shutil.which("codex")
    claude = shutil.which("claude")
    if not __debug__:
        raise SystemExit("Enable Python assertions for this check")
    if not (codex or claude):
        raise SystemExit("Install Codex or Claude Code for this optional check")
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        env = {
            "HOME": str(home),
            "CFFIXED_USER_HOME": str(home),
            "PATH": "/usr/bin:/bin:/opt/homebrew/bin",
            "CODEX_HOME": str(home / ".codex"),
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
            "DISABLE_TELEMETRY": "1",
        }

        async def run(*cmd, line=None):
            child = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=home,
                stdin=asyncio.subprocess.PIPE if line else asyncio.subprocess.DEVNULL,
                env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
            try:
                out, _ = await child.communicate(line)
                if child.returncode:
                    raise RuntimeError(f"Failed: {Path(cmd[0]).name}")
                return out
            finally:
                if child.returncode is None:
                    child.terminate()
                    await child.wait()

        async with asyncio.timeout(60):
            await run(sys.executable, "-Es", ROOT / "scripts/demo.py", home / "demo")
            raw = home / "demo/raw"
            await run(
                sys.executable, "-Es", ROOT / "tools/connect.py", raw, "codex", "claude"
            )
            app = home / "Library/Application Support/BakTune"
            runtime = app / "runtime.test"
            runtime.mkdir()
            (runtime / ".venv").symlink_to(sys.prefix)
            shutil.copytree(
                ROOT / "scripts",
                runtime / "scripts",
                ignore=shutil.ignore_patterns("__pycache__", "test_*.py"),
            )
            for name in ("assets", "references", "SKILL.md"):
                (runtime / name).symlink_to(ROOT / name)
            (app / "active").write_text(str(runtime))

            async def desktop(action, **args):
                data = json.dumps({"action": action, **args}).encode() + b"\n"
                out = await run(
                    sys.executable,
                    "-Es",
                    runtime / "scripts/desktop_worker.py",
                    line=data,
                )
                result = json.loads(out)
                assert "error" not in result, result.get("error")
                return result

            async def share(instrument, targets, roles, reference=None):
                # Use the same revision and source checks as the native player.
                folder = str(raw)
                project = str(home / (instrument + ".baktune"))
                tracks = (await desktop("scan", folder=folder))["tracks"]
                ids = {t["name"]: t["id"] for t in tracks}
                chosen = dict(zip(targets, roles, strict=True))
                if reference:
                    chosen[reference] = "kick"
                state = await desktop(
                    "create",
                    folder=folder,
                    project=project,
                    instrument=instrument,
                    bpm=120,
                    confirmed=True,
                    microphones=[ids[key] for key in targets],
                    roles={key: chosen.get(name, "skip") for name, key in ids.items()},
                    reference=ids.get(reference),
                )
                assert not await desktop("share_status")
                token = "synthetic-" + instrument
                await desktop(
                    "share",
                    project=project,
                    summary={
                        "token": token,
                        "id": state["id"],
                        "revision": state["revision"],
                        "targets": targets,
                        "instrument": instrument,
                        "bpm": 120,
                        "rate": 48000,
                        "frames": next(
                            t["frames"] for t in tracks if t["name"] == targets[0]
                        ),
                    },
                )
                return token

            if claude:
                info = await run(claude, "mcp", "get", "baktune")
                assert b"Connected" in info
                print("PASS Claude Code stdio connection")
            else:
                print("SKIP Claude Code not installed")
            if codex:
                await codex_check(codex, home, env, share)
            else:
                print("SKIP Codex not installed")

            # Migrate the same synthetic user. Exercise the real stdio schema
            # and example without a provider turn or a system folder dialog.
            for key, binary in (("claude", claude), ("codex", codex)):
                if not binary:
                    continue
                await run(
                    sys.executable,
                    "-Es",
                    ROOT / "tools/connect.py",
                    "--connect",
                    key,
                )
                (app / "active").write_text(str(runtime))
                if key == "codex":
                    await codex_check(binary, home, env, None)
                else:
                    info = await run(binary, "mcp", "get", "baktune")
                    assert b"Connected" in info and b"--chat" in info
                    print("PASS Claude Code chat registration")


if __name__ == "__main__":
    asyncio.run(main())
