"""Compare the actual desktop setup decisions on the verified GuitarSet mic files.

Only the folder picker and the installation marker are simulated. Run in a
fresh interpreter. The optional local pack directory is never downloaded.
"""

import argparse
import asyncio
import hashlib
import io
import json
import os
import tempfile
from collections import Counter
from pathlib import Path
from unittest.mock import patch


def close(pulse, goal):
    return bool(pulse and abs(pulse - goal) <= 0.03 * goal)


async def survey(root, args):
    from pulse_next import guitarset

    from agent_session import Conversation
    from mcp_server import bridge
    from models import registry
    from projects import scan
    from session_setup import proposal
    from studio import audio_io

    if not registry.ROOT.resolve().is_relative_to(root) or registry.active():
        raise RuntimeError("Expected a fresh isolated home")
    home = root / "test"
    runtime = home / "runtime.test"
    runtime.mkdir(parents=True)
    (home / "active").write_text(str(runtime))
    folder = root / "take"
    folder.mkdir()
    audio = folder / "Guitar.wav"
    server = Conversation(home, bridge(folder, root / "out", session=home))

    async def call(tool, inputs):
        reply = await server.call_tool(tool, inputs)
        if not isinstance(reply, tuple):
            raise ValueError("Missing structured response")
        return reply[1]

    async def observe(mode, batch, index, target, data):
        # GuitarSet uses 16-bit PCM. The import form requires PCM24 or float.
        # Append eight zero bits to each code in the temporary copy only.
        codes, rate = audio_io.read(io.BytesIO(data), dtype="int32")
        audio_io.write(audio, codes, rate, subtype="PCM_24")
        decoded, recorded_rate = audio_io.read(audio, dtype="int32")
        if recorded_rate != rate or not (decoded == codes).all():
            raise ValueError("PCM widening changed samples")
        before = hashlib.sha256(audio.read_bytes()).digest()
        page = await call("choose_recordings", {})
        summary = page["tempo"]
        candidates = summary["candidates"]
        model = summary.get("model_evidence", {}).get("beats", {})
        if (mode == "dsp" and model) or (mode != "dsp" and model.get("pack") != mode):
            raise ValueError("Unexpected model selection")
        result = await call(
            "suggest_setup",
            {"instrument": "guitar", "recordings": [page["tracks"][0][0]]},
        )
        offered = summary["status"] == "suggested"
        if offered != (summary["bpm"] is not None):
            raise ValueError("Inconsistent automatic BPM")
        hint = proposal(server.session, scan(folder))
        if offered:
            if not hint or hint["bpm"] != summary["bpm"] or not hint["estimated"]:
                raise ValueError("Missing or stale estimate")
            if result.get("requires_confirmation") is not True:
                raise ValueError("Missing confirmation")
        elif hint or not result.get("requires_bpm"):
            raise ValueError("Undecided setup supplied a BPM")
        support = [j for j, v in enumerate(candidates) if close(model.get("bpm"), v)]
        expected = (
            candidates[support[0]]
            if len(candidates) == 2 and len(support) == 1
            else None
        )
        if model.get("matching_candidate") != expected:
            raise ValueError("Inconsistent model correspondence")
        if hashlib.sha256(audio.read_bytes()).digest() != before:
            raise ValueError("Changed source")
        print(
            json.dumps(
                {
                    "mode": mode,
                    "batch": batch,
                    "index": index,
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "status": summary["status"],
                    "correct": close(summary["bpm"], target),
                    "candidates": len(candidates),
                    "contains": any(close(v, target) for v in candidates),
                    "first": bool(candidates and close(candidates[0], target)),
                    "relation": model.get("status"),
                    "pulse": model.get("bpm") is not None,
                    "model_correct": close(model.get("bpm"), target),
                    "supports": support,
                    "matching": expected is not None,
                    "matching_correct": close(expected, target),
                },
                allow_nan=False,
            ),
            flush=True,
        )

    with (
        patch("agent_session.RUNTIME", runtime),
        patch("agent_session.choose_native", return_value=folder),
    ):
        try:
            for mode in ("dsp", args.mode) if args.packs else ("dsp",):
                if mode != "dsp":
                    for key in ("runtime", *registry.dependencies(mode)):
                        registry.manage(
                            "import", key, args.packs / registry.PACKS[key].filename
                        )
                    if registry.active():
                        raise RuntimeError("Import enabled a model")
                    registry.manage("enable", mode)
                    if set(registry.active()) != {mode}:
                        raise RuntimeError("Activation mismatch")
                for i, archive in enumerate(args.zip, args.start):
                    for index, (_, bpm, data) in enumerate(guitarset(archive, batch=i)):
                        await observe(mode, i, index, bpm, data)
        finally:
            server.close_session()


def report(paths, mode):
    """Require paired processing of all six groups before reporting totals."""
    groups = {"dsp": {}, mode: {}}
    for path in paths:
        with path.open() as data:
            for line in data:
                record = json.loads(line)
                key = (record["batch"], record["index"])
                group = groups[record["mode"]]
                if key in group:
                    raise ValueError("Duplicate take")
                group[key] = record
    expected = {(i, n) for i in range(6) for n in range(60)}
    if any(set(group) != expected for group in groups.values()):
        raise ValueError("Expected all 360 takes from both runs")
    for key, base in groups["dsp"].items():
        for metric in ("sha256", "candidates", "contains", "first"):
            if base[metric] != groups[mode][key][metric]:
                raise ValueError("Mismatched audio or DSP decision")
    for name, group in groups.items():
        records = list(group.values())
        paired = [r for r in records if r["candidates"] == 2]
        aligned = [r for r in paired if r["matching"]]
        print(
            json.dumps(
                {
                    "mode": name,
                    "status": Counter(r["status"] for r in records),
                    "relation": Counter(r["relation"] for r in records),
                    "correct_automatic": sum(r["correct"] for r in records),
                    "correct_model": sum(r["model_correct"] for r in records),
                    "pairs": len(paired),
                    "pair_contains": sum(r["contains"] for r in paired),
                    "pair_first": sum(r["first"] for r in paired),
                    "unique_support": len(aligned),
                    "supported_correct": sum(r["matching_correct"] for r in aligned),
                    "supported_first": sum(r["first"] for r in aligned),
                }
            )
        )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("zip", type=Path, nargs="+", metavar="FILE")
    cli.add_argument("--report", action="store_true", help="Read paired JSONL output")
    cli.add_argument("--start", type=int, choices=range(6), default=0)
    cli.add_argument("--packs", type=Path)
    cli.add_argument(
        "--mode", choices=("ensemble", "small", "full"), default="ensemble"
    )
    args = cli.parse_args()
    if args.report:
        report(args.zip, args.mode)
        return
    if len(args.zip) + args.start > 6:
        cli.error("Use one ZIP per 60-clip batch in official order")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        os.environ.update(HOME=str(root), CFFIXED_USER_HOME=str(root))
        asyncio.run(survey(root, args))


if __name__ == "__main__":
    main()
