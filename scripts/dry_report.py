"""Re-read dry groups. Report evidence and warnings separately from approval."""

import argparse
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


def report(path, rules, *, phase_windows=False, decay_context=False):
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

    def add_screen(name, data):
        out[name] = data
        if (
            data["warnings"]
            or data["incomplete"]
            or (spec["edits"] and not data["measured"])
        ):
            out["status"] = "review"

    if phase_windows:
        from phase_windows import inspect_group

        add_screen("phase_windows", inspect_group(path, spec))
    if decay_context:
        from decay_context import inspect_tails

        add_screen("decay_context", inspect_tails(path, spec))
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("group", type=Path)
    cli.add_argument("rules", type=Path)
    cli.add_argument(
        "--phase-windows",
        action="store_true",
        help="Check mic-pair summation over 60 and 100 ms with neighboring edits.",
    )
    cli.add_argument(
        "--decay-context",
        action="store_true",
        help="Check tom and overhead energy after mapping nearby hits over 12 and 60 ms.",
    )
    args = cli.parse_args()
    result = report(
        args.group,
        json.loads(args.rules.read_text()),
        phase_windows=args.phase_windows,
        decay_context=args.decay_context,
    )
    print(json.dumps(result, ensure_ascii=False, default=str))
    sys.exit(int(result["status"] != "map_verified"))
