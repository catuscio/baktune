"""Isolated phrase moves with quiet handles."""

import numpy as np

from core.audio import render


def phrase(x, rate, ms):
    """Move one phrase with a shared map, requiring quiet handles on both sides."""
    if not 8000 <= rate <= 192000 or not 0 < abs(ms) < len(x) * 1000 / rate:
        raise ValueError("Check sample rate and available audio")
    d = round(rate * ms / 1000)
    fade = round(rate * 0.012)
    guard = round(rate * 0.025)
    margin = abs(d) + fade + guard
    if not d or len(x) <= 2 * margin or not np.isfinite(x).all():
        raise ValueError("Invalid window or shift")
    peak = np.max(abs(x), axis=0)
    edges = np.maximum(
        np.max(abs(x[:margin]), axis=0), np.max(abs(x[-margin:]), axis=0)
    )
    if peak.max() < 1e-5 or np.any(edges > np.minimum(1e-5, peak * 0.001)):
        raise ValueError("Need an audible phrase with quiet handles on every channel")
    edits = [
        [max(d, 0), d, fade, "linear_sum"],
        [len(x) - fade + min(d, 0), 0, fade, "linear_sum"],
    ]
    return render(x, edits), edits
