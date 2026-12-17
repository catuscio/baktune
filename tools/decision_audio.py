"""Owner-only dry runs of decision proposals on small linked PCM24 excerpts."""

import json
import shutil
import sys
import tempfile
from itertools import pairwise
from pathlib import Path

import numpy as np
from agent_gate import count, fields, require, sha
from decision_bench import audio_binding
from decision_score import fingerprint, frame, score

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from audition import optimize
from check_group import check
from core.audio import render
from seam_audit import audit as seams
from studio import audio_io

UNIT = 1 << 23


def source_hash(pcm, spec):
    """Bind the channel order, source, protected hits and common time origin."""
    fields(spec, ("rate", "zero", "groups", "fixed"))
    count(spec["rate"], 32000)
    count(spec["zero"])
    require(
        pcm.dtype == np.dtype("<i4")
        and pcm.ndim == 2
        and pcm.shape[1] >= 2
        and pcm.size
        and pcm.min() >= -UNIT
        and pcm.max() < UNIT,
        "expected linked PCM24",
    )
    fields(spec["groups"], ("tom", "close", "oh"))
    for group in spec["groups"].values():
        require(
            isinstance(group, list)
            and group
            and len(set(group)) == len(group)
            and all(count(i) < pcm.shape[1] for i in group),
            "invalid channel group",
        )
    fixed = spec["fixed"]
    require(
        isinstance(fixed, list)
        and len(set(fixed)) == len(fixed)
        and all(count(i) < len(pcm) for i in fixed),
        "invalid protected hits",
    )
    return fingerprint([spec, pcm.shape, sha(pcm.tobytes())])


def anchors(task, spec, shifts):
    rate = task["rate"]
    require(spec["rate"] == rate, "sample rate mismatch")
    result = [(pos, 0) for pos in spec["fixed"]]
    # Inspection views carry absolute file times. Fixed guards are clip-local.
    origin = spec["zero"] - task.get("inspect", {}).get("start", 0)
    for name, d in zip(task["events"], shifts, strict=True):
        result.append((frame(task["readings"][name], rate) + origin, d))
    result.sort()
    require(len({i for i, _ in result}) == len(result), "ambiguous anchor")
    return result


def cuts(n, rate, targets, *, search=None):
    """Place one common fade per change of delay. Refuse if handles are too short."""
    pad = frame(75, rate)
    lead, tail = frame(6, rate), frame(12, rate)
    edits = []
    windows = []
    for (a, old), (b, new) in pairwise([(0, 0), *targets, (n, 0)]):
        if old == new:
            continue
        # Keep both source arms and destination clear of attack windows.
        low = max(a + tail + max(old, new), pad + max(old, new, 0))
        high = min(b - lead + min(old, new), n - pad + min(old, new, 0))
        length = max(new - old, min(frame(20, rate), high - low))
        if length > high - low or length < frame(4, rate):
            return None
        start = (low + high - length) // 2
        edits.append([start, new, length, "linear_sum"])
        windows.append((low, high, length))
    if search is not None:
        pcm, groups = search
        x = pcm / UNIT
        for i, (low, high, length) in enumerate(windows):
            lengths = {frame(t, rate) for t in (12, 20, 32)} | {length}
            options = {
                "window_ms": [low * 1000 / rate, high * 1000 / rate],
                "lengths_ms": [n * 1000 / rate for n in sorted(lengths)],
                "step_ms": max(4, (high - low) * 1000 / rate / 6),
            }
            try:
                _, edits[i] = optimize(x, rate, groups, edits, i, options)
            except ValueError as exc:
                if str(exc) == "No usable fade in allowed window":
                    return None
                raise
    return edits


def confirm(pcm, output, targets, edits, rate):
    """Check correct destination and exactly one unmixed copy of each anchor."""
    spans = []
    last = delay = 0
    for j, d, size, _ in edits:
        spans.append((last - delay, j - delay, delay))
        last, delay = j + size, d
    spans.append((last, len(pcm), 0))
    require(delay == 0 and output.shape == pcm.shape, "bad output geometry")
    for pos, shift in targets:
        low, high = pos - frame(6, rate), pos + frame(12, rate)
        where = [d for i, j, d in spans if i < high and j > low]
        require(
            where == [shift]
            and any(i <= low and high <= j and d == shift for i, j, d in spans),
            "unverified attack",
        )
        require(
            np.array_equal(pcm[low:high], output[low + shift : high + shift]),
            "attack changed",
        )


