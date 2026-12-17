"""Arbitrary mixed-drum onset sequences and one-to-one comparison. Times in ms."""

import json
import sys
from itertools import pairwise
from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, find_peaks, sosfilt

from check_group import channel_at, channel_sources, check
from patterns import describe
from performance import clarity, review
from studio import audio_io


def _attack_levels(path, band, rate, offset, frames, song_start, side, *, bins=4096):
    """Keep the causal filter state and the absolute 1 ms grid across reads."""
    hop = round(rate / 1000)
    skip = (-song_start) % hop
    rms = np.empty(max(0, (frames - skip) // hop))
    sos = butter(3, band, fs=rate, btype="bandpass", output="sos")
    state = np.zeros((len(sos), 2))
    start = offset
    for i in range(0, len(rms), bins):
        group = rms[i : i + bins]
        size = len(group) * hop + skip
        raw = audio_io.read(path, start=start, frames=size, dtype="float32")[0]
        if len(raw) < size:
            raise ValueError("Short read during attack check")
        if raw.ndim == 2:
            raw = raw[:, side]
        signal, state = sosfilt(sos, raw[:size], zi=state)
        group[:] = np.sqrt(np.mean(signal[skip:].reshape(-1, hop) ** 2, axis=1))
        start += size
        skip = 0
    return rms


def peaks(path, role, rate, offset, n, reference=None, *, song_start=0, side=0):
    # Keep the same reference for both renders. Distinct high/low mics can
    # nominate the same time without implying that two notes were played.
    hop = round(rate / 1000)
    skip = (-song_start) % hop
    rms = _attack_levels(path, role["band"], rate, offset, n, song_start, side)
    if not len(rms):
        return [], reference or 1e-7
    env = uniform_filter1d(rms, 4)
    past = uniform_filter1d(env, 13, origin=6)
    base = np.zeros_like(env)
    base[5:] = past[:-5]
    flux = np.maximum(env - base * 1.4, 0)
    ref = reference or float(max(np.percentile(flux, 99.95), 1e-7))
    floor = role.get("floor", 0.10) * ref
    pk = find_peaks(
        flux,
        height=floor,
        distance=max(1, round(role.get("gap", 25) * rate / (hop * 1000))),
        prominence=floor * 0.6,
    )[0]
    return [
        (round((skip + t * hop) * 1000 / rate, 3), round(float(flux[t] / ref), 4))
        for t in pk
    ], ref


def match(before, after, edits, tolerance=5):
    # Independent detection, with an edit map used only to predict correspondences.
    from bisect import bisect_left

    pred = []
    edge = []
    for t, _ in before:
        d = 0
        near = False
        for start, new, length in edits:
            if start - max(new, d) - 8 <= t <= start + length - min(new, d) + 8:
                near = True
            if t + d < start + length / 2:
                break
            d = new
        pred.append(t + d)
        edge.append(near)
    ts = [a[0] for a in after]
    choices = []
    for i, t in enumerate(pred):
        j = bisect_left(ts, t - tolerance)
        while j < len(ts) and ts[j] <= t + tolerance:
            choices.append((abs(ts[j] - t), i, j))
            j += 1
    used = set()
    pairs = {}
    for _, i, j in sorted(choices):
        if i not in pairs and j not in used:
            pairs[i] = j
            used.add(j)
    return [
        [t, ts[pairs[i]] if i in pairs else None, amp, edge[i]]
        for i, (t, amp) in enumerate(before)
    ], [v for j, v in enumerate(after) if j not in used]


def sequences(rows, rules):
    # Simultaneous hits become chord-like events. Different voices may interleave.
    cluster = rules.get("simultaneous_ms", 10)
    groups = []
    for a, b, lane in sorted(rows):
        if (
            not groups
            or a - groups[-1][0][0] > cluster
            or lane in [p[2] for p in groups[-1]]
        ):
            groups.append([])
        groups[-1].append([a, b, lane])
    events = [(g[0][0], min(p[1] for p in g), [p[2] for p in g]) for g in groups]
    limit = rules.get("change_pct", 20)
    diff = rules.get("min_change_ms", 6)
    flags = []
    runs = []
    run = []
    tempo = (
        sorted(rules.get("tempo_ms") or [[0, rules["bpm"]]]) if len(events) > 1 else []
    )
    for i, (p, q) in enumerate(pairwise(events)):
        pulse = 60000 / max((t for t in tempo if t[0] <= p[0]), key=lambda t: t[0])[1]
        a = q[0] - p[0]
        b = q[1] - p[1]
        if a <= 0 or b <= 0 or (abs(b - a) >= diff and abs(b - a) * 100 > limit * a):
            flags.append(
                {
                    "index": i,
                    "from_ms": p[0],
                    "to_ms": q[0],
                    "before_ms": round(a, 2),
                    "after_ms": round(b, 2),
                    "pair": [p[2], q[2]],
                }
            )
        if a <= pulse * rules.get("run_gap_beats", 0.4):
            if not run:
                run = [i]
            run.append(i + 1)
        if a > pulse * rules.get("run_gap_beats", 0.4) or i == len(events) - 2:
            if len(run) >= rules.get("min_hits", 3):
                # Include a lead-in and a landing even across a long rest.
                runs.append(
                    [
                        max(0, run[0] - 1),
                        run[0],
                        run[-1],
                        min(len(events) - 1, run[-1] + 1),
                    ]
                )
            run = []
    return {
        "events": [list(event) for event in events],
        "interval_flags": flags,
        "runs": runs,
    }


def audit(path, config):
    path = Path(path)
    spec = json.loads(path.read_text())
    if not check(path)["map_match"]:
        raise ValueError("Group map mismatch")
    return _audit_verified(path, spec, config)


def _audit_verified(path, spec, config):
    rate = spec["rate"]
    edits = [[v * 1000 / rate for v in row[:3]] for row in spec["edits"]]
    tracks = {}
    merged = []
    per = {}
    detected = {}
    strength = {}
    weak = {}
    channels = channel_sources(path, spec)
    for name, role in config.get("lanes", {}).items():
        src, dst, side = channel_at(channels, role["index"])
        a, ref = peaks(
            src,
            role,
            rate,
            spec["start"],
            spec["frames"],
            song_start=spec["start"],
            side=side,
        )
        b, _ = peaks(
            dst,
            role,
            rate,
            0,
            spec["frames"],
            ref,
            song_start=spec["start"],
            side=side,
        )
        detected[name] = [t for t, _ in b]
        if "candidate_floor" in role:
            floor = role["candidate_floor"]
            if not 0 < floor < role.get("floor", 0.10):
                raise ValueError("candidate_floor must be below floor")
            weak[name] = [
                t
                for t, _ in peaks(
                    dst,
                    dict(role, floor=floor),
                    rate,
                    0,
                    spec["frames"],
                    ref,
                    song_start=spec["start"],
                    side=side,
                )[0]
            ]
        if name in config.get("clarity_ms", {}):
            signal = audio_io.read(dst, always_2d=True)[0][:, side]
            strength[name] = clarity(
                signal, rate, config["clarity_ms"][name], role["band"]
            )
        rows, extra = match(a, b, edits, config.get("tolerance_ms", 5))
        tracks[name] = {
            "before": len(a),
            "after": len(b),
            "missing": [r for r in rows if r[1] is None],
            "extra": extra,
            "edge": [r for r in rows if r[-1]],
        }
        matched = [[t, u, name] for t, u, s, near in rows if u is not None]
        per[name] = sequences(matched, config)["interval_flags"]
        if role.get("sequence", True):
            merged.extend(matched)
    combined = sequences(merged, config)
    combined["patterns"] = (
        describe(combined["events"], combined["runs"], config)
        if combined["runs"]
        else []
    )
    patterns = []
    for pattern in config.get("performance", []):
        estimated = set(pattern.get("estimated", []))
        estimated.update(
            name
            for name in pattern["lanes"]
            if not config["lanes"].get(name, {}).get("sequence", True)
        )
        patterns.append(dict(pattern, estimated=sorted(estimated)))
    return {
        "tracks": tracks,
        "by_lane": per,
        "combined": combined,
        "performance": review(patterns, detected, weak),
        "clarity": strength,
    }


if __name__ == "__main__":
    print(
        json.dumps(
            audit(sys.argv[1], json.loads(Path(sys.argv[2]).read_text())),
            ensure_ascii=False,
            indent=2,
        )
    )
