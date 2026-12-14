"""Search shared waveform joins within user-bounded transition windows."""

import numpy as np
from scipy.signal import butter, sosfilt

from core.audio import envelope, render


def rms(x):
    return float(np.sqrt(np.mean(x * x)))


def choose(x, low, rate, left, right, old, new, bass):
    best = None
    # Keep both the source and destination handles within the transition.
    lo = left + max(0, old, new)
    hi = right + min(0, old, new)
    for milliseconds in [12, 24, 36, 48] if bass else [5, 9, 16, 24]:
        size = round(rate * milliseconds / 1000)
        if lo + size > hi:
            continue
        weights = {c: envelope(size, c) for c in ("linear_sum", "power")}
        for point in np.linspace(lo, hi - size, min(65, hi - size - lo + 1), dtype=int):
            j = int(point)
            a = x[j - old : j - old + size]
            b = x[j - new : j - new + size]
            u = low[j - old : j - old + size]
            v = low[j - new : j - new + size]
            corr = float(
                np.sum(a * b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12)
            )
            for curve, (p, q) in weights.items():
                blend = p * a + q * b
                if abs(blend).max() >= 1:
                    continue
                target = (rms(u) + rms(v)) / 2
                delta = 20 * np.log10((rms(p * u + q * v) + 1e-6) / (target + 1e-6))
                mismatch = rms(a - b) / (rms(a) + rms(b) + 1e-6)
                score = mismatch + abs(delta) * (0.2 if bass else 0.06) + rms(a - b) * 3
                score += (
                    0.08 * abs((j + size / 2) - (left + right) / 2) / (right - left)
                )
                score += 0.12 * (curve != ("linear_sum" if corr > 0.6 else "power"))
                if best is None or score < best[0]:
                    best = (
                        score,
                        [j, new, size, curve],
                        {
                            "correlation": round(corr, 3),
                            "low_db": round(float(delta), 2),
                            "mismatch": round(mismatch, 3),
                        },
                    )
    if best is None:
        raise ValueError("Need a longer transition or lower source peak")
    return best[1], best[2]


def edit(x, rate, transitions, protected, bass, stretch=False):
    """Delay in samples is absolute. A zero-delay transition ends the edit."""
    low = sosfilt(butter(3, 180, fs=rate, output="sos"), x, axis=0)
    edits = []
    audits = []
    last = old = 0
    for left, right, d in transitions:
        if not (last <= left < right <= len(x)) or abs(d) > 0.05 * rate or old == d:
            raise ValueError("Check transition order, window and delay")
        if any(
            left <= t < right or left <= t + d < right or left <= t + old < right
            for t in protected
        ):
            raise ValueError("Transition intersects a protected attack")
        count = 1
        if stretch:
            # Variable-hop synchronized overlap-add. Split the time change
            # between successive waveform-matched overlaps.
            count = min(
                6,
                (right - left) // (round(0.04 * rate) + 2 * max(abs(old), abs(d))),
                abs(d - old),
            )
            if count < 2:
                raise ValueError("Stretch needs more room")
        bounds = np.linspace(left, right, count + 1, dtype=int)
        delays = np.rint(np.linspace(old, d, count + 1)).astype(int)
        for i in range(count):
            item, audit = choose(
                x,
                low,
                rate,
                int(bounds[i]),
                int(bounds[i + 1]),
                int(delays[i]),
                int(delays[i + 1]),
                bass,
            )
            edits.append(item)
            audits.append(audit)
        old = d
        last = right
    if not edits or old:
        raise ValueError("End with zero delay")
    y = render(x, edits)
    for (j, _, size, _), audit in zip(edits, audits, strict=True):
        section = y[max(0, j - 1) : j + size + 1]
        audit["step"] = round(float(np.max(abs(np.diff(section, axis=0)))), 5)
        audit["review"] = bool(
            abs(audit["low_db"]) > 3 or audit["mismatch"] > 0.65 or audit["step"] > 0.15
        )
    return y, edits, audits
