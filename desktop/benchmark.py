"""Disposable 16-channel baseline for the existing Python engine on macOS."""

import argparse
import asyncio
import json
import resource
import sys
import tempfile
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from analyze import analyze
from demo import make_demo
from prepare import prepare


def payload(data, encoder):
    text = json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return {
        "bytes": len(text.encode()),
        "tokens": len(encoder.encode_ordinary(text)) if encoder else None,
    }


async def agent_run(root, encoding):
    """Exercise a 4 minute, 30-track synthetic set through the installed MCP SDK."""
    from importlib import import_module

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    from demo import RATE, synth
    from studio import audio_io

    encoder = import_module("tiktoken").get_encoding(encoding) if encoding else None
    folder = root / "raw"
    output = root / "reports"
    folder.mkdir()
    kit, band, _ = synth()
    tracks = {}
    for i, role in enumerate(
        ["kick", "snare", "bottom", "hat"]
        + ["tom"] * 6
        + ["oh"] * 18
        + ["rhythm", "bass"]
    ):
        channel = (
            band[:, i - 28] if i >= 28 else kit[:, (0, 1, 1, 2)[i] if i < 4 else i % 4]
        )
        name = f"{role}-{i + 1:02}.wav"
        block = root / "block.wav"
        audio_io.write(block, channel * (1 - i / 100), RATE, subtype="PCM_24")
        with (
            wave.open(str(block)) as source,
            wave.open(str(folder / name), "wb") as target,
        ):
            target.setparams(source.getparams())
            frames = source.readframes(source.getnframes())
            for _ in range(30):
                target.writeframesraw(frames)
        tracks.setdefault(role, []).append(name)
    params = StdioServerParameters(
        command=sys.executable,
        args=[
            "-Es",
            str(Path(__file__).resolve().parents[1] / "scripts/mcp_server.py"),
            "--root",
            str(folder),
            "--output",
            str(output),
        ],
        env={"HOME": str(root)},
    )
    timings = {}
    ready = time.monotonic()
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        await session.initialize()
        startup = time.monotonic() - ready

        async def measure(key, name, **arguments):
            start = time.monotonic()
            result = await session.call_tool(name, arguments)
            elapsed = time.monotonic() - start
            data = result.structuredContent
            if result.isError or not data:
                raise RuntimeError(f"{key} failed: {result.content!r}")
            timings[key] = {"seconds": round(elapsed, 5), **payload(data, encoder)}
            return data

        raw = await measure("inventory", "inventory")
        compact = await measure("inventory_compact", "inventory", compact=True)
        items = compact["result"][0]["tracks"]
        if len(items) != len(raw["result"]) or len(items) != 30:
            raise ValueError("Inventory truncated")
        mapping = {name: key for key, name, _ in items}
        roles = {role: [mapping[f] for f in names] for role, names in tracks.items()}
        cold = await measure("drums", "screen_drums", tracks=roles, bpm=120)
        warm = await measure("drums_repeat", "screen_drums", tracks=roles, bpm=120)
        if cold["candidates"] != warm["candidates"]:
            raise ValueError("Unstable analysis")
        await measure("two_bars", "drum_hits", id=warm["id"], first=1, last=2)
        for instrument, role in (("guitar", "rhythm"), ("bass", "bass")):
            args = {
                "instrument": instrument,
                "target": roles[role][0],
                "backing": {"kick": roles["kick"][0]},
                "reference": "kick",
                "first": 1,
                "last": 4,
                "bpm": 120,
            }
            full = await measure(instrument, "strings", **args)
            short = await measure(
                instrument + "_compact", "strings", compact=True, **args
            )
            if short["total"] != len(full["notes"]) or short["total"] == 0:
                raise ValueError("Inconsistent measurement count")
            timings[instrument + "_compact"].update(
                total=short["total"], returned=len(short["rows"])
            )
            page = short
            notes = list(short["rows"])
            while page["next"] is not None:
                if page["next"] != len(notes):
                    raise ValueError("Invalid cursor")
                page = await measure(
                    f"{instrument}_page_{len(notes)}",
                    "string_notes",
                    id=short["id"],
                    offset=len(notes),
                )
                if not page["rows"]:
                    raise ValueError("Empty continuation")
                notes.extend(page["rows"])
            if [row[0] for row in notes] != [note["sample"] for note in full["notes"]]:
                raise ValueError("Paged attacks differ from the full response")
    peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return {
        "encoding": encoding,
        "audio_seconds": 240,
        "tracks": 30,
        "input_bytes": sum(p.stat().st_size for p in folder.iterdir()),
        "report_bytes": sum(p.stat().st_size for p in output.rglob("*") if p.is_file()),
        "child_peak_bytes": peak if sys.platform == "darwin" else peak * 1024,
        "startup_seconds": round(startup, 5),
        "measurements": timings,
    }


