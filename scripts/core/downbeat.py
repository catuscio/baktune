"""Optional listening cue from repeated accents, never a project grid."""

import numpy as np


def _periodic(hits, beat):
    if len(hits) < 12:
        return None
    t, v = np.array(hits).T
    # Estimate pulse phase on a circle so a pickup is never assumed to be one.
    angle = np.mean(np.exp(2j * np.pi * t / beat))
    if abs(angle) < 0.70:
        # Eighth-note accompaniment cancels first-harmonic phase. Require
        # two well-aligned phases with clearly separated dynamics.
        second = np.mean(np.exp(4j * np.pi * t / beat))
        if abs(second) < 0.85:
            return None
        phase = np.angle(second) * beat / (4 * np.pi)
        ticks = np.rint(2 * (t - phase) / beat).astype(int)
        if np.any(np.diff(ticks) <= 0):
            return None
        even = ticks % 2 == 0
        if min(even.sum(), (~even).sum()) < 6:
            return None
        if np.median(v[even]) < np.median(v[~even]):
            even = ~even
        if np.quantile(v[even], 0.1) <= 1.4 * np.quantile(v[~even], 0.9):
            return None
        t, v = t[even], v[even]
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


def _kit(kick, snare, beat):
    """Use one synchronized kick/snare pair to corroborate a recurring accent."""
    if len(kick) < 5 or len(snare) < 6:
        return None
    t, w = np.asarray([*kick, *snare], dtype=float).T
    if not np.isfinite(t).all() or not np.isfinite(w).all() or np.ptp(t) > 17:
        return None
    # Fit the beat independent of the recording origin. Off-grid fills
    # contribute to phase but cannot count toward a repeated bar accent.
    angle = np.mean(np.exp(2j * np.pi * t / beat) * np.minimum(w, 1))
    phase = np.angle(angle) * beat / (2 * np.pi)
    slots = np.rint((t - phase) / beat).astype(int)
    keep = np.abs(t - phase - slots * beat) < min(0.060, beat * 0.14)
    if keep.sum() < 12:
        return None
    ids = slots - slots.min()
    n = ids.max() + 1
    if n < 16:
        return None
    # Scale each microphone independently. Repeated triggers in one
    # slot contribute once, even when both are loud.
    is_snare = np.arange(len(t)) >= len(kick)
    levels = np.zeros((2, n))
    for i in range(2):
        mask = (is_snare == i) & keep
        if mask.sum() < 4:
            return None
        reference = max(0.001, np.quantile(w[is_snare == i], 0.85))
        np.maximum.at(levels[i], ids[mask], np.minimum(1, w[mask] / reference))
    k, s = levels
    if (np.maximum(k, s) > 0.35).mean() < 0.65:
        return None
    candidates = []
    for period in (3, 4):
        kicks = np.array([k[j::period].mean() for j in range(period)])
        snares = np.array([s[j::period].mean() for j in range(period)])
        down = int(kicks.argmax())
        if kicks[down] < 0.70 or kicks[down] - np.partition(kicks, -2)[-2] < 0.30:
            continue
        # Require backbeats on 2 and 4 (2 and 3 for a waltz). Decline
        # equally strong kicks on 1 and 3, or a coincident snare.
        accents = np.roll(snares, -down)
        if accents[0] > 0.2:
            continue
        if period == 4:
            if min(accents[1], accents[3]) < 0.55 or accents[2] > 0.2:
                continue
        elif min(accents[1:]) < 0.5:
            continue
        strong = w >= 0.55 * np.quantile(w[~is_snare], 0.85)
        observed = np.flatnonzero(~is_snare & keep & (ids % period == down) & strong)
        repeats = len(np.unique(ids[observed]))
        if repeats >= 4:
            residual = np.abs(t[observed] - phase - slots[observed] * beat)
            at = t[observed[residual.argmin()]]
            candidates.append((period, float(at), repeats))
    return candidates[0] if len(candidates) == 1 else None


def advise(passages, tempos, *, kits=()):
    """Ask the listener to check one observed accent, not a projected song start."""
    if len(tempos) != 1:
        return None
    beat = 60 / tempos[0]
    choices = [cue for hits in passages if (cue := _periodic(hits, beat))]
    if 50 <= tempos[0] <= 200:
        choices.extend(cue for kick, snare in kits if (cue := _kit(kick, snare, beat)))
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
