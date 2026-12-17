"""Read-only PCM edge, repeated ambience, clipping and band-limited phase screens."""

import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from check_group import check
from studio import audio_io
from tail_windows import windows


def runs(x):
    # Full-scale contact is not proof of audible distortion.
    flags = (x >= 1 - 2**-23) | (x <= -1)
    bounds = np.flatnonzero(np.diff(flags.astype("int8"), prepend=0, append=0))
    return [[int(i), int(j - i)] for i, j in bounds.reshape(-1, 2)]


def db(v):
    return 10 * np.log10(np.maximum(1e-18, v))


def power(x):
    return np.mean(x * x, axis=0)


def corr(x, y):
    return float(np.mean(x * y) / np.sqrt(max(1e-20, np.mean(x * x) * np.mean(y * y))))


def filterband(x, rate, lo, hi):
    return sosfiltfilt(
        butter(3, [lo, hi], fs=rate, btype="bandpass", output="sos"), x, axis=0
    )


# Sum-vs-incoherent power relative to the two source arms. A single mic's gain change is not phase loss.
def _ratios(A, B, f):
    cov = ((A * (1 - f)).T @ A + (B * f).T @ B) / len(f)
    den = np.diag(cov)[:, None] + np.diag(cov)[None, :]
    return db(1 + 2 * cov / np.maximum(1e-18, den)), den


def audit(path, *, reference_levels=False):
    path = Path(path)
    s = json.loads(path.read_text())
    if not check(path)["map_match"]:
        raise ValueError("Check dry group first")
    r = s["rate"]
    g = s["groups"]
    pairs = s["pairs"]
    N = s["frames"]
    pre = s["start"]
    if r < 32000:
        raise ValueError("Rate too low for high band")
    pa = [(path.parent / u, path.parent / v) for u, v in pairs]
    clipping = []
    for i, (a, b) in enumerate(pa):
        if any(
            audio_io.info(p).subtype != "PCM_24" or audio_io.info(p).channels != 1
            for p in (a, b)
        ):
            raise ValueError("Mono PCM24 required")
        orig = runs(audio_io.read(a, start=pre, frames=N, dtype="float32")[0])
        post = runs(audio_io.read(b, dtype="float32")[0])
        clipping.append({"mic": i, "before": orig, "after": post})

    def chunk(col, a, b):
        return np.column_stack(
            [audio_io.read(p[col], start=a, frames=b - a)[0] for p in pa]
        )

    out = []
    prev = 0
    for entry in s["edits"]:
        j, d, L = entry[:3]
        pad = round(0.075 * r)
        end = j + L
        if j - pad < 0 or end + pad > N:
            raise ValueError("Need 75 ms context")
        start = pre + j - pad - max(prev, d)
        stop = pre + end + pad - min(prev, d)
        if start < 0 or stop > min(audio_io.info(a).frames for a, b in pa):
            raise ValueError("Missing handles")
        raw = chunk(0, start, stop)
        z = chunk(1, j - pad, end + pad)
        H = slice(pad, pad + L)

        pos = pre + j - start
        from_arm = slice(pos - prev, pos - prev + L)
        to_arm = slice(pos - d, pos - d + L)
        # Compare abrupt second differences against both contributing source neighborhoods.
        sl = slice(pad - 2, pad + L + 2)

        def slope(t):
            return np.max(abs(np.diff(t, n=2, axis=0)), axis=0)

        hit = slope(z[sl])
        ref = slope(raw[pad - 2 : len(raw) - pad + 2])
        spike = np.where((hit > 1.6 * ref) & (hit > 0.01))[0].tolist()
        phase = {}
        drops = {}
        levels = {}
        tails = {}
        left = pre + j - start - prev - pad
        right = pre + j - start - d - pad
        for mic in g["tom"]:
            track = filterband(raw[:, mic], r, 45, 180)
            tails[str(mic)] = windows(
                track[left : left + len(z)],
                track[right : right + len(z)],
                filterband(z[:, mic], r, 45, 180),
                r,
                pad,
                L,
            )
        f = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, L)))[:, None]
        for name, lower, upper in [
            ("low", 45, 180),
            ("body", 130, 350),
            ("high", 5000, 15000),
        ]:
            band = filterband(raw, r, lower, upper)
            u, v = band[from_arm], band[to_arm]
            w = filterband(z, r, lower, upper)[H]

            energy = np.mean((1 - f) * u * u + f * v * v, axis=0)
            idx = g[{"low": "tom", "body": "close", "high": "oh"}[name]]
            drops[name] = round(
                float(db(power(w)[idx].sum()) - db(energy[idx].sum())), 3
            )

            orig, den = _ratios(u, v, f)
            after, _ = _ratios(w, w, f)
            if reference_levels:
                levels[name] = {
                    "group": float(db(energy[idx].mean())),
                    "channels": db(energy).tolist(),
                }
            phase[name] = {
                f"{i}-{k}": round(float(after[i, k] - orig[i, k]), 3)
                for i, k in combinations(range(len(pa)), 2)
                if den[i, k] > 1e-10
            }
        # Exact copied high-band tails are possible for positive shifts larger than the crossfade.
        overlap = d - prev - L
        repeat = 0
        repdb = None
        if overlap > 0:
            hi = filterband(z[:, g["oh"]], r, 5000, 15000)
            length = min(overlap, pad)
            u = hi[pad - length : pad]
            v = hi[pad + L : pad + L + length]
            repeat = round(corr(u, v), 4)
            repdb = round(float(db(np.mean(u * u))), 2)
        out.append(
            {
                "frame": j,
                "curve": entry[3] if len(entry) > 3 else "linear_sum",
                "click_mics": spike,
                "fade_db": drops,
                "tom_windows": tails,
                "relative_pair_db": phase,
                **({"reference_dbfs": levels} if reference_levels else {}),
                "repeat_ms": round(max(0, overlap) * 1000 / r, 3),
                "repeat_corr": repeat,
                "repeat_dbfs": repdb,
                "fade_fullscale": int((abs(z[H]) >= 1 - 2**-23).sum()),
            }
        )
        prev = d
    return {"clipping": clipping, "seams": out}


if __name__ == "__main__":
    print(json.dumps(audit(sys.argv[1]), indent=2))
