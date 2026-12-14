"""Re-read dry groups. Report evidence and warnings separately from approval."""

import hashlib
import json
import sys
from pathlib import Path

from check_group import check
from fill_audit import audit as hits
from seam_audit import audit as edges


def fingerprint(path):
    path = Path(path)
    h = hashlib.sha256(path.read_bytes())
    for _, name in json.loads(path.read_text())["pairs"]:
        with (path.parent / name).open("rb") as source:
            for part in iter(lambda: source.read(1024 * 1024), b""):
                h.update(part)
    return h.hexdigest()


def report(path, rules):
    spec = json.loads(Path(path).read_text())
    v = check(path)
    out = {
        "rate": spec["rate"],
        "frames": spec["frames"],
        "channels": len(v["tracks"]),
        "pcm": v,
        "outputs_sha256": fingerprint(path),
    }
    if not v["map_match"]:
        out["status"] = "pcm_mismatch"
        return out
    a = edges(path)
    f = hits(path, rules)
    issues = {
        k: {i: t[i] for i in ("missing", "extra")}
        for k, t in f["tracks"].items()
        if t["missing"] or t["extra"]
    }
    warnings = [
        e["frame"]
        for e in a["seams"]
        if e["click_mics"] or e["fade_fullscale"] or e["repeat_ms"]
    ]
    out.update(
        status="review" if issues or warnings else "map_verified",
        attack_warnings=issues,
        seam_warnings=warnings,
        tail_summary={
            "low_min_db": min((e["fade_db"]["low"] for e in a["seams"]), default=None),
            "high_min_db": min(
                (e["fade_db"]["high"] for e in a["seams"]), default=None
            ),
            "tom_min_db": min(
                (
                    w["min_db"]
                    for e in a["seams"]
                    for mic in e["tom_windows"].values()
                    for w in mic.values()
                    if w.get("min_db") is not None
                ),
                default=None,
            ),
        },
        edges=a,
        performance=f,
    )
    return out


if __name__ == "__main__":
    result = report(sys.argv[1], json.loads(Path(sys.argv[2]).read_text()))
    print(json.dumps(result, ensure_ascii=False, default=str))
    sys.exit(int(result["status"] != "map_verified"))
