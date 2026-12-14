"""Inventory audio read-only; package explicitly mapped, aligned A/B review sections."""

import argparse
import json
import re
import unicodedata
from pathlib import Path

import audio_io
from build import StudioProject, render
from section import write_section

PATTERNS = {
    "vocal": r"vox|vocals?|vo|bgv|보컬|코러스",
    "click": r"click|metronome|클릭|메트로놈",
    "bass": r"bass|베이스",
    "guitar": r"gtr|guitars?|기타",
    "keys": r"keys|piano|synth|피아노|건반",
    "drum": r"drums?|kit|드럼",
    "kick": r"kick|bd|킥",
    "snare": r"snare|sd|sn|스네어",
    "oh": r"oh|overhead|오버헤드",
    "room": r"room|룸",
    "hat": r"hh|hihat|하이햇",
    "tom": r"tom|탐",
    "mix": r"master|mix|mr|믹스|마스터",
}


def inventory(folder):
    folder = folder.resolve(strict=True)
    rows = []
    for f in sorted(folder.rglob("*")):
        if (
            f.is_symlink()
            or not f.is_file()
            or f.suffix.lower()
            not in {
                ".wav",
                ".wave",
                ".aiff",
                ".aif",
                ".aifc",
                ".flac",
                ".caf",
                ".bwf",
                ".m4a",
                ".mp3",
                ".ogg",
            }
        ):
            continue
        name = unicodedata.normalize("NFC", f.stem)
        tokens = re.split(r"[^a-z가-힣]+", name.lower())
        hints = [
            k
            for k, pat in PATTERNS.items()
            if any(re.fullmatch(pat, t) for t in tokens)
        ]
        evidence = "filename" if hints else None
        for parent in f.parents:
            if hints:
                break
            folder_tokens = re.split(
                r"[^a-z가-힣]+", unicodedata.normalize("NFC", parent.name).lower()
            )
            hints = [
                k
                for k, pat in PATTERNS.items()
                if any(re.fullmatch(pat, t) for t in folder_tokens)
            ]
            if hints:
                evidence = parent.name
            if parent == folder:
                break
        item = {
            "path": str(f.relative_to(folder)),
            "label": name,
            "hints": hints,
            "evidence": evidence,
            "use": "review",
        }
        try:
            meta = audio_io.info(f)
            item.update(
                rate=meta.samplerate, frames=meta.frames, channels=meta.channels
            )
        except (RuntimeError, OSError) as exc:
            item["error"] = str(exc)
        rows.append(item)
    return {"root": str(folder.resolve()), "files": rows}


def package(manifest, dest):
    cfg = json.loads(manifest.read_text())
    mode = cfg.get("mode", "review")
    source = (manifest.parent / cfg["root"]).resolve(strict=True)
    if dest.exists():
        raise FileExistsError(dest)
    versions = {}
    parts = []
    roles = {}
    pairs = {}
    seen = set()
    rates = set()
    for i, row in enumerate(cfg["files"]):
        use = row["use"]
        if use == "skip":
            continue
        if not re.fullmatch("[A-Z]", use) and use not in (
            "invB",
            "part",
            "click",
            "vocal",
            "micA",
            "micB",
        ):
            raise ValueError("Confirm use or skip: " + row["path"])
        path = (source / row["path"]).resolve(strict=True)
        if path in seen or not path.is_relative_to(source):
            raise ValueError("Duplicate or outside source: " + str(path))
        seen.add(path)
        meta = audio_io.info(path)
        if meta.channels not in (1, 2) or meta.frames <= 0:
            raise ValueError("Expected mono or stereo audio: " + str(path))
        rates.add((meta.samplerate, meta.frames))
        key = "stem" + str(i)
        if use in ("part", "click", "vocal"):
            roles[key] = use
            parts.append((key, row["label"], path))
            continue
        if use.startswith("mic"):
            group = row.get("group", "").strip()
            if not group:
                raise ValueError("Missing mic group: " + row["path"])
            pair = pairs.setdefault(group, {"label": group})
            side = use[-1].lower()
            if side in pair:
                raise ValueError("Duplicate mic side: " + group)
            pair[side] = key
        else:
            key = use
        if key in versions:
            raise ValueError("Duplicate version: " + key)
        versions[key] = (key, row["label"], path)
    if mode == "final" and set(versions) != {"B"}:
        raise ValueError("Use B alone for the final mix")
    if mode == "review" and not {"A", "B"} <= versions.keys():
        raise ValueError("Need drum A and B")
    if any(set(p) != {"label", "a", "b"} for p in pairs.values()):
        raise ValueError("Incomplete mic pair")
    if len(rates) != 1:
        raise ValueError(
            "Sample rates or lengths differ. Verify common origin and exports."
        )
    if cfg.get("aligned") is not True:
        raise ValueError("Verify alignment, overlaps and source selection first")
    rate, frames = rates.pop()
    first = cfg["first"]
    bpm = cfg["bpm"]
    if not 0 < bpm < 400 or cfg.get("beats", 4) != 4:
        raise ValueError("Expected fixed BPM and 4/4")
    sections = cfg["sections"]
    if not sections:
        raise ValueError("No sections")
    spans = []
    for s in sections:
        start = round((s["first"] - first) * 240 * rate / bpm)
        end = round((s["last"] + 1 - first) * 240 * rate / bpm)
        if not (0 <= start < end <= frames):
            raise ValueError("Section outside audio")
        spans.append((start, end))
    project = StudioProject(
        song=cfg["song"],
        bpm=bpm,
        beats=4,
        ranges=[f"{s['first']}–{s['last']}" for s in sections],
        roles=roles,
        pairs=list(pairs.values()),
        mode=mode,
        locale=cfg.get("locale", "en"),
        titles={str(i): s.get("title", "") for i, s in enumerate(sections, 1)},
        hashes={},
        storage=cfg.get("storage", "review:" + cfg["song"] + ":" + dest.name),
    )
    render(project)
    dest.mkdir(parents=True, exist_ok=False)

    def read(layer, start, end):
        key, label, path = layer
        x, _ = audio_io.read(
            path, start=start, stop=end, always_2d=True, dtype="float32"
        )
        return key, label, x, 6 if roles.get(key) == "vocal" else 0

    for idx, (s, (start, end)) in enumerate(zip(sections, spans, strict=True), 1):
        info = {
            "first": s["first"],
            "lo": s["first"],
            "hi": s["last"],
            "title": s.get("title", ""),
            "desc": s.get("desc", ""),
            "originSec": cfg.get("originSec", (first - 1) * 240 / bpm) + start / rate,
        }
        project["hashes"][str(idx)] = write_section(
            dest,
            idx,
            rate,
            info,
            [read(layer, start, end) for layer in versions.values()],
            [read(layer, start, end) for layer in parts],
            mode=mode,
        )
    (dest / "index.html").write_text(render(project), encoding="utf8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("action", choices=["scan", "pack"])
    cli.add_argument("source", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    if args.action == "scan":
        if not args.source.is_dir():
            cli.error("Expected a stem directory")
        data = inventory(args.source)
        with args.output.open("x") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    else:
        package(args.source, args.output)
