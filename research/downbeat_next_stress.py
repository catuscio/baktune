"""Probe accent ambiguity with independent random pickup and gain choices."""

from collections import Counter

import numpy as np

from core.downbeat import advise


def trial(rng, period, counts):
    bpm = int(rng.integers(100, 141))
    beat = 60 / bpm
    origin = rng.uniform(2, 300)
    bars = 6
    t = origin + np.arange(period * bars) * beat + rng.normal(0, 0.009, period * bars)
    k = [(at, rng.uniform(0.7, 1)) for i, at in enumerate(t) if i % period == 0]
    s = [
        (at, rng.uniform(0.45, 0.7))
        for i, at in enumerate(t)
        if i % period in ((1, 3) if period == 4 else (1, 2))
    ]
    pickup = [(origin - 0.5 * beat, 0.45)]
    fills = [(origin + (3 * period + j * 0.25) * beat, 0.20) for j in range(period * 4)]

    def shifted(rows, delta):
        return [(at + delta * beat, v) for at, v in rows]

    def vote(label, pairs, tempos=(bpm,)):
        cue = advise([kick for kick, _ in pairs], tempos, kits=pairs)
        if cue:
            error = (cue["accent_seconds"] - origin) % (period * beat)
            ok = (
                cue["period_beats"] == period
                and min(error, period * beat - error) <= 0.07
            )
            counts[label + ("_hit" if ok else "_miss")] += 1

    vote("pickup", [(pickup + k, s)])
    vote("fills", [(k, s + fills)])
    vote("swap", [(s, k)])
    vote(
        "phase_conflict",
        [(k, s), (shifted(k, period * 10 + 1), shifted(s, period * 10 + 1))],
    )
    vote("aligned", [(k, s), (shifted(k, period * 10), shifted(s, period * 10))])
    vote("partial", [(k[:3], s)])
    vote("offbeat_snare", [(k, shifted(s, 0.5))])
    vote("half_time", [(k, s[::2])])
    vote("ambiguous", [(k, s)], (bpm, bpm / 2))
    vote("rotated", [(shifted(k, 1), shifted(s, 1))])


def check():
    rng = np.random.default_rng(29803)
    for period in (3, 4):
        counts = Counter()
        for _ in range(100):
            trial(rng, period, counts)
        print(period, dict(counts))


if __name__ == "__main__":
    check()