def project_run(root, tracks, edits):
    from projects import dispatch

    folder = str(root)
    project = root / "Test.baktune"
    names = {name: role for role, files in tracks.items() for name in files}

    def call(action, **kw):
        start = time.monotonic()
        result = dispatch({"action": action, "project": str(project), **kw})
        print(action, round(time.monotonic() - start, 4), result.get("cached", ""))
        return result

    files = call("scan", folder=folder)["tracks"]
    roles = {t["id"]: names[t["name"]] for t in files if t["name"] in names}
    assert len(roles) == 16
    state = call(
        "create",
        folder=folder,
        bpm=120,
        roles={t["id"]: roles.get(t["id"], "skip") for t in files},
        microphones=list(roles),
    )
    assert not call("analyze")["cached"]
    assert call("analyze")["cached"]

    def size():
        return sum(p.stat().st_size for p in project.rglob("*") if p.is_file())

    initial = size()
    start = time.monotonic()
    revision = state["revision"]
    for i in range(edits):
        view = call(
            "song_prepare",
            revision=revision,
            sections=[
                {
                    "first": 1,
                    "last": 1,
                    "bar": 1,
                    "beat": 4,
                    "ms": -(i + 1) * min(1, 25 / edits),
                }
            ],
        )
        revision = view["projectRevision"]
        if (i + 1) % 10 == 0:
            print(
                "edits",
                i + 1,
                "peak RSS",
                resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            )
    print(
        edits,
        "desktop edits",
        round(time.monotonic() - start, 3),
        "s",
        size() - initial,
        "bytes",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "peak RSS",
    )


def run(root, args):
    # Keep generator inputs outside the visible recording set.
    make_demo(root / ".seed")
    inputs = sorted((root / ".seed/raw").glob("*.wav"))
    tracks = {}
    sources = []
    for i, role in enumerate(
        ["kick", "snare", "bottom", "hat"] + ["tom"] * 6 + ["oh"] * 6
    ):
        name = f"Mic{i + 1:02}.wav"
        with (
            wave.open(str(inputs[i % 4])) as src,
            wave.open(str(root / name), "wb") as out,
        ):
            out.setparams(src.getparams())
            block = src.readframes(48000 * 4)
            for _ in range(75):
                out.writeframesraw(block)
        tracks.setdefault(role, []).append(name)
        sources.append({"name": name, "file": name})
    config = root / "input.json"
    config.write_text(json.dumps({"bpm": 120, "downbeat_sec": 0, "tracks": tracks}))
    print("WAV bytes", sum(p.stat().st_size for p in root.glob("*.wav")))
    if args.projects:
        project_run(root, tracks, args.edits)
        return
    for i in range(2):
        start = time.monotonic()
        analyze(config, root / f"analysis{i}")
        print(
            "analysis",
            i + 1,
            round(time.monotonic() - start, 3),
            "peak RSS",
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        )
    start = time.monotonic()
    for i in range(10):
        edits = [[64000, -48 * (i + 1), 1200, "half"], [78000, 0, 1200, "half"]]
        config.write_text(
            json.dumps(
                {
                    "aligned": True,
                    "song": "Bench",
                    "project": f"trial{i}",
                    "bpm": 120,
                    "sources": sources,
                    "matrix": [[1 / 16]] * 16,
                    "sections": {
                        "1": {
                            "start": 0,
                            "end": 96000,
                            "versions": {"A": [], "B": edits},
                        }
                    },
                }
            )
        )
        prepare(config, root / f"preview{i}", synthetic=True)
    print(
        "ten edits",
        round(time.monotonic() - start, 3),
        "seconds",
        "bytes",
        sum(p.stat().st_size for p in root.glob("preview*/**/*") if p.is_file()),
        "peak RSS",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--projects", action="store_true")
    mode.add_argument(
        "--agent",
        action="store_true",
        help="Time synthetic MCP responses (requires 1.1 GB temporary space)",
    )
    parser.add_argument(
        "--encoding",
        choices=["o200k_base", "cl100k_base"],
        help="Count structured JSON tokens with the optional tiktoken package",
    )
    parser.add_argument("--edits", type=int, default=10)
    args = parser.parse_args()
    if args.encoding and not args.agent:
        parser.error("--encoding requires --agent")
    if not 1 <= args.edits <= 200:
        parser.error("Choose 1 to 200 edits")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        if args.projects:
            import os

            # The picker rejects the whole home directory, including a temporary one.
            os.environ["HOME"] = str(root)
            root = root / "Song"
            root.mkdir()
        if args.agent:
            print(json.dumps(asyncio.run(agent_run(root, args.encoding)), indent=2))
        else:
            run(root, args)
