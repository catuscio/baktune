"""Render identical sample moves across linked channels."""

import numpy as np


def envelope(length, curve):
    f = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, length)))[:, None]
    norm = ((1 - f) ** 2 + f**2) ** {"linear_sum": 0, "half": 0.25, "power": 0.5}[curve]
    return (1 - f) / norm, f / norm


def working_divisor(x):
    """Reserve headroom for float recordings above unity using exact binary scaling."""
    peak = max(float(x.max()), -float(x.min()))
    if peak < 1:
        return 1.0
    if not np.isfinite(peak):
        raise ValueError("Invalid float peak")
    # A power crossfade can sum up to sqrt(2) times either input.
    return 2.0 ** (int(np.frexp(peak)[1]) + 1)


def render(x, edits):
    if (
        x.ndim != 2
        or not len(x)
        or not np.isfinite(x).all()
        or x.min() < -1
        or x.max() >= 1
    ):
        raise ValueError("Invalid source")
    z = np.empty_like(x)
    last = d = 0
    for j, b, L, c in edits:
        if (
            c not in ("linear_sum", "power", "half")
            or not last <= j < j + L <= len(x)
            or L < 2
            or last - d < 0
            or j + L - d > len(x)
            or j - b < 0
            or j + L - b > len(x)
        ):
            raise ValueError("Unsafe edit or source handles")
        z[last:j] = x[last - d : j - d]
        u, v = envelope(L, c)
        z[j : j + L] = u * x[j - d : j + L - d] + v * x[j - b : j + L - b]
        # Preserve existing rail contacts outside fades. Never generate a new overload.
        fade = z[j : j + L]
        if fade.min() < -1 or fade.max() >= 1:
            raise ValueError("Fade overload")
        last, d = j + L, b
    if d:
        raise ValueError("Last edit must return to zero delay")
    z[last:] = x[last:]
    return z
