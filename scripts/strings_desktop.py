"""Inspect isolated-instrument selections without opening untrusted HTML."""

import hashlib
import json
import re
from pathlib import Path
from uuid import uuid4

from strings_export import export


def _path(value, *, directory=False, suffix=""):
    path = Path(value)
    if (
        not path.is_absolute()
        or path.resolve(strict=True) != path
        or not (path.is_dir() if directory else path.is_file())
        or (suffix and path.suffix.lower() != suffix)
    ):
        raise ValueError("Choose original files and folders without symlinks.")
    return path


def _json(path):
    with path.open("rb") as stream:
        raw = stream.read(4 * 1024 * 1024 + 1)
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("Use settings and approvals up to 4 MiB each.")
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def desktop_strings(req):
    manifest = _path(req["manifest"], suffix=".json")
    studio = _path(req["studio"], directory=True)
    snapshot = _path(req["snapshot"], suffix=".json")
    spec, settings_hash = _json(manifest)
    state, approvals_hash = _json(snapshot)
    instrument = spec["instrument"]
    rows = spec["sections"]
    if (
        instrument not in ("guitar", "bass")
        or spec.get("same_performance") is not True
        or not isinstance(rows, list)
        or not 1 <= len(rows) <= 100
        or state.get("schema") != 2
        or state.get("mode") != "review"
        or not re.fullmatch(r"isolated-v1-[0-9a-f]{64}", state.get("project", ""))
        or set(state["saved"]) != {str(i + 1) for i in range(len(rows))}
    ):
        raise ValueError("Choose a guitar or bass export comparison and its decisions.")
    # Only inspect names and approval flags here. The musician sees all
    # referenced audio paths before permitting the worker to read any WAVs.
    _path(studio / "index.html")
    analysis_path = _path(studio / "analysis.json")
    analysis = (
        _json(analysis_path)[0]
        if analysis_path.stat().st_size <= 4 * 1024 * 1024
        else None
    )
    tracks = []
    backing = []
    choices = []
    for i, row in enumerate(rows, 1):
        _path(studio / f"{i:02}" / "data.js")
        group = [row["target"], *row.get("linked", [])]
        if not 1 <= len(group) <= 8 or (tracks and group != tracks):
            raise ValueError(
                "Keep one performance and channel order for every section."
            )
        tracks = group
        for path in row.get("backing", {}).values():
            if path not in backing:
                backing.append(path)
        saved = state["saved"][str(i)] or {}
        code = saved.get("approved")
        if (
            not isinstance(code, str)
            or not re.fullmatch("[A-Z]", code)
            or saved.get("flag") is not False
            or saved.get("unknown")
            or saved.get("invalid")
        ):
            raise ValueError(f"Resolve section {i} before exporting.")
        if type(row["first"]) is not int or type(row["last"]) is not int:
            raise ValueError("Check the bar range.")
        checks = (
            analysis[i - 1]["variants"].get(code, {}).get("audit", [])
            if analysis is not None
            else []
        )
        choices.append(
            {
                "first": row["first"],
                "last": row["last"],
                "code": code,
                "review": code != "A"
                and (analysis is None or any(a["review"] for a in checks)),
            }
        )
    if any(
        not isinstance(path, str) or not Path(path).is_absolute()
        for path in [*tracks, *backing]
    ):
        raise ValueError("Choose absolute paths to the performance and backing files.")
    pins = {manifest: settings_hash, snapshot: approvals_hash}
    if req["action"] == "strings_inspect":
        return {
            "instrument": instrument,
            "tracks": tracks,
            "backing": backing,
            "choices": choices,
            "hashes": [settings_hash, approvals_hash],
        }
    if (
        req["action"] != "strings_export"
        or req.get("confirmed") is not True
        or req.get("hashes") != list(pins.values())
    ):
        raise ValueError("Recheck the settings and confirm the performance.")
    for source in [*tracks, *backing]:
        _path(source, suffix=".wav")
    parent = _path(req["output"], directory=True)
    if parent.is_relative_to(studio):
        raise ValueError("Choose a destination outside the comparison folder.")
    dest = parent / f"BakTune-{instrument}-{uuid4().hex}"
    export(manifest, studio, snapshot, dest, expected=pins)
    return {"folder": str(dest), "count": len(tracks)}
