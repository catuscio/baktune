"""Shared structural checks and separate listening evidence for a dry performance."""

import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext

import numpy as np

from core.join_review import risks
from decay_context import default_bands, measure_tails, summarize_tails
from phase_windows import measure, summarize


def verify_move(x, z, edits, *, start=0, intent=None):
    """Independently verify both handles, unmixed spans and the requested movement.

    Samples are checked before monitor gains or integer quantization. A failed
    check stops preparation or export. A suspected acoustic issue does not vote.
    """
    if x.shape != z.shape or x.dtype != z.dtype or x.ndim != 2 or not len(x):
        raise ValueError("Performance layout changed")
    if not np.isfinite(x).all() or not np.isfinite(z).all():
        raise ValueError("Nonfinite performance")
    marker = destination = None
    if intent is not None:
        marker = intent["source"]
        destination = intent["destination"]
        if type(marker) is not int or type(destination) is not int:
            raise ValueError("Expected integer note locations")
        marker -= start
        destination -= start
    previous = delay = 0
    positions = []
    peaks = 0
    bits = np.dtype(f"u{x.dtype.itemsize}")

    def unmixed(stop):
        a, b = previous - delay, stop - delay
        if not 0 <= a <= b <= len(x) or not np.array_equal(
            x[a:b].view(bits), z[previous:stop].view(bits)
        ):
            raise ValueError("Changed samples outside the shared fades")
        if marker is not None and a <= marker < b:
            positions.append(marker + delay)

    for frame, new, length, curve in edits:
        end = frame + length
        if (
            any(type(i) is not int for i in (frame, new, length))
            or not previous <= frame < end <= len(x)
            or length < 2
            or curve not in ("linear_sum", "half", "power")
        ):
            raise ValueError("Invalid performance map")
        unmixed(frame)
        for d in (delay, new):
            if not 0 <= frame - d < end - d <= len(x):
                raise ValueError("Missing fade handle")
            if marker is not None and frame - d <= marker < end - d:
                raise ValueError("Target note crosses a fade")
        a = x[frame - delay : end - delay]
        b = x[frame - new : end - new]
        y = z[frame:end]
        # Derive both arms without calling the renderer. Normalize by the
        # actual local scale so very quiet channels cannot hide a bad blend.
        f = (0.5 - 0.5 * np.cos(np.pi * (np.arange(length) / (length - 1))))[:, None]
        power = {"linear_sum": 0, "half": 0.25, "power": 0.5}[curve]
        norm = ((1 - f) ** 2 + f**2) ** power
        expected = ((1 - f) * a + f * b) / norm
        scale = np.maximum(np.abs(a), np.abs(b))
        if np.any(np.abs(y - expected) > (16 * np.finfo(z.dtype).eps) * scale):
            raise ValueError("Changed shared crossfade")
        peaks += int(np.count_nonzero((np.abs(y) >= 1) & (scale < 1)))
        previous, delay = end, new
    if delay:
        raise ValueError("Map does not return to zero delay")
    unmixed(len(x))
    if marker is not None and positions != [destination]:
        raise ValueError("Target note not moved exactly once")
    return peaks


def _evidence(report):
    issues = report["warnings"]
    missing = len(report["incomplete"])
    status = (
        "REVIEW"
        if issues
        else "UNKNOWN"
        if not report["measured"] or missing or report["weak"]
        else "PASS"
    )
    return {
        "status": status,
        "measured": report["measured"],
        "weak": report["weak"],
        "incomplete": missing,
        "flags": len(issues),
        **({"worst": min(issues, key=lambda r: r["change_db"])} if issues else {}),
    }


def check_joins(
    x, z, edits, rate, tempo, hits, groups, instrument, *, start=0, intent=None
):
    """Return bounded evidence. Mono has no channel pair to compare."""
    peaks = verify_move(x, z, edits, start=start, intent=intent)
    if not edits:
        return {"status": "N/A", "warnings": [], "integrity": "PASS"}
    reasons = set(risks(x, z, hits, edits, rate, tempo))
    if peaks:
        reasons.add("peak")
    channels = x.shape[1]

    def read(a, b):
        return x[a:b], z[a:b]

    phase = {"status": "N/A"}
    bands = default_bands(rate)
    used = {i for name, ids in groups.items() if name in bands for i in ids}
    probes = {name: ids for name, ids in groups.items() if name in bands}
    if rest := sorted(set(range(channels)) - used):
        # Every channel gets at least one test. A filename never establishes
        # that a channel contains only a particular instrument or frequency.
        probes["full"] = rest
        bands["full"] = (30, min(15000, 0.45 * rate))

    def check_decay():
        tails = measure_tails(rate, edits, read, len(x), probes, bands=bands)
        return _evidence(summarize_tails(tails))

    # Parallelize local band filters on large multichannel windows. Bound the
    # extra scratch space and keep mono and small recordings on one thread.
    reach = max(2 * abs(d) + n for _, d, n, _ in edits)
    samples = channels * min(len(x), round(0.52 * rate) + reach)
    workers = min(5, os.cpu_count() or 1)
    parallel = (
        workers > 1
        and channels > 1
        and channels * rate >= 176400
        and samples <= 640_000
    )
    with ThreadPoolExecutor(max_workers=workers) if parallel else nullcontext() as pool:
        future = pool.submit(check_decay) if pool else None
        if channels > 1:
            rows = measure(
                rate, edits, read, len(x), channels, instrument=instrument, pool=pool
            )
            phase = _evidence(summarize(rows, channels))
        decay = future.result() if future else check_decay()
    for name, result in (("phase", phase), ("decay", decay)):
        if result["status"] == "REVIEW":
            reasons.add(name)
    unknown = not len(hits) or "UNKNOWN" in (phase["status"], decay["status"])
    return {
        "status": "REVIEW" if reasons else "UNKNOWN" if unknown else "PASS",
        "warnings": sorted(reasons),
        "integrity": "PASS",
        "events": len(hits),
        "joins": len(edits),
        "newFullScale": peaks,
        "phase": phase,
        "decay": decay,
        **({"intent": intent} if intent else {}),
    }


def compact(report):
    """Expose a small result per choice to the session and the agent."""
    return {k: report[k] for k in ("status", "warnings")}