def flags(edge):
    reasons = []
    require(not edge["fade_fullscale"], "fade reached a rail")
    if edge["click_mics"] or edge["repeat_ms"]:
        reasons.append("edge")
    levels = edge["reference_dbfs"]
    if any(levels[k]["group"] > -65 and v <= -6 for k, v in edge["fade_db"].items()):
        reasons.append("band")
    if any(
        v <= -6 and max(levels[k]["channels"][int(i)] for i in pair.split("-")) > -65
        for k, band in edge["relative_pair_db"].items()
        for pair, v in band.items()
    ):
        reasons.append("pair")
    if any(
        window["reference_dbfs"] > -65 and window["min_db"] <= -3
        for mic in edge["tom_windows"].values()
        for window in mic.values()
    ):
        reasons.append("tail")
    return reasons


def verify(pcm, spec, targets, edits):
    """Render with the production engine and check the actual written bytes."""
    rate = spec["rate"]
    require(
        shutil.disk_usage(tempfile.gettempdir()).free > 4 * 1024**3 + pcm.nbytes * 2,
        "insufficient scratch space",
    )
    output = render(pcm / UNIT, edits)
    require(np.rint(output.max() * UNIT) < UNIT, "rounded overload")
    with tempfile.TemporaryDirectory(prefix="decision-") as tmp:
        root = Path(tmp)
        pairs = []
        for i in range(pcm.shape[1]):
            a, b = f"in-{i}.wav", f"out-{i}.wav"
            audio_io.write(root / a, pcm[:, i] / UNIT, rate, subtype="PCM_24")
            audio_io.write(root / b, output[:, i], rate, subtype="PCM_24")
            pairs.append([a, b])
        path = root / "group.json"
        path.write_text(
            json.dumps(
                {
                    "rate": rate,
                    "start": 0,
                    "frames": len(pcm),
                    "pairs": pairs,
                    "edits": edits,
                    "groups": spec["groups"],
                }
            )
        )
        group = check(path)
        require(group["map_match"], "PCM mismatch")
        edges = seams(path, reference_levels=True)

        def read(index):
            return np.column_stack(
                [
                    np.rint(audio_io.read(root / p[index])[0] * UNIT).astype("<i4")
                    for p in pairs
                ]
            )

        require(np.array_equal(read(0), pcm), "source round trip failed")
        actual = read(1)
        confirm(pcm, actual, targets, edits, rate)
        warnings = [
            {"frame": e["frame"], "warnings": issues}
            for e in edges["seams"]
            if (issues := flags(e))
        ]
        return {
            "pcm": sha(actual.tobytes()),
            "group": group,
            "edges": edges,
            "edits": edits,
            "warnings": warnings,
        }


def preview(case, raw, pcm, spec):
    """Return a compact receipt and a private report. Never write to source paths."""
    answer = score(case, raw)
    require(
        answer.get("action") == "move" and answer["design"] and answer["musical"],
        "ineligible proposal",
    )
    require(case["audio"] == source_hash(pcm, spec), "wrong dry source")
    target = anchors(case["task"], spec, answer["shifts"])
    require(all(0 <= i < len(pcm) for i, _ in target), "anchor outside dry source")
    edits = cuts(len(pcm), spec["rate"], target, search=(pcm, spec["groups"]))
    if edits is None:
        report = {"reason": "no handles", "warnings": []}
        status = "refused"
    else:
        report = verify(pcm, spec, target, edits)
        status = "review" if report["warnings"] else "pass"
    require(case["audio"] == source_hash(pcm, spec), "source changed")
    return {
        "binding": audio_binding(case, raw, answer["shifts"]),
        "status": status,
        "report": fingerprint(report),
        "warnings": len(report["warnings"]),
    }, report
