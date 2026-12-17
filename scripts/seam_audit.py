"""Read-only PCM edge, repeated ambience, clipping and band-limited phase screens."""

import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from check_group import check
from core.tracks import drum_groups, performance
from delivery import recording_info
from phase_windows import STRING_BANDS
from studio import audio_io
from tail_windows import windows


def _positive_limit(subtype):
    # Float recordings can hold values between the PCM24 maximum and 0 dBFS,
    # and even above it. Full-scale contact is not proof of distortion.
    return 1.0 if subtype == "FLOAT" else 1 - 2**-23


def runs(x, subtype="PCM_24"):
    flags = (x >= _positive_limit(subtype)) | (x <= -1)
    bounds = np.flatnonzero(np.diff(flags.astype("int8"), prepend=0, append=0))
    return [[int(i), int(j - i)] for i, j in bounds.reshape(-1, 2)]


def clipping_runs(path, start, frames):
    """Scan a full take with bounded memory. Merge runs spanning read blocks."""
    with audio_io.reader(path) as stream:
        stream.seek(start)
        found = [[] for _ in range(stream.channels)]
        for offset in range(0, frames, 262144):
            size = min(262144, frames - offset)
            block = stream.read(size, dtype="float32", always_2d=True)
            if len(block) != size:
                raise ValueError("Short read during clipping check")
            for side, channel in enumerate(found):
                for index, count in runs(block[:, side], stream.subtype):
                    pos = offset + index
                    if channel and sum(channel[-1]) == pos:
                        channel[-1][1] += count
                    else:
                        channel.append([pos, count])
    return found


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
    verified = check(path)
    if not verified["map_match"]:
        raise ValueError("Check dry group first")
    return _audit_verified(
        path, s, verified["channels"], reference_levels=reference_levels
    )


def _audit_verified(
    path, s, channels, *, reference_levels=False, allow_incomplete=False
):
    r = s["rate"]
    g = drum_groups(s.get("groups", {}), channels)
    instrument = performance(s)
    bands = {
        "low": ("tom", 45, 180),
        "body": ("close", 130, 350),
        "high": ("oh", 5000, 15000),
    }
    if instrument in STRING_BANDS:
        bands[instrument] = (instrument, *STRING_BANDS[instrument])
    pairs = s["pairs"]
    N = s["frames"]
    pre = s["start"]
    if r < 22050:
        raise ValueError("Expected at least 22.05 kHz")
    pa = [(path.parent / u, path.parent / v) for u, v in pairs]
    clipping = []
    limits = []
    for a, b in pa:
        recording_info(a)
        meta = recording_info(b)
        limits.extend([_positive_limit(meta.subtype)] * meta.channels)
        orig = clipping_runs(a, pre, N)
        post = clipping_runs(b, 0, N)
        for before, after in zip(orig, post, strict=True):
            clipping.append(
                {
                    "mic": len(clipping),
                    "before": before,
                    "after": after,
                }
            )

    def chunk(col, a, b):
        return np.column_stack(
            [audio_io.read(p[col], start=a, frames=b - a)[0] for p in pa]
        )

    out = []
    incomplete = []
    prev = 0
    source_length = min(audio_io.info(a).frames for a, b in pa)
    for entry in s["edits"]:
        j, d, L = entry[:3]
        pad = round(0.075 * r)
        end = j + L
        start = pre + j - pad - max(prev, d)
        stop = pre + end + pad - min(prev, d)
        if j - pad < 0 or end + pad > N or start < 0 or stop > source_length:
            if not allow_incomplete:
                raise ValueError("Need 75 ms context and both source handles")
            incomplete.append(j)
            prev = d
            continue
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
        for mic in g.get("tom", []):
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
        for name, (role, lower, upper) in bands.items():
            if upper >= r / 2:
                continue
            band = filterband(raw, r, lower, upper)
            u, v = band[from_arm], band[to_arm]
            w = filterband(z, r, lower, upper)[H]

            energy = np.mean((1 - f) * u * u + f * v * v, axis=0)
            idx = g.get(role)
            if idx:
                drops[name] = round(
                    float(db(power(w)[idx].sum()) - db(energy[idx].sum())), 3
                )

            orig, den = _ratios(u, v, f)
            after, _ = _ratios(w, w, f)
            if reference_levels:
                levels[name] = {
                    "group": float(db(energy[idx].mean())) if idx else None,
                    "channels": db(energy).tolist(),
                }
            phase[name] = {
                f"{i}-{k}": round(float(after[i, k] - orig[i, k]), 3)
                for i, k in combinations(range(channels), 2)
                if den[i, k] > 1e-10
            }
        # Exact copied high-band tails are possible for positive shifts larger than the crossfade.
        overlap = d - prev - L
        repeat = 0 if overlap <= 0 else None
        repdb = None
        if overlap > 0 and g.get("oh") and r > 30000:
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
                "fade_fullscale": int((abs(z[H]) >= limits).sum()),
            }
        )
        prev = d
    result = {"clipping": clipping, "seams": out}
    if incomplete:
        result["incomplete"] = incomplete
    return result


if __name__ == "__main__":
    print(json.dumps(audit(sys.argv[1]), indent=2))
