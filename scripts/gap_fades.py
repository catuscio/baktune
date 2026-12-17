"""Compare positive-delay crossfades inside existing windows in linked PCM24 files."""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from check_group import channel_at, channel_sources, check
from core.audio import envelope
from core.tracks import checked_groups
from delivery import recording_slices
from dry_report import fingerprint
from fill_audit import peaks
from studio import audio_io


def db(x):
    return 10 * np.log10(np.maximum(x, 1e-16))


def options(length, gap, rate):
    step = max(1, round(0.002 * rate))
    for size in sorted({length, *range(max(gap, 3 * step), length, step)}):
        if size < gap:
            continue
        for offset in sorted({length - size, *range(0, length - size + 1, step)}):
            for curve in ("linear_sum", "half", "power"):
                yield offset, size, curve


def pair_db(g):
    a, b = np.triu_indices(len(g), 1)
    e = g[a, a] + g[b, b]
    return db((e + 2 * g[a, b] + 1.0e-14) / (e + 1.0e-14))


def choose(x, y, h, old, d, L, r, g, oh, tom):
    # x has extra source handles on both ends
    m = (len(x) - len(y)) // 2
    u = x[m - old : m - old + len(y)]
    v = x[m - d : m - d + len(y)]
    sl = slice(h, h + L)
    mid = h + L // 2
    t = np.clip((np.arange(len(y)) - h) / (L - 1), 0, 1)
    f = (0.5 - 0.5 * np.cos(np.pi * t))[:, None]
    limits = [(45, 180), (130, 350)]
    if r > 30000:
        limits.append((5000, 15000))
    filters = [butter(3, b, fs=r, btype="bandpass", output="sos") for b in limits]

    def bands(z):
        return [sosfiltfilt(s, z, axis=0) for s in filters]

    arms = [
        (w[m - old : m - old + len(y)], w[m - d : m - d + len(y)]) for w in bands(x)
    ]

    def powers(w, i):
        selection = oh if i == 2 else tom
        focus = w[:, selection] if len(selection) else w
        return np.column_stack([(w @ g) ** 2, np.mean(focus**2, axis=1)])

    ref = [(1 - f) * powers(a, i) + f * powers(b, i) for i, (a, b) in enumerate(arms)]

    def measure(ws):
        vals = []
        phase = []
        for ms in (60, 100):
            n = round(r * ms / 2000)
            s = slice(mid - n, mid + n)
            for i, w in enumerate(ws):
                vals.extend(db(powers(w[s], i).mean(0)) - db(ref[i][s].mean(0)))
                a, b = arms[i]
                z = w[s]
                gram = a[s].T @ ((1 - f[s]) * a[s]) + b[s].T @ (f[s] * b[s])
                phase.extend(pair_db(z.T @ z) - pair_db(gram))
        # Missing close or ambient roles fall back to linked-channel energy.
        k = round(0.010 * r)
        tail = []
        for i in range(0, len(filters), 2):
            p = powers(ws[i], i)[:, 1]
            tail.extend(
                db(p[a : a + k].mean()) - db(ref[i][a : a + k, 1].mean())
                for a in range(h - k // 2, h + L, k // 2)
            )
        return np.array(vals), np.array(phase), np.array(tail)

    base, p0, t0 = measure(bands(y))
    span = len(base) // 2

    def score(a, p, t):
        return (
            abs(a[:span]).sum()
            + 0.5 * abs(a[span:]).sum()
            + 0.3 * np.mean(abs(t))
            + 0.2 * max(0, -p.min(initial=0))
        )

    original = score(base, p0, t0)
    best = original
    winner = None
    count = 0
    slope = np.max(abs(np.diff(y[h - 1 : h + L + 1], axis=0)), axis=0)
    if max(abs(base[:span])) >= 0.45:
        for off, size, curve in options(L, d - old, r):
            count += 1
            a = h + off
            b = a + size
            left, right = envelope(size, curve)
            z = y.copy()
            z[h:a] = u[h:a]
            z[a:b] = left * u[a:b] + right * v[a:b]
            z[b : h + L] = v[b : h + L]
            if abs(z[sl]).max() >= 0.99999 or np.any(
                abs(np.diff(z[h - 1 : h + L + 1], axis=0)).max(0) > 1.15 * slope + 1e-6
            ):
                continue
            val, p, tails = measure(bands(z))
            if (
                np.any(abs(val) > abs(base) + 0.18)
                or np.any(p < np.minimum(-1.5, p0 - 0.15))
                or np.any(p < -3)
            ):
                continue
            if np.any(abs(tails) > np.maximum(1.5, abs(t0) + 0.35)):
                continue
            cost = score(val, p, tails)
            if (
                cost < best
                and original - cost >= 0.35
                and max(abs(base[:span]) - abs(val[:span])) >= 0.25
            ):
                winner = (
                    off,
                    size,
                    curve,
                    z[sl].copy(),
                    val,
                    float(p.min()) if p.size else None,
                )
                best = cost
    return winner, {
        "trials": count,
        "before": base.tolist(),
        "min_pair_before": float(p0.min()) if p0.size else None,
        "bands_hz": limits,
        "energy_channels": [
            list(oh if i == 2 else tom) or "all" for i in range(len(limits))
        ],
        "score_before": float(original),
        "score_after": float(best),
    }


def run(path, rules, dest, weights=None):
    path = Path(path).resolve()
    dest = Path(dest)
    s = json.loads(path.read_text())
    r = s["rate"]
    n = s["frames"]
    if dest.exists():
        raise FileExistsError(dest)
    files = [
        ((path.parent / a).resolve(), (path.parent / b).resolve())
        for a, b in s["pairs"]
    ]
    if r < 22050 or not check(path)["map_match"]:
        raise ValueError("Check PCM24 map and sample rate")
    columns = list(recording_slices(b for _, b in files))
    channels = channel_sources(path, s)
    count = len(channels)
    groups = checked_groups(s.get("groups", {}), count)
    oh, tom = [groups.get(k, []) for k in ("oh", "tom")]
    if not rules.get("lanes"):
        raise ValueError("Missing attack rules")
    g = np.ones(count) / count if weights is None else np.asarray(weights, float)
    if g.shape != (count,) or not np.isfinite(g).all() or not g.any():
        raise ValueError("Invalid mono weights")
    hits = []
    for role in rules["lanes"].values():
        _, recording, side = channel_at(channels, role["index"])
        hits.extend(
            round(t * r / 1000)
            for t, _ in peaks(
                recording, role, r, 0, n, song_start=s["start"], side=side
            )[0]
        )
    rows = []
    patches = []
    old = 0
    for i, edit in enumerate(s["edits"]):
        j, d, L = edit[:3]
        prev, old = old, d
        if d <= prev:
            continue
        row = {
            "index": i + 1,
            "frame": j,
            "gap": d - prev,
            "original": edit,
            "status": "keep",
        }
        rows.append(row)
        h = round(0.12 * r)
        m = max(abs(prev), abs(d))
        start = j - h
        N = L + 2 * h
        if (
            start < 0
            or start + N > n
            or s["start"] + start < m
            or round(0.1 * r) < L
            or d - prev > L
            or any(
                s["start"] + start + N + m > audio_io.info(a).frames for a, _ in files
            )
        ):
            row["status"] = "range_guard"
            continue
        if any(j - 0.012 * r <= t <= j + L + 0.005 * r for t in hits):
            row["status"] = "attack_guard"
            continue
        x = np.column_stack(
            [
                audio_io.read(a, start=s["start"] + start - m, frames=N + 2 * m)[0]
                for a, b in files
            ]
        )
        y = np.column_stack(
            [audio_io.read(b, start=start, frames=N)[0] for a, b in files]
        )
        win, stats = choose(x, y, h, prev, d, L, r, g, oh, tom)
        row.update(stats)
        if win:
            off, size, curve, z, val, p = win
            s["edits"][i] = [j + off, d, size, curve]
            patches.append((j, z))
            row.update(
                status="candidate",
                proposal=s["edits"][i],
                after=val.tolist(),
                min_pair_after=p,
            )
            print(i + 1, edit, s["edits"][i], flush=True)
    dest.mkdir(parents=True)
    s["pairs"] = []
    for i, (a, b) in enumerate(files):
        z = audio_io.read(b, always_2d=True)[0]
        for j, patch in patches:
            z[j : j + len(patch)] = patch[:, columns[i]]
        name = f"{i + 1:02d}-{b.stem}.wav"
        audio_io.write(dest / name, z, r, subtype="PCM_24")
        s["pairs"].append([str(a), name])
    out = dest / "group.json"
    out.write_text(json.dumps(s, indent=2, ensure_ascii=False))
    if not check(out)["map_match"]:
        raise ValueError("Invalid output")
    (dest / "search.json").write_text(
        json.dumps(
            {
                "source": fingerprint(path),
                "output": fingerprint(out),
                "weights": g.tolist(),
                "rows": rows,
            },
            indent=2,
        )
    )
    print(len(rows), len(patches))


if __name__ == "__main__":
    run(
        sys.argv[1],
        json.loads(Path(sys.argv[2]).read_text()),
        sys.argv[3],
        np.load(sys.argv[4]) if len(sys.argv) > 4 else None,
    )
