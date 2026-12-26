"""Single-thread research probes. Context exits restore the original module functions."""

from bisect import bisect_left
from contextlib import contextmanager
from unittest.mock import patch

import numpy as np
from scipy.signal import find_peaks

from core import bass_overlap, events
from core.bass_overlap import backtrack


def recover(x, rate, hop, flux, centers, offset, consensus):
    from core.events import _attack, _pitched_rise

    if not centers:
        return []
    y = x[:, 0] if x.shape[1] == 1 else x[:, np.argmax(np.sum(x * x, axis=0))]
    peaks, _ = find_peaks(
        flux, prominence=0.05 * flux.max(), distance=round(0.06 * rate / hop)
    )
    b = round(0.01 * rate)
    minimum = max(1.0e-5, 0.05 * abs(y).max())
    extra = []
    for p in peaks:
        c = int(p * hop + offset)
        i = bisect_left(centers, c)
        if (
            c < 6 * b
            or c + 7 * b >= len(x)
            or (i and centers[i - 1] > c - 18 * b)
            or (i < len(centers) and centers[i] < c + 18 * b)
            or (extra and c - extra[-1] < 18 * b)
        ):
            continue
        prior = y[c - 6 * b : c - b]
        body = y[c + b : c + 6 * b]
        level = np.std(body)
        if (
            level < minimum
            or level < 2 * np.std(prior)
            or np.std(y[c + 4 * b : c + 7 * b]) < 0.6 * level
        ):
            continue
        rise, period = _pitched_rise(y[c - 6 * b : c], y[c : c + 6 * b], rate)
        if rise < 0.6 or period < 0.25:
            continue
        t = _attack(x, rate, c, True, "finger")
        if t is not None and (not consensus or abs(c - t) <= rate * 0.005):
            extra.append(backtrack(y, rate, t))
    return extra


def _contact(x, rate, point):
    """A rise of upper partials can lead the body of a plucked bass note."""
    radius = round(rate * 0.010)
    width = round(rate * 0.012)
    start = point - radius - width - 1
    end = point + radius + width + 2
    if start < 0 or end > len(x):
        return point
    local = np.asarray(x[start:end], dtype=np.float64)
    curvature = np.diff(local, n=2)
    energies = np.r_[0.0, np.cumsum(curvature**2)]
    amplitude = np.sqrt(np.maximum(0.0, energies[width:] - energies[:-width]) / width)
    before, after = amplitude[:-width], amplitude[width:]
    i = int(np.argmax(after - before))
    # A later or ambiguous peak, a release or a single impulse must not
    # pull the marker. Require 3 dB growth and continued contact energy.
    if (
        not 0 < i < radius
        or after[i] < np.sqrt(2.0) * before[i]
        or amplitude[-1] < before[i]
    ):
        return point
    if abs(curvature[i + width : i + 2 * width]).max() > 12 * after[i] or np.std(
        local[-width:]
    ) < 1.1 * np.std(local[:width]):
        return point
    return point + i - radius


@contextmanager
def trial(name):
    """Observe the exact production peak curve without changing the installed engine."""
    if name == "current":
        yield
        return
    peaks = events.find_peaks
    select = bass_overlap.select_bass
    flux = None

    def observe(curve, *args, **kwargs):
        nonlocal flux
        if "prominence" in kwargs:
            flux = curve
        return peaks(curve, *args, **kwargs)

    def evaluate(x, rate, centers, refined):
        if name == "contact":
            y = x[:, 0] if x.shape[1] == 1 else x[:, np.argmax(np.sum(x * x, axis=0))]
            if sum(bass_overlap._bright_tail(y, rate, c) for c in centers) * 3 >= len(
                centers
            ):
                found = []
                for c in centers:
                    t = _contact(y, rate, c)
                    found.append(c if found and t <= found[-1] else t)
                return found
            return select(x, rate, centers, refined)
        if flux is None:
            raise RuntimeError("Missing shared attack evidence")
        hop = round(0.002 * rate)
        extra = recover(x, rate, hop, flux, centers, 15 * hop, name == "consensus")
        return sorted(select(x, rate, centers, refined) + extra)

    with (
        patch.object(events, "find_peaks", observe),
        patch.object(bass_overlap, "select_bass", evaluate),
    ):
        yield
