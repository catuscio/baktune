"""Revert changed fades near any detected attack time change. Recheck after rendering."""

import json
import sys
from pathlib import Path

from dry_report import check, fingerprint
from fill_audit import peaks
from studio import audio_io


def run(a, b, rules, dest):
    info = json.loads((b.parent / "search.json").read_text())
    if dest.exists():
        raise FileExistsError(dest)
    if fingerprint(a) != info["source"] or fingerprint(b) != info["output"]:
        raise ValueError("File mismatch")
    s, t = [json.loads(p.read_text()) for p in (a, b)]
    if any(s[key] != t[key] for key in ("start", "rate", "frames")):
        raise ValueError("Incompatible comparison timeline")
    rate = s["rate"]

    def audio(path, h, i):
        return path.parent / h["pairs"][i][1]

    changes = {}
    for lane, role in rules["lanes"].items():
        i = role["index"]
        args = (role, rate, 0, s["frames"])
        old, ref = peaks(audio(a, s, i), *args, song_start=s["start"])
        new, _ = peaks(audio(b, t, i), *args, ref, song_start=s["start"])
        for ms in {v[0] for v in old} ^ {v[0] for v in new}:
            changes.setdefault(ms, []).append(lane)
    undo = []
    for row in info["rows"]:
        j, _, L = row["original"][:3]
        nearby = {
            ms: v
            for ms, v in changes.items()
            if j - 0.05 * rate <= ms * rate / 1000 <= j + L + 0.05 * rate
        }
        if nearby and row["status"] == "candidate":
            row.update(status="reverted", changed_hits_ms=nearby)
            t["edits"][row["index"] - 1] = row["original"]
            undo.append((j, L))
            print(row["index"], nearby, flush=True)
    dest.mkdir(parents=True)
    for i, (_, name) in enumerate(t["pairs"]):
        if Path(name).name != name:
            raise ValueError("Expected flat output")
        y = audio_io.read(audio(b, t, i))[0]
        for j, L in undo:
            y[j : j + L] = audio_io.read(audio(a, s, i), start=j, frames=L)[0]
        audio_io.write(dest / name, y, rate, subtype="PCM_24")
    out = dest / "group.json"
    out.write_text(json.dumps(t, indent=2, ensure_ascii=False))
    if not check(out)["map_match"]:
        raise ValueError("Failed output verification")
    info["output"] = fingerprint(out)
    (dest / "search.json").write_text(json.dumps(info, indent=2))


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        json.loads(Path(sys.argv[3]).read_text()),
        Path(sys.argv[4]),
    )
