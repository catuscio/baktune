"""Native guitar and bass reviews, using the CLI renderer and decision protocol."""

import json
import tempfile
from pathlib import Path
from uuid import uuid4

import projects
from delivery import sha
from song_review import (
    _check_row,
    _hashes,
    _identifier,
    _inside,
    _int,
    _layer,
    _metadata,
    _number,
    _read,
    _ready,
    _require,
    _save,
    _write,
)
from strings_desktop import _path, desktop_strings
from strings_export import prepare
from strings_review import section


def _settings(req):
    inst = req["instrument"]
    _require(inst in ("guitar", "bass"), "Choose guitar or bass")
    tempo = _number(req["bpm"])
    _require(30 <= tempo <= 300, "Check tempo (30–300 BPM)")
    target = _path(req["target"], suffix=".wav")
    links = [str(_path(p, suffix=".wav")) for p in req.get("linked", [])]
    _require(
        len(links) < 8 and (not links or req.get("confirmed") is True),
        "Confirm linked takes",
    )
    backing = {}
    ref = None
    for i, path in enumerate([req.get("reference"), *req.get("backing", [])]):
        if path:
            source = _path(path, suffix=".wav")
            key = f"{i + 1} · {source.stem}"
            backing[key] = str(source)
            if not i:
                ref = key
    return {
        "target": str(target),
        "linked": links,
        "backing": backing,
        "reference": ref,
        "style": req.get("style") or ("finger" if inst == "bass" else "picked"),
        "division": _int(req.get("division", 16)),
    }


def _analyze(req, row):
    s = {
        **_settings(req),
        "first": _int(row["first"]),
        "last": _int(row["last"]),
        "title": Path(req["target"]).stem,
    }
    report, _ = section(
        s, req["bpm"], req["instrument"], req.get("locale") == "ko", None, 1, True
    )
    rate = report["rate"]
    notes = []
    step = rate * 240 / req["bpm"] / s["division"]
    for n in report["evidence"]["notes"]:
        sample = n["sample"]
        notes.append(
            {
                "sample": sample,
                "seconds": round(sample / rate, 3),
                "grid": round((sample - round(sample / step) * step) * 1000 / rate, 2),
                "delta": n["delta"],
                "gap": n["gap_ms"],
            }
        )
    return s, report, notes


def _moves(row, report, bass, ko):
    rate = report["rate"]
    length = report["frames"]
    ms = _number(row["ms"])
    _require(
        0 < abs(ms) < length * 1000 / rate,
        "Choose a nonzero move within the selected bars",
    )
    d = round(ms * rate / 1000)
    _require(d, "Move at least one sample")
    positions = report["marker_samples"]
    variants = []
    for offset in dict.fromkeys((d, round(d / 2))):
        if not offset:
            continue
        move = offset * 1000 / rate
        label = (
            ("지정" if ko else "Full") if not variants else ("절반" if ko else "Half")
        )
        variant = {"ms": move, "label": f"{label} {move:+.2f} ms"}
        if row.get("sample") is not None:
            sample = _int(row["sample"])
            _require(sample in positions, "Analyze the selected bars again")
            i = positions.index(sample)
            # Place both joins between neighbouring protected attacks. The splice
            # search also checks each shifted position against these windows.
            guard = round(rate * (0.022 if bass else 0.012))
            before = positions[i - 1] if i else None
            after = positions[i + 1] if i + 1 < len(positions) else None
            lo = before + guard + max(0, offset) if before is not None else 0
            hi = after - guard + min(0, offset) if after is not None else length
            windows = [
                [lo, sample - guard + min(0, offset), offset],
                [sample + guard + max(0, offset), hi, 0],
            ]
            _require(
                all(
                    b - a >= abs(offset) + round(rate * (0.012 if bass else 0.005))
                    for a, b, _ in windows
                ),
                "주변 음과 너무 가까워요. 이동량을 줄이거나 앞뒤 마디를 더 포함해 주세요."
                if ko
                else "Not enough room between notes. Reduce the move or include adjacent bars.",
            )
            variant["transitions"] = [
                [v * 1000 / rate for v in window] for window in windows
            ]
        variants.append(variant)
    return variants


