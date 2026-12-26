"""Compare the embedded signal paths against the untouched production wheels."""

import hashlib

import numpy as np
from scipy import fft, ndimage, signal
from scipy.optimize import linear_sum_assignment
from scipy.special import expit


def probe():
    digest = hashlib.sha256()

    def remember(values):
        a = np.asarray(values)
        if not np.all(np.isfinite(a)):
            raise ValueError("Nonfinite output in runtime verification")
        digest.update(f"{a.shape}/{a.dtype}/".encode())
        digest.update(a.tobytes())

    rng = np.random.default_rng(91237)
    for dtype in (np.float32, np.float64):
        x = rng.normal(size=(12919, 2)).astype(dtype)
        mono = x[:, 0]
        for kind, cutoff in (("low", 150), ("high", 1500), ("bandpass", [80, 650])):
            sos = signal.butter(3, cutoff, fs=44100, btype=kind, output="sos")
            remember(sos)
            remember(signal.sosfilt(sos, x, axis=0))
            remember(signal.sosfiltfilt(sos, x.T))
        remember(signal.find_peaks(mono, height=0.1, prominence=0.2, distance=6)[0])
        remember(signal.windows.hann(1024, sym=False))
        remember(signal.correlate(mono, mono[:1024]))
        remember(signal.correlate(mono[:121], mono[:43]))
        remember(signal.resample_poly(x, 160, 441, axis=0))
        remember(signal.resample_poly(mono, 1, 2))
        for op in (
            ndimage.maximum_filter1d,
            ndimage.uniform_filter1d,
            ndimage.gaussian_filter1d,
            ndimage.median_filter,
        ):
            remember(op(mono, 7))
        remember(expit(mono))
        n = fft.next_fast_len(1547, real=True)
        data = fft.rfft(x[:n].T, workers=2)
        remember(data)
        remember(fft.irfft(data, n))
        remember(fft.rfftfreq(n))
        remember(linear_sum_assignment(x[:64]))
        remember(np.linalg.lstsq(x[:300], mono[:300], rcond=None)[0])
    return digest.hexdigest()


if __name__ == "__main__":
    print(probe())
