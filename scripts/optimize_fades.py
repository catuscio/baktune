"""Rank shared crossfades on existing dry mono group slices. No DAW operations."""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, find_peaks, sosfiltfilt

from check_group import check
from studio import audio_io


def envelope(length, curve):
    f = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, length)))[:, None]
    norm = ((1 - f) ** 2 + f**2) ** {"linear_sum": 0, "half": 0.25, "power": 0.5}[curve]
    return (1 - f) / norm, f / norm


def improve(x, y, spec):
    rate = spec["rate"]

    def ms(t):
        return round(rate * t / 1000)

    if rate < 32000 or x.shape != y.shape or x.ndim != 2:
        raise ValueError("Requires aligned multi-mic clips at 32 kHz or higher")
    groups = spec["groups"]
    ids = [mic for k in ("tom", "oh", "close") for mic in groups[k]]
    if sorted(ids) != list(range(x.shape[1])) or any(
        not groups[k] for k in ("tom", "oh", "close")
    ):
        raise ValueError("Assign each mic once, with tom, oh and close groups present")
    filters = [
        (groups[key], butter(3, [lo, hi], fs=rate, btype="bandpass", output="sos"))
        for key, lo, hi in [("tom", 60, 240), ("oh", 5000, 15000), ("close", 45, 350)]
    ]

    def bands(w):
        return [sosfiltfilt(sos, w[..., idx], axis=-2) for idx, sos in filters]

    src = bands(x)
    z = y.copy()
    prev = 0
    audit = []
    edits = []
    pad = ms(50)
    for entry in spec["edits"]:
        j, d, L = entry[:3]
        original = entry[3] if len(entry) > 3 else "linear_sum"
        if (
            j < pad
            or j + L + pad > len(y)
            or j < max(prev, d)
            or j + L - min(prev, d) > len(x)
            or ms(32) < L
        ):
            raise ValueError("Check fade placement, duration and source handles")
        u = x[j - prev : j - prev + L]
        v = x[j - d : j - d + L]
        options = [(L, 0, original)]
        samples = [y[j : j + L]]
        for size in dict.fromkeys([L, ms(14), ms(10), ms(6)]):
            if size < max(2, d - prev):
                continue
            for shift in range(0, L - size + 1, ms(2)):
                for curve in ("linear_sum", "half", "power"):
                    if (size, shift, curve) == options[0]:
                        continue
                    left, right = envelope(size, curve)
                    k = shift + size
                    piece = np.concatenate(
                        (u[:shift], u[shift:k] * left + v[shift:k] * right, v[k:])
                    )
                    options.append((size, shift, curve))
                    samples.append(piece)
        batch = np.repeat(y[None, j - pad : j + L + pad], len(options), axis=0)
        batch[:, pad : pad + L] = samples
        left, right = envelope(L, "linear_sum")
        changes = []
        for signal, raw in zip(bands(batch), src, strict=True):
            ref = (
                raw[j - prev : j - prev + L] ** 2 * left
                + raw[j - d : j - d + L] ** 2 * right
            )
            changes.append(
                10
                * np.log10(
                    (np.mean(signal[:, pad : pad + L] ** 2, axis=(1, 2)) + 1e-18)
                    / (np.mean(ref) + 1e-18)
                )
            )
        vals = np.array(changes).T
        slope = np.max(
            abs(np.diff(batch[:, pad - 1 : pad + L + 1], axis=1)), axis=(1, 2)
        )
        score = np.abs(vals) @ np.array([1, 0.85, 0.35]) + np.array(
            [0.035 * (L - s) * 1000 / rate for s, _, _ in options]
        )
        good = (
            np.all(abs(vals) <= abs(vals[0]) + np.array([0.1, 0.1, 0.4]), axis=1)
            & (slope <= 1.2 * slope[0])
            & (np.max(np.abs(samples), axis=(1, 2)) < 0.99)
        )
        k = int(np.argmin(np.where(good, score, np.inf)))
        if not good[k] or score[k] > score[0] - 0.85 or max(abs(vals[0, :2])) < 1.7:
            k = 0
        size, shift, curve = options[k]
        if k:
            z[j : j + L] = np.floor(samples[k] * 2**23) / 2**23
        edits.append([j + shift, d, size, curve])
        audit.append(
            {
                "frame": j,
                "candidates": len(options),
                "changed": bool(k),
                "before": vals[0].round(3).tolist(),
                "after": vals[k].round(3).tolist(),
            }
        )
        prev = d
    # A different high-band peak may be bleed. Keep the baseline when ambiguous.
    block = ms(1)
    sos = butter(3, [1800, 10000], fs=rate, btype="bandpass", output="sos")

    def env(audio):
        mag = sosfiltfilt(sos, audio, axis=0)
        return np.sqrt(
            np.mean(
                mag[: len(audio) // block * block].reshape(-1, block, audio.shape[1])
                ** 2,
                axis=1,
            )
        )

    baseline = env(y)
    while True:
        test = env(z)
        suspect = []
        for first, second in zip(baseline.T, test.T, strict=True):
            threshold = 0.15 * first.max()
            distance = round(ms(45) / block)
            old = find_peaks(first, height=threshold, distance=distance)[0]
            new = find_peaks(second, height=threshold, distance=distance)[0]
            suspect.extend(
                int(p) * block
                for u, v in ((old, new), (new, old))
                for p in u
                if not np.any(abs(v - p) * block <= ms(4))
            )
        if not suspect:
            break
        remaining = [i for i, row in enumerate(audit) if row["changed"]]
        if not remaining:
            raise ValueError("Unexpected baseline mismatch")
        for i in {
            min(remaining, key=lambda h: abs(audit[h]["frame"] - point))
            for point in suspect
        }:
            entry = spec["edits"][i]
            start, delay, length = entry[:3]
            z[start : start + length] = y[start : start + length]
            edits[i] = [
                start,
                delay,
                length,
                entry[3] if len(entry) > 3 else "linear_sum",
            ]
            row = audit[i]
            row.update(changed=False, after=row["before"], fallback="peak_review")
    return z, edits, audit


def run(path, dest):
    path = Path(path).resolve()
    dest = Path(dest).resolve()
    spec = json.loads(path.read_text())
    if not check(path)["map_match"]:
        raise ValueError("Baseline map mismatch")
    src = [(path.parent / a).resolve() for a, b in spec["pairs"]]
    dry = [(path.parent / b).resolve() for a, b in spec["pairs"]]
    if any(
        audio_io.info(p).channels != 1 or audio_io.info(p).subtype != "PCM_24"
        for p in src + dry
    ):
        raise ValueError("Use mono PCM24")
    x = np.column_stack(
        [audio_io.read(p, start=spec["start"], frames=spec["frames"])[0] for p in src]
    )
    y = np.column_stack([audio_io.read(p)[0] for p in dry])
    z, edits, audit = improve(x, y, spec)
    if len({p.name for p in dry}) != len(dry):
        raise ValueError("Duplicate filename")
    dest.mkdir(parents=True, exist_ok=False)
    for i, p in enumerate(dry):
        audio_io.write(dest / p.name, z[:, i], spec["rate"], subtype="PCM_24")
    spec.update(
        edits=edits, pairs=[[str(p), q.name] for p, q in zip(src, dry, strict=True)]
    )
    manifest = dest / "group.json"
    manifest.write_text(json.dumps(spec, ensure_ascii=False, indent=2))
    result = check(manifest)
    result["fades_detail"] = audit
    (dest / "audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["map_match"]:
        raise ValueError("Output check failed")
    return result


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("uv run --locked scripts/optimize_fades.py group.json NEW_DIRECTORY")
    print(run(*sys.argv[1:])["map_match"])
