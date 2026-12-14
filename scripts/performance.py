"""Score specified musical slots against detected events. No automatic retiming."""

from typing import TypedDict

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.optimize import linear_sum_assignment
from scipy.signal import butter, find_peaks, sosfilt


def slots(pattern, observations):
    times = np.asarray(pattern["times_ms"], float)
    if not len(times) or not np.all(np.isfinite(times)) or np.any(np.diff(times) <= 0):
        raise ValueError("Supply increasing grid times in clip ms")
    tol = float(pattern.get("tolerance_ms", 55))
    if tol <= 0:
        raise ValueError("Invalid tolerance")
    notes = [{} for _ in times]
    rest = []
    unassigned = {}
    uncertain = set(pattern.get("estimated", []))
    for lane, row in pattern["lanes"].items():
        if len(row) != len(times) or set(row) - set("x-."):
            raise ValueError("Check slot notation: x - .")
        hits = np.asarray(observations.get(lane, []), float)
        ids = [i for i, c in enumerate(row) if c == "x"]
        cost = np.abs(times[ids, None] - hits)
        # Dummy columns allow a missed note without stealing a distant hit.
        penalty = (len(ids) + 1) * tol
        costs = np.c_[
            np.where(cost <= tol, cost, 2 * penalty),
            np.full((len(ids), len(ids)), penalty),
        ]
        used = set()
        for a, j in zip(*linear_sum_assignment(costs), strict=True):
            i = ids[a]
            t = float(hits[j]) if j < len(hits) else None
            if t is not None:
                used.add(j)
            notes[i][lane] = {
                "time_ms": t,
                "offset_ms": None if t is None else round(t - times[i], 3),
                "status": "unobserved"
                if lane not in observations
                else ("estimated" if lane in uncertain else "matched")
                if t is not None
                else "unresolved",
            }
        unassigned[lane] = []
        for j, t in enumerate(hits):
            if j in used:
                continue
            i = int(np.argmin(abs(times - t)))
            if abs(times[i] - t) <= tol and row[i] != ".":
                unassigned[lane].append(float(t))
                if row[i] == "-":
                    rest.append(
                        {
                            "slot": i + 1,
                            "lane": lane,
                            "time_ms": float(t),
                            "estimated": lane in uncertain,
                        }
                    )
    results = []
    for i, event in enumerate(notes):
        observed = [v["time_ms"] for v in event.values() if v["time_ms"] is not None]
        results.append(
            {
                "slot": i + 1,
                "notes": event,
                "spread_ms": round(max(observed) - min(observed), 3)
                if len(observed) > 1
                else None,
            }
        )
    return {"slots": results, "rest_candidates": rest, "unassigned": unassigned}


def compare_return(main, reference, first):
    if not 1 <= first <= len(main["slots"]) or len(main["slots"]) != len(
        reference["slots"]
    ):
        raise ValueError("Check first return slot and reference size")
    out = []
    for a, b in zip(
        main["slots"][first - 1 :], reference["slots"][first - 1 :], strict=True
    ):
        for lane, v in a["notes"].items():
            other = b["notes"].get(lane, {})
            x, y = v["offset_ms"], other.get("offset_ms")
            out.append(
                {
                    "slot": a["slot"],
                    "lane": lane,
                    "offset_delta_ms": None if None in (x, y) else round(x - y, 3),
                    "estimated": "estimated" in (v["status"], other.get("status")),
                }
            )
    return out


class _Attack(TypedDict):
    time_ms: float
    level_dbfs: float
    close_candidates_ms: list[float]
    rise_db: float


class HitClarity(_Attack):
    relative_db: float
    weak_candidate: bool
    low_contrast: bool


def clarity(w, rate, times, band, attack_ms=18, prior_ms=30) -> list[HitClarity]:
    """Onset contrast and relative strength, not a perceptual count."""
    sig = sosfilt(butter(3, band, fs=rate, btype="bandpass", output="sos"), w)

    def ms(x):
        return round(x * rate / 1000)

    def db(x):
        return float(10 * np.log10(np.mean(x * x) + 1e-15))

    # A second attack needs a dip before it. Ringing and bleed can still trigger it.
    envelope = 10 * np.log10(np.maximum(uniform_filter1d(sig**2, max(1, ms(3))), 1e-15))
    pk = find_peaks(envelope, prominence=6, distance=max(1, ms(9)))[0]
    attacks: list[_Attack] = []
    for t in times:
        i = ms(t)
        if i - ms(prior_ms) < 0 or i + ms(attack_ms) > len(sig):
            raise ValueError("Missing clarity context")
        level = db(sig[i : i + ms(attack_ms)])
        near = pk[(pk >= i - ms(5)) & (pk < i + ms(45))]
        near = near[envelope[near] > max(level - 10, -80)]
        attacks.append(
            {
                "time_ms": t,
                "level_dbfs": round(level, 2),
                "close_candidates_ms": [
                    round(float((k - i) * 1000 / rate), 2) for k in near
                ]
                if len(near) > 1
                else [],
                "rise_db": round(level - db(sig[i - ms(prior_ms) : i]), 2),
            }
        )
    peak = max((v["level_dbfs"] for v in attacks), default=0.0)
    out: list[HitClarity] = []
    for hit in attacks:
        relative = round(hit["level_dbfs"] - peak, 2)
        out.append(
            {
                **hit,
                "relative_db": relative,
                "weak_candidate": relative < -9,
                "low_contrast": hit["rise_db"] < 3,
            }
        )
    return out


def review(patterns, observations, weak=None):
    reports = {}
    for pattern in patterns:
        name = pattern["name"]
        if name in reports:
            raise ValueError("Duplicate pattern")
        result = reports[name] = slots(pattern, observations)
        for lane, hits in (weak or {}).items():
            if lane not in pattern["lanes"]:
                continue
            pending = ["."] * len(result["slots"])
            for i, slot in enumerate(result["slots"]):
                if slot["notes"].get(lane, {}).get("status") == "unresolved":
                    pending[i] = "x"
            extra = [
                t
                for t in hits
                if all(abs(t - v) > 4 for v in observations.get(lane, []))
            ]
            candidates = slots(
                dict(pattern, lanes={lane: "".join(pending)}), {lane: extra}
            )
            for slot, alt in zip(result["slots"], candidates["slots"], strict=True):
                candidate = alt["notes"].get(lane, {}).get("time_ms")
                if candidate is not None:
                    slot["notes"][lane]["weak_candidate_ms"] = candidate
    for pattern in patterns:
        if "reference" in pattern:
            result = reports[pattern["name"]]
            result["return"] = compare_return(
                result, reports[pattern["reference"]], pattern["return_slot"]
            )
    return reports
