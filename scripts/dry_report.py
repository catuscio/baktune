"""Re-read dry groups. Report evidence and warnings separately from approval."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from check_group import check
from core.tracks import drum_groups, performance
from fill_audit import _audit_verified as hits
from seam_audit import _audit_verified as edges


def fingerprint(path):
    path = Path(path)
    h = hashlib.sha256(path.read_bytes())
    for _, name in json.loads(path.read_text())["pairs"]:
        with (path.parent / name).open("rb") as source:
            for part in iter(lambda: source.read(1024 * 1024), b""):
                h.update(part)
    return h.hexdigest()


def report(path, rules, *, phase_windows=False, decay_context=False):
    path = Path(path)

    def stamp(p):
        st = p.stat()
        return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns

    # Check the PCM once for the whole report. Fail closed on input changes
    # between verification, independent measurements and the final result.
    stamps = {path: stamp(path)}
    spec = json.loads(path.read_text())
    for pair in spec["pairs"]:
        for name in pair:
            p = path.parent / name
            stamps[p] = stamp(p)
    v = check(path)
    instrument = performance(spec)
    out = {
        **({"instrument": instrument} if "instrument" in spec else {}),
        "rate": spec["rate"],
        "frames": spec["frames"],
        "channels": v["channels"],
        "pcm": v,
        "outputs_sha256": fingerprint(path),
    }
    if not v["map_match"]:
        out["status"] = "pcm_mismatch"
        return out
    a = edges(path, spec, v["channels"], allow_incomplete=True)
    f = hits(path, spec, rules)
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
    warnings.extend(a.get("incomplete", []))
    groups = drum_groups(spec.get("groups", {}), v["channels"])
    skipped = {
        label: "no_assigned_channels"
        for label, group in (("low", "tom"), ("body", "close"), ("high", "oh"))
        if group not in groups
    }
    if spec["rate"] <= 30000:
        skipped["high"] = "above_nyquist"
    if not rules.get("lanes"):
        skipped["attacks"] = "no_lanes"
    if v["channels"] == 1:
        skipped["pairs"] = "single_channel"
    labels = ["low", "high"]
    if instrument != "drums":
        labels.append(instrument)
        if instrument not in groups:
            skipped[instrument] = "no_assigned_channels"
    if skipped:
        out["skipped"] = skipped
    out.update(
        status="review" if issues or warnings else "map_verified",
        attack_warnings=issues,
        seam_warnings=sorted(warnings),
        tail_summary={
            **{
                f"{label}_min_db": min(
                    (e["fade_db"][label] for e in a["seams"] if label in e["fade_db"]),
                    default=None,
                )
                for label in labels
            },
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
            or (spec["edits"] and not data["measured"] and not data.get("skipped"))
        ):
            out["status"] = "review"

    if phase_windows:
        from phase_windows import inspect_group

        add_screen(
            "phase_windows", inspect_group(path, spec, bands=rules.get("phase_bands"))
        )
    if decay_context:
        from decay_context import inspect_tails

        add_screen(
            "decay_context", inspect_tails(path, spec, probes=rules.get("decay_bands"))
        )
    if any(stamp(p) != original for p, original in stamps.items()):
        raise ValueError("Inputs changed during dry verification")
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("group", type=Path)
    cli.add_argument("rules", type=Path)
    cli.add_argument(
        "--phase-windows",
        action="store_true",
        help="Check mic-pair sums over 60 and 100 ms and, with default bands, at short fade centers.",
    )
    cli.add_argument(
        "--decay-context",
        action="store_true",
        help="Measure mapped energy over 12 and 60 ms using confirmed roles or decay_bands.",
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
