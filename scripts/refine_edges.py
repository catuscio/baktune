"""Compare alternate cut handles with fixed timing. Requires verified dry PCM24 mono group."""

import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from check_group import check
from optimize_fades import envelope
from scipy.signal import butter, sosfiltfilt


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
        sf.info(p).channels != 1 or sf.info(p).subtype != "PCM_24"
        for pair in pairs
        for p in pair
    ):
        raise ValueError("mono PCM24 required")
    if len(set(q.name for _, q in pairs)) != len(pairs):
        raise ValueError("duplicate names")
    dst.mkdir(parents=True, exist_ok=False)

    def ms(t):
        return round(t * r / 1000)

    suspects = []
    hold = []
    for name, t in detected["tracks"].items():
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
            [sf.read(p, start=pre + start - prev, frames=N)[0] for p, q in pairs]
        )
        b = np.column_stack(
            [sf.read(p, start=pre + start - d, frames=N)[0] for p, q in pairs]
        )
        # All candidates use a fixed scoring window, with the same reference and input arrays.
        groups = spec["groups"]

        def bands(t):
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

        u, v = bands(a), bands(b)

        def gains(pos, size, curve):
            left, right = envelope(size, curve)
            return np.pad(left[:, 0], (pos, N - pos - size), constant_values=(1, 0))[
                :, None
            ], np.pad(right[:, 0], (pos, N - pos - size), constant_values=(0, 1))[
                :, None
            ]

        A, B = gains(j - start, L, oldcurve)
        ref = A * a + B * b

        def diff(y):
            return np.max(abs(np.diff(y, n=2, axis=0)), axis=0)

        ceiling = np.maximum(diff(ref) * 1.18, 0.002)

        def score(f, g):
            ans = 0
            for w, x, y in zip([1, 0.9, 0.55], u, v):
                # Compare 12 ms windows with a 6 ms stride, including tails.
                def pwr(z):
                    cs = np.r_[0, z.sum(axis=1).cumsum()]
                    h = ms(12)
                    return (cs[h:] - cs[:-h])[:: ms(6)] + 1e-12

                e = 10 * np.log10(
                    pwr((f * x + g * y) ** 2)
                    / pwr(
                        (f * f * x * x + g * g * y * y)
                        / np.maximum(f * f + g * g, 1e-8)
                    )
                )
                ans += w * (np.max(abs(e)) + 0.25 * np.mean(abs(e)))
            return ans

        base = score(A, B)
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
                    f, g = gains(pos, width, curve)
                    z = f * a + g * b
                    if np.max(abs(z[pos : pos + width])) >= 0.99 or np.any(
                        diff(z) > ceiling
                    ):
                        continue
                    cost = score(f, g) + abs(shift) * 0.025 + width * 1000 / r * 0.009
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
        x = sf.read(p, start=pre, frames=n)[0]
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
        sf.write(dst / q.name, z, r, subtype="PCM_24")
    spec.update(pairs=[[str(p), q.name] for p, q in pairs], edits=new)
    m = dst / "group.json"
    m.write_text(json.dumps(spec, ensure_ascii=False, indent=2))
    if not check(m)["map_match"]:
        raise ValueError("render mismatch")
    (dst / "choices.json").write_text(json.dumps(report, indent=2))
    return m


if __name__ == "__main__":
    tune(sys.argv[1], sys.argv[3], json.loads(Path(sys.argv[2]).read_text()))
