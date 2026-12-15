"""Build a synthetic, multi-mic review session with no external audio."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from audition import render as apply_map
from delivery import dry_hash
from studio import StudioProject, audio_io, render, write_section

RATE = 48000
BPM = 120
BAR = RATE * 2
MIX = np.array([[0.58, 0.58], [0.38, 0.38], [0.38, 0.14], [0.14, 0.38]])


def instrument(kind, t, rng):
    noise = rng.standard_normal(len(t))
    if kind == "K":
        return (
            np.sin(2 * np.pi * (51 * t + 3 * (1 - np.exp(-t * 48))))
            * np.exp(-t * 13)
            * 0.6
        )
    if kind == "S":
        return (0.13 * noise + 0.31 * np.sin(2 * np.pi * 184 * t)) * np.exp(-t * 17)
    if kind == "H":
        return 0.045 * np.diff(noise, prepend=0) * np.exp(-t * 45)
    if kind == "R":
        return 0.03 * np.diff(noise, prepend=0) * np.exp(-t * 5)
    if kind == "G":
        return (
            0.09
            * (np.sin(t * 2 * np.pi * 330) + np.sin(t * 2 * np.pi * 494))
            * np.exp(-t * 10)
        )
    return 0.16 * np.sin(t * 2 * np.pi * 82.4) * np.exp(-t * 7)


def synth():
    rng = np.random.default_rng(2741)
    kit = np.zeros((BAR * 4, 4))
    backing = np.zeros((len(kit), 2))
    rows = []

    def add(dst, at, kind, level):
        stop = min(len(dst), at + RATE)
        dst[at:stop] += instrument(kind, np.arange(stop - at) / RATE, rng) * level

    for bar in range(4):
        for q in range(0, 16, 2):
            at = bar * BAR + q * BAR // 16
            drum = "K" if q in (0, 8, 10) else "S" if q in (4, 12) else "H"
            error = 26 if (bar, q) == (0, 12) else -19 if (bar, q) == (2, 8) else 0
            hit = at + round(error * RATE / 1000)
            if drum in "KS":
                add(kit[:, int(drum == "S")], hit, drum, 1)
                rows.append(
                    [bar + 1, q, drum, error, -error, 0, 0 if drum == "K" else None]
                )
            add(kit[:, 2], hit, "R" if q == 0 else "H", 0.85)
            add(kit[:, 3], hit + 37, "R" if q == 0 else "H", 0.7)
            add(backing[:, 0], at, "G", 0.9 if q % 4 == 0 else 0.55)
            if drum == "K":
                add(backing[:, 1], at, "B", 1)
    for channel, delay in [(2, 125), (3, 148)]:
        kit[delay:, channel] += kit[:-delay, :2].sum(axis=1) * 0.16
    return kit, backing, rows


def _edits(anchor: float, shift: int):
    return [
        [
            round((anchor - 0.11) * RATE),
            round(-shift * RATE / 1000),
            round(0.04 * RATE),
            "half",
        ],
        [round((anchor + 0.11) * RATE), 0, round(0.04 * RATE), "half"],
    ]


def cuts(mapping):
    return [
        [j / RATE, size / RATE, d * 1000 / RATE, curve] for j, d, size, curve in mapping
    ]


def make_demo(root, locale="en", mode="review", many=False):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    audio, backing, rows = synth()
    studio = root / "studio"
    raw = root / "raw"
    raw.mkdir()
    sources = []
    for i, name in enumerate(["Kick", "Snare", "Overhead L", "Overhead R"]):
        path = raw / f"{i + 1:02} {name}.wav"
        audio_io.write(path, audio[:, i], RATE, subtype="PCM_24")
        audio[:, i] = audio_io.read(path)[0]
        sources.append(
            {
                "file": str(path.relative_to(root)),
                "name": path.name,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        )
    project = StudioProject(
        synthetic=True,
        song="Paper Lanterns",
        bpm=BPM,
        beats=4,
        ranges=["1–2", "3–4"],
        mode=mode,
        locale=locale,
        # Preserve approvals in legacy demo sessions.
        storage="drum-tighten:example:" + root.name,
        lanes=[{"key": "guitar", "label": "Guitar"}, {"key": "bass", "label": "Bass"}],
        titles={"1": "스네어 백비트", "2": "킥이 돌아오는 순간"}
        if locale == "ko"
        else {"1": "Backbeat", "2": "Kick return"},
        hashes={},
    )
    sections = {}
    for i, (anchor, ms) in enumerate([(1.5, 26), (1, -19)], 1):
        start = (i - 1) * BAR * 2
        end = start + BAR * 2
        x = audio[start:end]

        options = {"A": [], "B": _edits(anchor, ms), "C": _edits(anchor, round(ms / 2))}
        if many:
            for j in range(3, 18):
                options[chr(65 + j)] = _edits(anchor, j)

        labels = {"A": "Original", "B": "Aligned", "C": "Relaxed"}
        layers = []
        hashes = {}
        for key, mapping in options.items():
            if mode == "final" and key != "B":
                continue
            z = apply_map(x, mapping)
            hashes[key] = dry_hash(z)
            layers.append((key, labels.get(key, "Variation " + key), z @ MIX))
        first = 2 * i - 1
        info = {
            "sourceStart": start,
            "dryHashes": hashes,
            "first": first,
            "lo": first,
            "hi": first + 1,
            "title": project["titles"][str(i)],
            "desc": "기타와 드럼을 함께 들어보세요. 다음 박까지 자연스럽게 이어지나요?"
            if locale == "ko"
            else "Check the drum against the guitar. Listen past the next beat.",
            "localCuts": cuts(options["B"]),
            "loopWindow": {
                "label": "타격" if locale == "ko" else "Focus",
                "start": anchor - 0.45,
                "end": anchor + 0.65,
                "anchor": anchor,
            },
            "alternatives": {
                k: {"cuts": cuts(v)} for k, v in options.items() if k not in ("A", "B")
            },
        }
        parts = [
            ("guitar", "Guitar", backing[start:end, :1]),
            ("bass", "Bass", backing[start:end, 1:]),
        ]
        project["hashes"][str(i)] = write_section(
            studio, i, RATE, info, layers, parts, mode=mode
        )
        sections[str(i)] = {"start": start, "end": end, "versions": options}
    (studio / "index.html").write_text(render(project, {"rows": rows}), encoding="utf8")
    plan = {
        "project": project["storage"],
        "studio": "studio",
        "sources": sources,
        "matrix": MIX.tolist(),
        "sections": sections,
    }
    if mode == "review":
        (root / "plan.json").write_text(json.dumps(plan, indent=2))
    return plan


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    cli.add_argument("--locale", choices=["en", "ko"], default="en")
    cli.add_argument("--mode", choices=["review", "final"], default="review")
    cli.add_argument("--many", action="store_true")
    args = cli.parse_args()
    make_demo(args.directory, args.locale, args.mode, args.many)
    print(args.directory / "studio" / "index.html")