def _prepare(req, root):
    ko = req.get("locale") == "ko"
    inst = req["instrument"]
    rows = req["sections"]
    _require(1 <= len(rows) <= 100, "Choose 1–100 sections")
    sections = []
    for row in rows:
        s, report, _ = _analyze(req, row)
        s["variants"] = _moves(row, report, inst == "bass", ko)
        sections.append(s)
    key = uuid4().hex
    spec = {
        "instrument": inst,
        "bpm": req["bpm"],
        "song": Path(req["target"]).stem,
        "same_performance": True,
        "locale": "ko" if ko else "en",
        "sections": sections,
    }
    with tempfile.TemporaryDirectory(dir=root / "versions") as tmp:
        folder = Path(tmp)
        manifest = folder / "settings.json"
        _write(manifest, spec)
        studio = folder / "studio"
        prepare(manifest, studio)
        checks = _hashes(root, studio, len(sections))
        checks.update(proof={}, labels={}, settings=sha(manifest))
        for k in checks["data"]:
            info, _ = _layer(root, studio, checks, k)
            versions = [t for t in info["tracks"] if t["version"]]
            checks["proof"][k] = {
                t["key"]: [t["sha256"], info["dryHashes"][t["key"]]] for t in versions
            }
            checks["labels"][k] = {t["key"]: t["label"] for t in versions}
        _write(folder / "checks.json", checks)
        folder.rename(root / "versions" / key)
    return key


def session(req):
    action = req["action"]
    if action == "take_analyze":
        return {"notes": _analyze(req, req)[2]}
    root = projects.APP / "Strings.baktune"
    (root / "versions").mkdir(parents=True, exist_ok=True)
    with projects.lock(root):
        if action == "take_list":
            recent = []
            for p in sorted(
                (root / "versions").glob("*/settings.json"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            ):
                if p.resolve() != p:
                    continue
                spec = json.loads(p.read_bytes())
                recent.append(
                    {
                        "review": p.parent.name,
                        "name": spec["song"],
                        "instrument": spec["instrument"],
                        "ranges": [[s["first"], s["last"]] for s in spec["sections"]],
                    }
                )
            return {"items": recent}
        key = (
            _prepare(req, root)
            if action == "take_prepare"
            else _identifier(req["review"])
        )
        folder = _inside(root, "versions", key)
        checks = json.loads(_inside(folder, "checks.json").read_bytes())
        studio = folder / "studio"
        manifest = _inside(folder, "settings.json")
        spec = json.loads(_read(manifest, checks["settings"]))
        if action == "take_data":
            info, audio = _layer(root, studio, checks, str(_int(req["section"])))
            return {"info": info, "audio": audio}
        player, timing = _metadata(root, studio, checks)
        plan = {"project": player["storage"], "sections": checks["proof"]}
        snap = _ready(root, plan, player, key)
        for k, row in snap["saved"].items():
            if row:
                _check_row(k, row, checks["proof"][k])
        if action in ("take_save", "take_export"):
            _require(
                _int(req["revision"]) == snap["revision"], "Reopen the latest decisions"
            )
        if action == "take_save":
            _save(req, root, key, snap, checks)
        complete = all(
            r and r.get("approved") and not r.get("flag")
            for r in snap["saved"].values()
        )
        if action == "take_export":
            _require(complete, "Approve every section before export")
            files = {
                "manifest": str(manifest),
                "studio": str(studio),
                "snapshot": str(root / "decisions" / key / "snapshot.json"),
            }
            summary = desktop_strings(dict(action="strings_inspect", **files))
            _require(summary["tracks"] == req["tracks"], "Confirm the same sources")
            return desktop_strings(
                dict(
                    action="strings_export",
                    **files,
                    hashes=summary["hashes"],
                    confirmed=req.get("confirmed"),
                    output=req["output"],
                )
            )
        return {
            **snap,
            "review": key,
            "player": player,
            "timing": timing,
            "labels": checks["labels"],
            "complete": complete,
            "tracks": [spec["sections"][0]["target"], *spec["sections"][0]["linked"]],
            "backing": list(spec["sections"][0]["backing"].values()),
        }
