"""Study a closed drum map or prepare an unapproved A/B review in a new project."""

import argparse
import hashlib
import json
import re
import tempfile
import unicodedata
from pathlib import Path

import projects
from core.tracks import MICS
from delivery import pcm24_info, safe_names, sha
from legacy_pcm import compare
from timing_map import SongGrid


def _windows(spec, grid, frames):
    """Keep each excursion from zero delay and every source handle in a single window."""
    start, length = spec["start"], spec["frames"]
    if (
        type(start) is not int
        or type(length) is not int
        or not 0 <= start < start + length <= frames
    ):
        raise ValueError("Invalid archive range")
    groups = []
    edits = []
    delay = last = first = last_bar = 0
    for entry in spec["edits"]:
        if not isinstance(entry, list) or len(entry) not in (3, 4):
            raise ValueError(
                "Expected a fade position, delay, length and optional curve"
            )
        j, new, size = entry[:3]
        curve = entry[3] if len(entry) == 4 else "linear_sum"
        if (
            any(type(v) is not int for v in (j, new, size))
            or size < 2
            or not last <= j < j + size <= length
            or curve not in ("linear_sum", "half", "power")
        ):
            raise ValueError("Invalid fade in archive")
        last = j + size
        pos = start + j
        left = pos - max(0, delay, new)
        right = pos + size - min(0, delay, new)
        if left < 0 or right > frames:
            raise ValueError("Source handle outside the recording")
        lo = grid.locate(left)
        hi = grid.locate(right - 1)
        if not edits:
            first, last_bar = lo, hi
        else:
            first, last_bar = min(first, lo), max(last_bar, hi)
        edits.append([pos, new, size, curve])
        if len(edits) > 512:
            raise ValueError("A closed shift spans more than 512 fades")
        delay = new
        if delay == 0:
            if not any(e[1] for e in edits):
                raise ValueError("A zero-only edit is not a timing move")
            # Group overlapping bars, including a handle reaching back into an earlier group.
            while groups and groups[-1][1] >= first:
                a, b, previous = groups.pop()
                first, last_bar = min(a, first), max(b, last_bar)
                if len(previous) + len(edits) > 512:
                    raise ValueError("Overlapping bars contain more than 512 fades")
                edits = previous + edits
            groups.append((first, last_bar, edits))
            edits = []
    if delay or not groups:
        raise ValueError("Supply an edited map that returns to zero delay")
    if len(groups) > 100:
        raise ValueError("More than 100 independent reviews in this group")
    sections = []
    for first, last_bar, rows in groups:
        base = grid.sample(first)
        end = grid.sample(last_bar + 1)
        if end > frames or end - base > 20 * grid.rate or len(rows) > 512:
            raise ValueError(
                f"Bars {first}–{last_bar} cannot fit a complete review. No edits imported."
            )
        local = [[j - base, *rest] for j, *rest in rows]
        sections.append(
            {"first": first, "last": last_bar, "variants": [{"edits": local}]}
        )
    return sections


def _name(value):
    return unicodedata.normalize("NFC", value).casefold()


def _resolve(spec, archive, tracks):
    """Resolve original names only within the selected folder, preserving pair order."""
    pairs = spec["pairs"]
    if (
        not isinstance(pairs, list)
        or not pairs
        or not all(
            isinstance(pair, list)
            and len(pair) == 2
            and all(isinstance(name, str) and name for name in pair)
            for pair in pairs
        )
    ):
        raise ValueError("Provide at least one source/output pair")
    safe_names([dst for _, dst in pairs])
    sources = []
    outputs = []
    identities = set()
    for original, output in pairs:
        basename = re.split(r"[/\\]", original)[-1]
        names = {_name(basename), _name(re.sub(r"^\d{2} +", "", basename))}
        matches = [t for t in tracks if _name(Path(t["path"]).name) in names]
        if len(matches) != 1 or not matches[0]["eligible"]:
            raise ValueError(
                f"Need exactly one mono or stereo PCM24 source matching {basename}"
            )
        track = matches[0]
        sources.append(track)
        target = archive / output
        outputs.append(target)
        for path in (Path(track["path"]), target):
            if path.is_symlink() or not path.is_file():
                raise ValueError(
                    "Choose verified originals and archived WAVs without symbolic links"
                )
            stat = path.stat()
            ident = (stat.st_dev, stat.st_ino)
            if ident in identities:
                raise ValueError("Originals and archived outputs must all be distinct")
            identities.add(ident)
    return sources, outputs


