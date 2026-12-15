"""Estimate acoustic events. Keep performance annotations independent."""

import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import find_peaks


def detect(x, rate, bpm, division, style):
    if not 30 <= bpm <= 300 or division not in {4, 8, 12, 16, 24, 32, 48, 64}:
        raise ValueError("Check tempo and subdivisions per bar")
    hop = round(rate * 0.002)
    sustained = style in {"finger", "slide", "legato", "bass"}
    size = hop * (24 if sustained else 10)
    lag = 6 if sustained else 3
    if len(x) < size + (lag + 1) * hop:
        return []
    windows = np.lib.stride_tricks.sliding_window_view(x, size, axis=0)[::hop]
    band = np.fft.rfftfreq(size, 1 / rate)
    mask = (band >= 50) & (band <= 9000)
    # Bound memory even with high-rate stereo prints.
    taper = np.hanning(size)
    # Only the lagged overlap crosses chunk boundaries. Keep no full-song
    # spectrogram and cap the transient FFT buffer at high sample rates.
    chunk = min(256, max(1, 512_000 // (size * x.shape[1])))
    flux = np.empty(len(windows) - lag, dtype=np.float64)
    for start in range(0, len(flux), chunk):
        frames = windows[start : start + chunk + lag]
        fft = abs(np.fft.rfft(frames * taper, axis=-1))
        power = np.sqrt(fft[:, :, mask]).sum(axis=1)
        flux[start : start + chunk] = np.maximum(power[lag:] - power[:-lag], 0).sum(
            axis=1
        )
    local = median_filter(flux, size=101, mode="nearest")
    distance = 240 / bpm / division * (0.68 if style == "strum" else 0.43)
    peaks, _ = find_peaks(
        flux,
        prominence=np.maximum(
            local * (3 if sustained else 1.8),
            flux.max() * (0.30 if sustained else 0.09),
        ),
        distance=max(1, min(0.09, distance) * rate / hop),
    )
    return [int((p + 3) * hop + size // 2) for p in peaks]


def contour(x, rate, bass):
    """Return sparse autocorrelation estimates, declining low-confidence frames."""
    y = x[:, np.argmax(np.mean(x * x, axis=0))]
    size = round(rate * (0.09 if bass else 0.055))
    stride = round(rate * 0.01)
    floor = max(1e-6, np.max(abs(y)) * 0.004)
    result = []
    for start in range(0, len(y) - size + 1, stride):
        frame = y[start : start + size]
        if np.max(abs(frame)) < floor:
            continue
        z = frame - frame.mean()
        ac = np.fft.irfft(abs(np.fft.rfft(z, n=2 * size)) ** 2)
        lo = max(2, int(rate / (500 if bass else 1450)))
        hi = min(size // 2, int(rate / (28 if bass else 65)))
        p = find_peaks(ac[lo:hi])[0] + lo
        if len(p) and ac[0] > 0:
            p = p[ac[p] >= max(ac[0] * 0.48, ac[p].max() * 0.91)]
            if len(p):
                result.append(
                    [round((start + size / 2) / rate, 4), round(rate / p[0], 1)]
                )
    return result


def landmarks(x, rate, markers, refs, tolerance):
    """Measure reference deltas only for unambiguous one-to-one pairs."""
    step = round(rate * 0.005)
    rms = np.sqrt(
        np.mean(
            x[: len(x) // step * step].reshape(-1, step, x.shape[1]) ** 2, axis=(1, 2)
        )
    )
    rows = []
    for i, t in enumerate(markers):
        stop = markers[i + 1] if i + 1 < len(markers) else len(x)
        start = t // step
        window = rms[start : stop // step]
        peak = release = None
        if len(window) and window.max() > 1e-6:
            idx = int(window[:20].argmax())
            peak = (idx + start) * step
            quiet = np.flatnonzero(window[idx:] < window[idx] * 0.09)
            for k in quiet:
                if k + idx + 3 <= len(window) and np.all(
                    window[idx + k : idx + k + 3] < window[idx] * 0.09
                ):
                    release = int((start + idx + k) * step)
                    break
        nearby = [v for v in refs if abs(v - t) <= tolerance]
        ref = None
        if (
            len(nearby) == 1
            and sum(abs(u - nearby[0]) <= tolerance for u in markers) == 1
        ):
            ref = nearby[0]
        rows.append(
            {
                "sample": t,
                "peak": peak,
                "release": release,
                "gap_ms": round((stop - release) * 1000 / rate, 1)
                if release and i + 1 < len(markers)
                else None,
                "ref": ref,
                "delta": round((t - ref) * 1000 / rate, 1) if ref is not None else None,
            }
        )
    return rows
