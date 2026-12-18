"""Distinguish a renewed low-drum attack from a ringing head or early reflection."""

import numpy as np
from scipy.signal import correlate


def _levels(clip):
    def blocks(y):
        return np.mean(y.reshape(23, -1) ** 2, axis=1)

    power = blocks(clip)
    edge = blocks(np.diff(clip, axis=0, prepend=clip[:1]))
    return np.array([power[:7].max(), edge[:7].max()]), np.array(
        [power[7:].max(), edge[7:].max()]
    )


def _reflection(before, after, unit):
    # Compare the attack, not the almost-periodic body of the note.
    # A quiet second strike can be genuine even if both pitches are identical.
    channel = np.argmax(np.sum(before**2, axis=0))
    a = before[1:, channel] - before[:-1, channel]
    b = after[1:, channel] - after[:-1, channel]
    template = a[8 * unit : 15 * unit]
    support = correlate(b, template, mode="valid")
    energy = np.cumsum(np.r_[0.0, b.astype(np.float64) ** 2])
    template_power = float(template @ template)
    norm = (energy[len(template) :] - energy[: -len(template)]) * template_power
    score = support**2 / (norm + 1e-20)
    peak = score.argmax()
    # An attenuated near-copy is compatible with a reflection. Equally
    # strong, identical attacks in sampled drums must remain eligible.
    return score[peak] > 0.70**2 and abs(support[peak]) < 0.48 * template_power


def contact(x, sr, center):
    """Return the location of a fresh stick or beater edge over a ringing body."""
    unit = max(1, round(0.001 * sr))
    if center < 10 * unit or center + 6 * unit > len(x):
        return None
    clip = x[center - 10 * unit : center + 6 * unit]
    diff = np.diff(clip, axis=0, prepend=clip[:1])
    edges = (diff**2).reshape(16, -1).mean(axis=1)
    peak = 8 + int(edges[8:].argmax())
    if edges[peak] < 3**2 * edges[:8].max() + 1e-14:
        return None
    return int(center + (peak - 10) * unit)


def uncertain(x, sr, previous, current, ratio, contrast):
    """Weak probable repeats remain available for review and edit protection."""
    dt = (current - previous) / sr
    if dt > 0.240 or ratio > 0.75:
        return False
    if ratio < 0.30 and contrast < 4.5:
        return True
    unit = max(1, round(sr * 0.001))
    if previous < 13 * unit or current + 10 * unit > len(x):
        return False
    a = x[previous - 13 * unit : previous + 10 * unit]
    b = x[current - 13 * unit : current + 10 * unit]
    floor, attack = _levels(b)
    # A resonating membrane can cross the short detector's threshold
    # once per cycle without adding either body energy or a new contact.
    if ratio < 0.55 and np.all(attack < 1.55**2 * floor + 1e-14):
        return True
    _, prior = _levels(a)
    if ratio < 0.25 and np.all(attack < 0.25**2 * prior + 1e-14):
        return True
    return bool(
        dt < 0.060 and attack[1] < 0.8**2 * prior[1] and _reflection(a, b, unit)
    )
