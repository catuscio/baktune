"""Generate independent short PCM24 candidates and audit the actual outputs."""

import json
import sys
from pathlib import Path

import numpy as np

from check_group import check
from fill_audit import audit as fills
from optimize_fades import envelope
from seam_audit import audit as seams
from studio import audio_io
from tail_windows import low, windows


def render(x, edits):
    if (
        x.ndim != 2
        or not len(x)
        or not np.isfinite(x).all()
        or x.min() < -1
        or x.max() >= 1
    ):
        raise ValueError("Invalid source")
    z = np.empty_like(x)
    last = d = 0
    for j, b, L, c in edits:
        if (
            c not in ("linear_sum", "power", "half")
            or not last <= j < j + L <= len(x)
            or L < 2
            or last - d < 0
            or j + L - d > len(x)
            or j - b < 0
            or j + L - b > len(x)
        ):
            raise ValueError("Unsafe edit or source handles")
        z[last:j] = x[last - d : j - d]
        u, v = envelope(L, c)
        z[j : j + L] = u * x[j - d : j + L - d] + v * x[j - b : j + L - b]
        # Preserve existing rail contacts outside fades. Never generate a new overload.
        fade = z[j : j + L]
        if fade.min() < -1 or fade.max() >= 1:
            raise ValueError("Fade overload")
        last, d = j + L, b
    if d:
        raise ValueError("Last edit must return to zero delay")
    z[last:] = x[last:]
    return z


def optimize(x, r, groups, edits, index, options):
    d = edits[index][1]
    prev = edits[index - 1][1] if index else 0
    pad = round(0.075 * r)
    lo, hi = options["window_ms"]
    left = edits[index - 1][0] + edits[index - 1][2] if index else 0
    right = edits[index + 1][0] if index + 1 < len(edits) else len(x)

    def energy(signal, indices):
        return (signal[pad:-pad, indices] ** 2).mean()

    best = None
    for size in options.get("lengths_ms", [12, 20, 32, 48]):
        n = round(size * r / 1000)
        if n < max(2, d - prev):
            continue
        for t in np.arange(lo, hi, options.get("step_ms", 4)):
            k = round(t * r / 1000)
            if (
                k < left
                or k + n > right
                or k + n > round(hi * r / 1000)
                or k - pad - max(d, prev, 0) < 0
                or k + n + pad - min(d, prev, 0) > len(x)
            ):
                continue
            a = x[k - prev - pad : k - prev + n + pad]
            b = x[k - d - pad : k - d + n + pad]
            for curve in ("half", "power", "linear_sum"):
                u, v = envelope(n, curve)
                z = np.vstack([a[:pad], u * a[pad:-pad] + v * b[pad:-pad], b[-pad:]])
                if abs(z).max() >= 1:
                    continue
                score = 0
                for m in groups["tom"]:
                    metrics = windows(
                        low(a[:, m], r), low(b[:, m], r), low(z[:, m], r), r, pad, n
                    )
                    for w in metrics.values():
                        if w["reference_dbfs"] > -65:
                            score += max(abs(w["min_db"]), abs(w["max_db"]))
                for g in ["oh", "close"]:
                    ix = groups[g]

                    score += abs(
                        10
                        * np.log10(
                            (energy(z, ix) + 1e-12)
                            / (0.5 * (energy(a, ix) + energy(b, ix)) + 1e-12)
                        )
                    )
                item = (float(score), [int(k), d, n, curve])
                if best is None or item < best:
                    best = item
    if best is None:
        raise ValueError("No usable fade in allowed window")
    return best


def create(path, plan, rules, dest):
    path = Path(path)
    dest = Path(dest)
    if dest.exists():
        raise FileExistsError(dest)
    spec = json.loads(path.read_text())
    if not check(path)["map_match"]:
        raise ValueError("Bad input map")
    r = spec["rate"]
    src = [(path.parent / a).resolve() for a, _ in spec["pairs"]]
    if any(
        audio_io.info(a).subtype != "PCM_24" or audio_io.info(a).channels != 1
        for a in src
    ):
        raise ValueError("Mono PCM24 source required")
    x = np.column_stack(
        [audio_io.read(a, start=spec["start"], frames=spec["frames"])[0] for a in src]
    )
    if len(x) != spec["frames"]:
        raise ValueError("Incomplete source")
    edits = [e if len(e) == 4 else [*e, "linear_sum"] for e in spec["edits"]]
    report = {}
    for op in plan["operations"]:
        i = op["index"]
        if not 0 <= i < len(edits):
            raise ValueError("Invalid edit index")
        if op.get("remove"):
            edits.pop(i)
            continue
        if "delay_ms" in op:
            edits[i][1] = round(op["delay_ms"] * r / 1000)
        if "window_ms" in op:
            report[str(i)], edits[i] = optimize(x, r, spec["groups"], edits, i, op)
    z = render(x, edits)
    dest.mkdir()
    pairs = []
    for i, a in enumerate(src):
        name = f"mic-{i:03}.wav"
        audio_io.write(dest / name, z[:, i], r, subtype="PCM_24")
        pairs.append([str(a), name])
    target = dest / "group.json"
    target.write_text(json.dumps(dict(spec, edits=edits, pairs=pairs), indent=2))
    result = {
        "scores": report,
        "plan": plan,
        "group": check(target),
        "seams": seams(target),
        "fills": fills(target, rules),
    }
    (dest / "review.json").write_text(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":

    def load(p):
        return json.loads(Path(p).read_text())

    create(sys.argv[1], load(sys.argv[2]), load(sys.argv[3]), sys.argv[4])
