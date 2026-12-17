"""Read-only studio inventory, decoded PCM fingerprints and sample-range ownership."""

import base64
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

from approvals import audit
from studio import audio_io


def coverage(rows, first, last):
    if first > last:
        raise ValueError("reversed range")
    focus = set()
    context = set()
    for m in rows:
        focus.update(range(m["lo"], m["hi"] + 1))
        context.update(range(m["first"], m["last"] + 1))
    bars = set(range(first, last + 1))
    return {
        "uncovered": sorted(bars - context),
        "padding_only": sorted(bars & (context - focus)),
        "focus_outside_audio": sorted((focus - context) & bars),
    }


def ownership(claims):
    """Half-open sample spans. Deduplicate only identical multichannel renders."""
    accepted = []
    issues = []
    duplicates = []
    for c in sorted(claims, key=lambda x: x["start"]):
        if not 0 <= c["start"] < c["end"] or not c["sha256"]:
            raise ValueError("invalid claim")
        for other in accepted:
            if other["end"] <= c["start"]:
                continue
            if all(other[k] == c[k] for k in ("start", "end", "sha256")):
                duplicates.append([other["id"], c["id"]])
                break
            issues.append(
                [other["id"], c["id"], c["start"], min(other["end"], c["end"])]
            )
        else:
            accepted.append(c)
    return {"unique": accepted, "duplicates": duplicates, "conflicts": issues}


def decode(path, version):
    m, a = path.read_text().rsplit(",audio=", 1)
    meta = json.loads(m.removeprefix("const info="))
    audio = json.loads(a)
    tracks = meta["tracks"]
    keys = [t["key"] for t in tracks]
    if len(keys) != len(set(keys)) or len(audio) != len(keys):
        raise ValueError("track mismatch")
    i = keys.index(version)
    if not tracks[i]["version"]:
        raise ValueError("not a drum version")
    data = base64.b64decode(audio[i], validate=True)
    with audio_io.reader(io.BytesIO(data)) as f:
        if (
            f.frames != meta["frames"]
            or f.samplerate != meta["rate"]
            or f.subtype != "PCM_16"
        ):
            raise ValueError("PCM mismatch")
        pcm = f.read(always_2d=True)
    if len(pcm) != meta["frames"]:
        raise ValueError("truncated")
    return meta, pcm, hashlib.sha256(data).hexdigest()


def inventory(root, config, state, compare=None):
    available = {}
    rows = []
    issues = []
    choices = []
    for i, choice in config["sections"].items():
        version = choice["version"]
        choices.append({"section": i, "version": version})
        path = Path(root) / f"{int(i):02}" / "data.js"
        try:
            m, x, digest = decode(path, version)
            if str(m["n"]) != i:
                raise ValueError("wrong section")
            available[i] = [version]
            saved = state["saved"].get(i) or {}
            if saved.get("sha256") is not None and saved.get("sha256") != digest:
                issues.append([i, "saved_audio_changed"])
            if (
                state.get("schema") == 2
                and saved.get("approved")
                and not saved.get("sha256")
            ):
                issues.append([i, "missing_saved_hash"])
            if choice.get("sha256", digest) != digest:
                issues.append([i, "changed_audio"])
            last = choice.get("last")
            if last is None:
                size = config["frames_per_bar"]
                last = m["first"] + (m["frames"] - 1) // size
            row = dict(
                id=i,
                version=version,
                sha256=digest,
                last=last,
                **{k: m[k] for k in ["first", "lo", "hi"]},
            )
            if not m["first"] <= m["lo"] <= m["hi"] <= last:
                issues.append([i, "invalid_range"])
            if compare:
                error = compare(i, m, x)
                row["max_error_lsb"] = float(error)
                if not np.isfinite(error) or error > 1.01:
                    issues.append([i, "render_mismatch"])
            rows.append(row)
        except (ValueError, KeyError, IndexError, OSError, RuntimeError) as e:
            issues.append([i, str(e)])
    issues.extend(
        [k, "unplanned"] for k in set(state["saved"]) - set(config["sections"])
    )
    issues.extend(
        [p.parent.name, "unlisted_audio"]
        for p in Path(root).glob("*/data.js")
        if p.parent.name.isdecimal()
        and str(int(p.parent.name)) not in config["sections"]
    )
    issues += audit(choices, available, state["saved"], state.get("confirmed"))
    return {
        "issues": issues,
        "coverage": coverage(rows, *config["bars"]),
        "sections": rows,
    }


def compare_shared(regions, read_pcm):
    """Require approval evidence for a winner when two dry renders differ."""
    results = []
    for r in regions:
        start, end = r["start"], r["end"]
        owners = r["owners"]
        if not 0 <= start < end or len(set(owners)) < 2:
            raise ValueError("shared region")
        digests = {}
        for owner in owners:
            x = read_pcm(owner, start, end)
            if x.shape[0] != end - start or not np.isfinite(x).all():
                raise ValueError("incomplete shared PCM")
            digests[owner] = hashlib.sha256(
                np.asarray(x, dtype="<f8").tobytes()
            ).hexdigest()
        same = len(set(digests.values())) == 1
        resolved = r.get("winner") in owners and bool(r.get("evidence"))
        results.append(
            dict(
                **r,
                hashes=digests,
                state="identical"
                if same
                else "documented"
                if resolved
                else "unresolved",
            )
        )
    return results


def boundaries(edits, claims):
    problems = []
    for claim in claims:
        for t in (claim["start"], claim["end"]):
            delay = 0
            for j, new, length, *_ in edits:
                if j >= t:
                    break
                if j + length > t:
                    problems.append([claim["id"], t, "inside_fade"])
                    break
                delay = new
            if delay:
                problems.append([claim["id"], t, "active_shift"])
    return problems


if __name__ == "__main__":
    result = inventory(
        sys.argv[1], *(json.loads(Path(p).read_text()) for p in sys.argv[2:4])
    )
    print(json.dumps(result, indent=2))
    sys.exit(int(bool(result["issues"] or result["coverage"]["uncovered"])))
