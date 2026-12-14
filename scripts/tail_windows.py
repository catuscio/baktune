"""Per-mic residual energy against the two unedited source arms."""

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfiltfilt


def low(w, rate):
    return sosfiltfilt(
        butter(3, [45, 180], fs=rate, btype="bandpass", output="sos"), w, axis=0
    )


def power(w, n):
    return np.maximum(uniform_filter1d(w * w, n, axis=0), 1e-16)


def windows(a, b, z, rate, pad, length, short=12, long=60):
    """Inputs already bandpassed, shape (2*pad+length,)."""
    if len(a) != len(b) or len(a) != len(z) or len(z) != 2 * pad + length:
        raise ValueError("Tail context mismatch")
    out = {}
    for ms in (short, long):
        n = round(rate * ms / 1000)
        if not 1 <= n <= pad:
            raise ValueError("Check window and context")
        guard = n // 2
        sl = slice(pad - guard, pad + length + guard)
        f = np.clip((np.arange(length + 2 * guard) - guard) / max(1, length - 1), 0, 1)
        ref = (1 - f) * power(a, n)[sl] + f * power(b, n)[sl]
        delta = 10 * np.log10(power(z, n)[sl] / ref)
        k = int(delta.argmin())
        out[str(ms)] = {
            "min_db": round(float(delta[k]), 3),
            "max_db": round(float(delta.max()), 3),
            "offset_ms": round((k - guard) * 1000 / rate, 3),
            "reference_dbfs": round(float(10 * np.log10(ref[k])), 2),
            "decay_delta_db": round(float(delta[-1] - delta[0]), 3),
        }
    return out
