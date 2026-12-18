"""Make a read-only studio from a verified delivery and its listening windows."""

import argparse
import base64
import hashlib
import io
import json
import tempfile
from pathlib import Path

import numpy as np

from approvals import section_data
from core.tracks import performance
from delivery import ArchiveAudit, inspect, sha
from review_plan import decode, decode_audio
from studio import audio_io, render, write_section


def final_player(plan_path, release, dest, audit: ArchiveAudit | None = None):
    plan_path, release, dest = map(Path, (plan_path, release, dest))
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    receipt = json.loads((release / "receipt.json").read_text())
    if sha(plan_path) != receipt["plan_sha256"]:
        raise ValueError("Release plan changed")
    plan = json.loads(plan_path.read_text())
    if performance(receipt) != performance(plan):
        raise ValueError("Unexpected instrument in the release")
    name_group = performance(receipt).title()
    folder = release / name_group
    report = inspect(folder / "group.json", release / (name_group + ".zip"), audit)
    if any(report[k] != receipt[k] for k in report):
        raise ValueError("Release differs from receipt")
    group = json.loads((folder / "group.json").read_text())
    studio = plan_path.parent / plan["studio"]
    index = (studio / "index.html").read_text()
    payload = index.split("const project=", 1)[1]
    project, offset = json.JSONDecoder().raw_decode(payload)
    timing, _ = json.JSONDecoder().raw_decode(payload[offset:].removeprefix(",timing="))
    if project.get("storage") != plan["project"] or len(project["ranges"]) != len(
        plan["sections"]
    ):
        raise ValueError("Unexpected studio")
    final = {
        k: project[k]
        for k in (
            "song",
            "instrument",
            "bpm",
            "beats",
            "locale",
            "ranges",
            "roles",
            "lanes",
            "titles",
        )
        if k in project
    }
    final.update(mode="final", storage=plan["project"] + "-final", hashes={})
    rate = group["rate"]
    dest.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".listen-") as tmp:
        root = Path(tmp) / "studio"
        for key, row in plan["sections"].items():
            i = int(key)
            start, end = row["start"], row["end"]
            data = studio / f"{i:02}" / "data.js"
            chosen = receipt["choices"][key]
            meta, sounds = section_data(data.read_text())
            h = decode_audio(meta, sounds, chosen["version"])[2]
            if (
                h != chosen["sha256"]
                or meta["sourceStart"] != start
                or meta["frames"] != end - start
            ):
                raise ValueError("Wrong preview window")
            parts = []
            for t, a in zip(meta["tracks"], sounds, strict=True):
                if t["version"]:
                    continue
                raw = base64.b64decode(a, validate=True)
                if hashlib.sha256(raw).hexdigest() != t["sha256"]:
                    raise ValueError("Changed backing layer")
                pcm, sr = audio_io.read(io.BytesIO(raw), always_2d=True)
                if sr != rate:
                    raise ValueError("Unexpected backing rate")
                parts.append((t["key"], t["label"], pcm / meta["gain"], t["boost"]))
            del sounds
            kit = audio_io.read_group(
                [folder / name for name in report["files"]],
                start=start,
                stop=end,
                channels=len(plan["matrix"]),
            )
            mix = kit @ np.asarray(plan["matrix"])
            del kit
            info = {
                k: meta[k]
                for k in (
                    "first",
                    "lo",
                    "hi",
                    "title",
                    "originSec",
                    "beatMap",
                    "lanes",
                    "localRows",
                    "active",
                    "cues",
                    "loopWindow",
                )
                if k in meta
            }
            cuts = []
            previous = 0
            for j, d, length, curve in group["edits"]:
                if j + length <= start:
                    previous = d
                elif j < end:
                    cuts.append(
                        [(j - start) / rate, length / rate, 1000 * d / rate, curve]
                    )
            info.update(localCuts=cuts, initialShift=1000 * previous / rate)
            final["hashes"][key] = write_section(
                root, i, rate, info, [("B", "Final", mix)], parts, mode="final"
            )
            m, pcm, h = decode(root / f"{i:02}" / "data.js", "B")
            if (
                h != final["hashes"][key]["B"]
                or np.max(abs(pcm - mix * m["gain"])) * 32768 > 1.00001
            ):
                raise ValueError("Final preview does not match delivery")
        (root / "index.html").write_text(
            render(final, {"rows": timing["rows"]}), encoding="utf8"
        )
        dest.mkdir()
        for child in root.iterdir():
            child.rename(dest / child.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("plan", "release", "output"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    final_player(args.plan, args.release, args.output)
    print(args.output / "index.html")
