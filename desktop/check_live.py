"""Run the Mac conversation protocol in a disposable home with synthetic audio."""

import argparse
import asyncio
import os
import re
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch

from agent_session import Conversation
from demo import RATE, synth
from mcp_server import bridge
from session_setup import retire_estimate
from studio import audio_io


def write_song(folder):
    kit, backing, _ = synth()
    folder.mkdir()
    for i, label in enumerate(["Kick", "Snare", "Overhead L", "Overhead R"]):
        audio_io.write(
            folder / f"{i + 1:02} {label}.wav", kit[:, i], RATE, subtype="PCM_24"
        )
    for i, name in enumerate(["Guitar", "Bass"]):
        audio_io.write(
            folder / f"{5 + i:02} {name}.wav", backing[:, i], RATE, subtype="PCM_24"
        )


def capture(directory, home, locale, name):
    if not directory:
        return
    if not re.fullmatch(r"[a-z-]+", name):
        raise ValueError("Unexpected screenshot name")
    directory.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(home / f"{name}.png", directory / f"{name}-{locale}.png")


async def probe(args, home):
    support = home / "Library/Application Support/BakTune"
    runtime = support / "runtime.example"
    runtime.mkdir(parents=True)
    (home / ".probe").touch()
    if args.screens:
        (home / ".screens").touch()
    (support / "active").write_text(str(runtime))
    song = home / "Paper Lanterns"
    write_song(song)
    catalog = bridge(song, support / "catalog", session=support)
    server = Conversation(support, catalog)

    async def call(name, **kwargs):
        result = await server.call_tool(name, kwargs)
        assert isinstance(result, tuple)
        return result[1]

    with (
        patch("agent_session.RUNTIME", runtime),
        patch("agent_session.choose_native", return_value=song),
    ):
        page = await call("choose_recordings")
        assert page["tempo"]["bpm"] == 120 and page["tempo"]["status"] == "suggested"
        assert (await call("current_project"))["status"] == "not_shared"
        recordings = [row[0] for row in page["tracks"]]
        indices = {"drums": [0, 1, 2, 3], "guitar": [4], "bass": [5]}[args.instrument]
        setup = {
            "instrument": args.instrument,
            "recordings": [recordings[i] for i in indices],
            "reference": recordings[4 if args.instrument == "drums" else 0],
        }
        if args.instrument != "drums":
            await call("suggest_setup", **setup)
        assert server.session
        client = await asyncio.create_subprocess_exec(
            str(args.binary.resolve()),
            env={
                **os.environ,
                "HOME": str(home),
                "CFFIXED_USER_HOME": str(home),
                "BAKTUNE_PROBE_HOME": str(home),
                "BAKTUNE_LIVE_PROBE": args.locale,
                "BAKTUNE_LIVE_PART": args.instrument,
                "BAKTUNE_AGENT_SCOPE": str(song),
                "BAKTUNE_CONNECTION": server.session.name,
                "BAKTUNE_AGENT_RUNTIME": str(runtime),
            },
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        try:
            assert client.stdout
            data = None
            async with asyncio.timeout(150):
                async for line in client.stdout:
                    text = line.decode(errors="replace").strip()
                    print(text, flush=True)
                    if text.startswith("PROBE SCREEN "):
                        capture(args.screens, home, args.locale, text.split()[-1])
                    if text == "PROBE SETUP":
                        assert args.instrument == "drums"
                        await call("suggest_setup", **setup)
                    if text == "PROBE EXPIRE":
                        assert args.instrument == "drums"
                        retire_estimate(server.session)
                    if text == "PROBE REGROUP":
                        assert args.instrument == "drums"
                        await call("suggest_setup", **setup, bpm=126)
                    if text == "PROBE COMPARISON":
                        assert (server.session / "progress").read_text() == (
                            "runtime.example\ncomparison"
                        )
                    if text == "PROBE INSPECT":
                        assert (
                            server.session / "progress"
                        ).read_text() == "runtime.example\nshared"
                        data = await call("current_project")
                        assert (
                            data["instrument"] == args.instrument
                            and data["analysis"]
                            and data["bpm"] == 120
                        )
                        assert "next_step" in data
                        assert data["targets"] == [
                            page["tracks"][i][1] for i in indices
                        ]
                        page1 = await call(
                            "inspect_passage", token=data["token"], first=1, last=2
                        )
                        assert page1["rows"]
                    if text in ("PROBE QUEUE", "PROBE PLAYING", "PROBE AUTO"):
                        assert data is not None
                        latest = await call("current_project")
                        assert latest["instrument"] == args.instrument
                        if text == "PROBE QUEUE":
                            assert latest["token"] == data["token"]
                        else:
                            assert latest["token"] != data["token"]
                        data = latest
                        row = {
                            "first": 1,
                            "last": 2,
                            "bar": 1,
                            # The synthetic bass plays beats 1, 3 and the offbeat after 3.
                            "beat": 3 if args.instrument == "bass" else 4,
                            "ms": {
                                "PROBE QUEUE": -24,
                                "PROBE PLAYING": -12,
                                "PROBE AUTO": 8,
                            }[text],
                        }
                        await call(
                            "propose_sections", token=latest["token"], sections=[row]
                        )
                    if text == "PROBE DECISION":
                        saved = await call("current_project")
                        assert saved["choices"][0]["revisit"]
                        assert not saved["choices"][0]["selected"]
                    if text == "PROBE DONE live":
                        return
                    if text.startswith("PROBE ERROR"):
                        break
            raise RuntimeError("Live player did not complete")
        finally:
            if client.returncode is None:
                client.terminate()
            await client.wait()
            server.close_session()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--locale", choices=["ko", "en"], default="en")
    parser.add_argument(
        "--instrument", choices=["drums", "guitar", "bass"], default="drums"
    )
    parser.add_argument("--screens", type=Path)
    with tempfile.TemporaryDirectory(
        dir="/private/tmp", prefix="baktune-live-"
    ) as temp:
        asyncio.run(probe(parser.parse_args(), Path(temp)))
