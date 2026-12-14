"""Compare alternate cut handles with fixed timing. Requires verified dry PCM24 mono group."""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from check_group import check
from optimize_fades import envelope
from studio import audio_io


def _bands(t, r, groups):
    return [
        sosfiltfilt(
            butter(3, [lo, hi], fs=r, btype="bandpass", output="sos"),
            t[:, idx],
            axis=0,
        )
        for lo, hi, idx in [
            (60, 240, groups["tom"]),
            (5000, 15000, groups["oh"]),
            (45, 350, groups["close"]),
        ]
    ]


def _gains(pos, size, curve, frames):
    left, right = envelope(size, curve)
    return np.pad(left[:, 0], (pos, frames - pos - size), constant_values=(1, 0))[
        :, None
    ], np.pad(right[:, 0], (pos, frames - pos - size), constant_values=(0, 1))[:, None]


def _curvature(y):
    return np.max(abs(np.diff(y, n=2, axis=0)), axis=0)


def tune(path, output, detected):
    path = Path(path)
    dst = Path(output)
    spec = json.loads(path.read_text())
    r = spec["rate"]
    n = spec["frames"]
    pre = spec["start"]
    if not check(path)["map_match"]:
        raise ValueError("unverified")
    pairs = [[(path.parent / p).resolve() for p in pair] for pair in spec["pairs"]]
    if r < 32000 or any(
        audio_io.info(p).channels != 1 or audio_io.info(p).subtype != "PCM_24"
        for pair in pairs
        for p in pair
    ):
        raise ValueError("mono PCM24 required")
    if len({q.name for _, q in pairs}) != len(pairs):
        raise ValueError("duplicate names")
    dst.mkdir(parents=True, exist_ok=False)

    def ms(t):
        return round(t * r / 1000)

    # Compare 12 ms windows with a 6 ms stride, including tails.
    def pwr(z):
        cs = np.r_[0, z.sum(axis=1).cumsum()]
        h = ms(12)
        return (cs[h:] - cs[:-h])[:: ms(6)] + 1e-12

    def score(f, g, u, v):
        ans = 0
        for w, x, y in zip([1, 0.9, 0.55], u, v, strict=True):
            e = 10 * np.log10(
                pwr((f * x + g * y) ** 2)
                / pwr((f * f * x * x + g * g * y * y) / np.maximum(f * f + g * g, 1e-8))
            )
            ans += w * (np.max(abs(e)) + 0.25 * np.mean(abs(e)))
        return ans

    suspects = []
    hold = []
    for t in detected["tracks"].values():
        suspects.extend(ms(row[0]) for row in t["extra"] + t["missing"])
        hold.extend(ms(row[0]) for row in t.get("protected", []))
    hold.extend(ms(row[0]) for row in detected.get("combined", {}).get("events", []))
    new = []
    report = []
    prev = 0
    for no, entry in enumerate(spec["edits"]):
        j, d, L = entry[:3]
        oldcurve = entry[3] if len(entry) > 3 else "linear_sum"
        delta = d - prev
        center = j + L // 2
        margin = min(
            ms(82),
            center,
            n - center,
            pre + center - max(d, prev),
            n + min(d, prev) - center,
        )
        suspect = any(abs(t - center) < ms(48) for t in suspects)
        if margin < ms(65) or (delta <= L and not suspect):
            new.append(entry)
            prev = d
            continue
        start = center - margin
        N = margin * 2
        a = np.column_stack(
            [audio_io.read(p, start=pre + start - prev, frames=N)[0] for p, q in pairs]
        )
        b = np.column_stack(
            [audio_io.read(p, start=pre + start - d, frames=N)[0] for p, q in pairs]
        )
        # All candidates share the same scoring window and reference.
        u = _bands(a, r, spec["groups"])
        v = _bands(b, r, spec["groups"])
        A, B = _gains(j - start, L, oldcurve, N)
        ref = A * a + B * b
        ceiling = np.maximum(_curvature(ref) * 1.18, 0.002)
        base = score(A, B, u, v)
        best = (
            base + min(4, max(0, delta - L) * 1000 / r * 0.24) + (2.5 if suspect else 0)
        )
        choice = entry
        for width in sorted(
            set(
                [ms(x) for x in (10, 14, 18, 24, 32, 40, 48)]
                + [max(ms(8), delta + ms(2))]
            )
        ):
            if width < delta or width > ms(50):
                continue
            for shift in (0, -6, 6, -12, 12, -18, 18):
                pos = margin - width // 2 + ms(shift)
                if pos < 0 or pos + width > N:
                    continue
                loc = start + pos
                if (no and loc < new[-1][0] + new[-1][2]) or (
                    no + 1 < len(spec["edits"])
                    and loc + width > spec["edits"][no + 1][0]
                ):
                    continue
                if any(
                    loc - max(prev, d) - ms(7)
                    <= t
                    <= loc + width - min(prev, d) + ms(7)
                    for t in hold
                ):
                    continue
                for curve in ("linear_sum", "half", "power"):
                    f, g = _gains(pos, width, curve, N)
                    z = f * a + g * b
                    if np.max(abs(z[pos : pos + width])) >= 0.99 or np.any(
                        _curvature(z) > ceiling
                    ):
                        continue
                    cost = (
                        score(f, g, u, v)
                        + abs(shift) * 0.025
                        + width * 1000 / r * 0.009
                    )
                    if cost < best:
                        best = cost
                        choice = [loc, d, width, curve]
        report.append([no, entry, choice, round(float(base), 3), round(float(best), 3)])
        new.append(choice)
        prev = d
    return render(spec, pairs, new, dst, report)


def render(spec, pairs, new, dst, report):
    r = spec["rate"]
    pre = spec["start"]
    n = spec["frames"]
    for p, q in pairs:
        x = audio_io.read(p, start=pre, frames=n)[0]
        z = x.copy()
        last = delay = 0
        for row in new:
            j, d, L = row[:3]
            if min(last - delay, j - d) < 0 or max(j + L - delay, j + L - d) > len(x):
                raise ValueError("missing handle")
            z[last:j] = x[last - delay : j - delay]
            left, right = envelope(L, row[3] if len(row) > 3 else "linear_sum")
            z[j : j + L] = (
                x[j - delay : j - delay + L] * left[:, 0]
                + x[j - d : j - d + L] * right[:, 0]
            )
            last = j + L
            delay = d
        if delay:
            raise ValueError("final delay must return to zero")
        audio_io.write(dst / q.name, z, r, subtype="PCM_24")
    spec.update(pairs=[[str(p), q.name] for p, q in pairs], edits=new)
    m = dst / "group.json"
    m.write_text(json.dumps(spec, ensure_ascii=False, indent=2))
    if not check(m)["map_match"]:
        raise ValueError("render mismatch")
    (dst / "choices.json").write_text(json.dumps(report, indent=2))
    return m


if __name__ == "__main__":
    tune(sys.argv[1], sys.argv[3], json.loads(Path(sys.argv[2]).read_text()))
