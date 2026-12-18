"""Optional listening cue from repeated accents, never a project grid."""

import numpy as np


def _periodic(hits, beat):
    if len(hits) < 12:
        return None
    t, v = np.array(hits).T
    # Estimate pulse phase on a circle so a pickup is never assumed to be one.
    angle = np.mean(np.exp(2j * np.pi * t / beat))
    if abs(angle) < 0.70:
        return None
    origin = np.angle(angle) * beat / (2 * np.pi)
    slots = np.rint((t - origin) / beat).astype(int)
    keep = abs(t - origin - slots * beat) < min(0.045, 0.10 * beat)
    if keep.mean() < 0.80:
        return None
    slots, v, t = slots[keep], v[keep], t[keep]
    if np.any(np.diff(slots) <= 0) or len(slots) < 0.70 * (slots[-1] - slots[0] + 1):
        return None
    choices = []
    for period in (3, 4):
        groups = [v[slots % period == i] for i in range(period)]
        if min(map(len, groups)) < 4:
            continue
        levels = np.array([np.median(g) for g in groups])
        winner = int(levels.argmax())
        second = np.partition(levels, -2)[-2]
        if levels[winner] < 1.20 * second:
            continue
        # A true repeated accent should separate from ordinary beats even
        # with isolated fills or a missing measure. Reject split accents.
        cutoff = (levels[winner] + second) / 2
        accented = v > cutoff
        expected = slots % period == winner
        match = accented & expected
        if match.sum() < 4 or match.sum() < 0.85 * max(expected.sum(), accented.sum()):
            continue
        choices.append((period, float(t[match][0]), int(match.sum())))
    return choices[0] if len(choices) == 1 else None


def advise(passages, tempos):
    """Ask the listener to check one observed accent, not a projected song start."""
    if len(tempos) != 1:
        return None
    beat = 60 / tempos[0]
    choices = [cue for hits in passages if (cue := _periodic(hits, beat))]
    if not choices:
        return None
    period, at, repeats = min(choices, key=lambda item: item[1])
    cycle = period * beat
    for other, time, _ in choices:
        delta = time - at
        if other != period or abs(delta - round(delta / cycle) * cycle) > 0.060:
            return None
    return {
        "status": "review",
        "accent_seconds": round(at, 6),
        "period_beats": period,
        "repetitions": repeats,
    }