def study(
    group,
    originals,
    changes,
    *,
    offset=0,
    dest=None,
    locale="en",
    expected=None,
    seconds=None,
    estimate_id=None,
):
    if dest is not None:
        dest = Path(dest).absolute()
        if dest.suffix != ".baktune" or dest.is_symlink() or dest.exists():
            raise ValueError("Choose a new .baktune destination")
    group = Path(group)
    if group.is_symlink() or not group.is_file():
        raise ValueError("Choose an original group.json")
    group = group.resolve()
    with group.open("rb") as f:
        raw = f.read(4 * 1024 * 1024 + 1)
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("Archive exceeds 4 MiB")
    pinned = {group: hashlib.sha256(raw).hexdigest()}
    spec = json.loads(raw)
    scan = projects.scan(originals)
    sources, outputs = _resolve(spec, group.parent, scan["tracks"])
    rate, frames = sources[0]["rate"], sources[0]["frames"]
    if (
        type(spec["rate"]) is not int
        or rate != spec["rate"]
        or any((t["rate"], t["frames"]) != (rate, frames) for t in sources)
    ):
        raise ValueError("Check source sample rates and lengths")
    if seconds is not None:
        if type(seconds) not in (int, float) or not 0 <= seconds < frames / rate:
            raise ValueError("Check the first downbeat frame against recording length.")
        offset = round(seconds * rate)
    grid = SongGrid(changes, rate, offset, frames)
    projects.check_tempo_estimate(estimate_id, scan, grid.fields["bpm"])
    sections = _windows(spec, grid, frames)
    paths = [Path(t["path"]) for t in sources]
    for p in [*paths, *outputs]:
        pcm24_info(p)
        pinned[p] = sha(p)
    # Never follow a path from the historical JSON outside the two selected folders.
    with tempfile.TemporaryDirectory() as tmp:
        resolved = Path(tmp) / "group.json"
        verified_pairs = [[str(a), str(b)] for a, b in zip(paths, outputs, strict=True)]
        resolved.write_text(json.dumps({**spec, "pairs": verified_pairs}))
        result = compare(resolved)
    result["order"] = [t["name"] for t in sources]
    result["ranges"] = [[s["first"], s["last"]] for s in sections]
    result["approvals"] = 0
    result["fingerprint"] = hashlib.sha256(
        json.dumps(
            [changes, offset, [(str(p), digest) for p, digest in pinned.items()]],
            ensure_ascii=False,
        ).encode()
    ).hexdigest()
    if expected is not None and expected != result["fingerprint"]:
        raise ValueError("Archive or source changed during import")
    if dest is not None:
        ids = [t["id"] for t in sources]
        roles = {t["id"]: "skip" for t in scan["tracks"]}
        for t in sources:
            role = t["role"]
            roles[t["id"]] = role if role in MICS else "other"
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            project = str(Path(tmp) / dest.name)
            state = projects.dispatch(
                {
                    "action": "create",
                    "project": project,
                    "folder": scan["folder"],
                    "roles": roles,
                    "microphones": ids,
                    **grid.fields,
                }
            )
            if state["microphones"] != ids or {
                t["id"]: t["sha256"] for t in state["tracks"]
            } != {t["id"]: pinned[Path(t["path"])] for t in sources}:
                raise ValueError("Channel order or source changed during import")
            view = projects.dispatch(
                {
                    "action": "song_prepare",
                    "project": project,
                    "revision": state["revision"],
                    "locale": locale,
                    "sections": sections,
                }
            )
            if (
                view["complete"]
                or len(view["saved"]) != len(sections)
                or any(r is not None for r in view["saved"].values())
            ):
                raise ValueError("Expected a fresh review with no decisions")
            with projects._exclusive(dest.parent / ("." + dest.name + ".lock")):
                if dest.exists() or dest.is_symlink():
                    raise FileExistsError(dest)
                if any(sha(path) != digest for path, digest in pinned.items()):
                    raise ValueError("Archive or source changed during import")
                projects.check_tempo_estimate(estimate_id, scan, grid.fields["bpm"])
                Path(project).rename(dest)
            result["project"] = str(dest)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", type=Path)
    parser.add_argument("originals", type=Path)
    tempo = parser.add_mutually_exclusive_group(required=True)
    tempo.add_argument("--bpm", help="Fixed quarter-note BPM in 4/4")
    tempo.add_argument("--change", action="append", metavar="BAR:BPM:METER")
    parser.add_argument("--downbeat-frame", type=int, default=0)
    parser.add_argument(
        "--write",
        type=Path,
        metavar="NEW.baktune",
        help="Create a fresh unapproved review",
    )
    parser.add_argument("--locale", choices=["en", "ko"], default="en")
    args = parser.parse_args()
    try:
        result = study(
            args.group,
            args.originals,
            args.change or [f"1:{args.bpm}:4/4"],
            offset=args.downbeat_frame,
            dest=args.write,
            locale=args.locale,
        )
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
