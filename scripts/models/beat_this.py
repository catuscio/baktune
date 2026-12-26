"""Optional Beat This! fixed 30-second ONNX adapter. No model loading or I/O."""

from functools import lru_cache
from math import gcd

import numpy as np

RATE = 22050
WIDTH = 1500
BORDER = 6
STEP = WIDTH - 2 * BORDER


@lru_cache(maxsize=1)
def _filters():
    from scipy import fft

    # Slaney mel scale with a linear region up to 1 kHz. Match the training
    # front end's unnormalized triangular filters, excluding the two endpoints.
    step = np.log(6.4) / 27
    mel = np.linspace(30 * 0.015, 15 + np.log(11) / step, 130)
    edges = np.where(mel <= 15, mel / 0.015, 1000 * np.exp((mel - 15) * step))
    freq = fft.rfftfreq(1024, 1 / RATE)[:, None]
    left = (freq - edges[:-2]) / (edges[1:-1] - edges[:-2])
    right = (edges[2:] - freq) / (edges[2:] - edges[1:-1])
    return np.maximum(0, np.minimum(left, right)).astype("f")


@lru_cache(maxsize=1)
def _window():
    from scipy import signal

    weights = signal.windows.hann(1024, sym=False).astype("f")
    weights.flags.writeable = False
    return weights


def logmel(samples, rate):
    from scipy import fft, signal

    x = np.asarray(samples, dtype="f")
    if (
        x.ndim != 1
        or not np.isfinite(x).all()
        or len(x) < 1
        or not 8000 <= rate <= 384000
    ):
        raise ValueError("Expected finite mono audio")
    if rate != RATE:
        factor = gcd(rate, RATE)
        x = signal.resample_poly(x, RATE // factor, rate // factor)
    frames = np.lib.stride_tricks.sliding_window_view(
        np.pad(x, 512, mode="reflect"), 1024
    )[::441]
    window = _window()
    result = np.empty((len(frames), 128), dtype="f")
    # Bound FFT temporaries, keeping original BLAS batches (including a
    # possible single-row tail) for the same floating-point rounding.
    slab = 128
    # Short passages cost less without a separate magnitude buffer.
    scratch = (
        np.empty((min(WIDTH, len(frames)), 513), dtype="f")
        if len(frames) > 2 * slab
        else None
    )
    for i in range(0, len(frames), WIDTH):
        block = result[i : i + WIDTH]
        if scratch is None:
            magnitude = abs(fft.rfft(frames * window, norm="ortho"))
        else:
            magnitude = scratch[: len(block)]
            for j in range(0, len(block), slab):
                end = min(j + slab, len(block))
                np.abs(
                    fft.rfft(frames[i + j : i + end] * window, norm="ortho"),
                    out=magnitude[j:end],
                )
        # Some bundled BLAS builds set floating-point flags even on finite
        # inputs. Check the actual projected values before sending features.
        with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
            np.matmul(magnitude, _filters(), out=block)
            block *= 1000
            np.log1p(block, out=block)
    if not np.isfinite(result).all() or (result < 0).any():
        raise ValueError("Invalid mel features")
    return result


def predict(session, spect):
    # Discard six frames at each edge. Back up for the final chunk so it
    # sees complete context, and keep earlier logits in the overlap.
    out = np.empty((2, len(spect)), dtype="f")
    for i in range(0, len(spect), STEP):
        start = min(i, max(0, len(spect) - STEP))
        base = max(0, start - BORDER)
        block = spect[base : start + STEP + BORDER]
        shift = max(0, BORDER - start)
        chunk = np.zeros((1, WIDTH, 128), dtype="f")
        chunk[0, shift : shift + len(block)] = block
        logits = np.asarray(session.run(["beat", "downbeat"], {"logmel": chunk}))
        if logits.shape != (2, 1, WIDTH) or not np.isfinite(logits).all():
            raise ValueError("Malformed beat model output")
        left = BORDER + i - start
        count = min(STEP, len(spect) - i)
        out[:, i : i + count] = logits[:, 0, left : left + count]
    return out


def _peaks(values):
    from scipy import ndimage

    high = ndimage.maximum_filter1d(values, 7)
    indices = np.flatnonzero((values > 0) & (values == high))
    if not len(indices):
        return np.array([], dtype=float)
    # Every run is consecutive. Its mean is exactly the midpoint, even
    # for even-length plateaus between two 50 Hz frames.
    cuts = np.flatnonzero(np.diff(indices) > 1)
    if len(cuts) == len(indices) - 1:
        return indices / 50
    starts = np.r_[indices[0], indices[cuts + 1]]
    ends = np.r_[indices[cuts], indices[-1]]
    return (starts + ends) / 100


def _tempo(beats):
    """Average repeated intervals without moving markers or choosing a meter."""
    if len(beats) < 4:
        return None
    gaps = np.diff(beats)
    period = float(np.median(gaps))
    if not 60 / 400 <= period <= 60 / 20:
        return None
    # The 50 Hz frame grid can alternate between adjacent gap lengths.
    # Preserve the median on short, sparse or unstable passages.
    close = gaps[np.abs(gaps / period - 1) < 0.15]
    if len(close) >= 8 and len(close) * 2 >= len(gaps):
        average = float(np.mean(close))
        if 60 / 400 <= average <= 60 / 20:
            period = average
    return round(60 / period, 2)


def steady_tempo(beats, bpm):
    """Refine an existing ensemble rate only on a sustained, phase-locked pulse."""
    # Bound the pair table even for malformed or extremely dense detections.
    if not bpm or not 12 <= len(beats) <= 400 or beats[-1] - beats[0] < 5:
        return bpm
    times = np.asarray(beats, dtype=float)
    cycles = times * bpm / 60
    phase = np.angle(np.mean(np.exp(2j * np.pi * cycles))) / (2 * np.pi)
    ticks = np.rint(cycles - phase)
    aligned = abs(cycles - phase - ticks) < 0.2
    # Estimate the period across at least four beat intervals. Skipped ticks
    # are gaps, not slower beats. The 20 ms output lattice can bias short gaps.
    i, j = np.triu_indices(len(times), 1)
    keep = aligned[i] & aligned[j] & (ticks[j] - ticks[i] >= 4)
    if keep.sum() < 20:
        return bpm
    i, j = i[keep], j[keep]
    period = np.median((times[j] - times[i]) / (ticks[j] - ticks[i]))
    offsets = times - ticks * period
    inliers = abs(offsets - np.median(offsets[aligned])) < 0.040
    refined = round(float(60 / period), 2)
    if (
        inliers.mean() < 0.9
        or abs(refined / bpm - 1) > 0.01
        or not 20 <= refined <= 400
    ):
        return bpm
    return refined


def _markers(logits, duration):
    beats, downs = map(_peaks, logits)
    beats = beats[beats < duration]
    # Require local beat evidence before promoting a downbeat.
    aligned = set()
    for t in downs:
        pos = np.searchsorted(beats, t)
        neighbors = beats[max(0, pos - 1) : pos + 1]
        if len(neighbors):
            nearest = min(neighbors, key=lambda v: abs(v - t))
            if abs(nearest - t) <= 0.12:
                aligned.add(float(nearest))
    return beats, sorted(aligned)


def _result(beats, downs):
    return {"bpm": _tempo(beats), "beats": beats.tolist(), "downbeats": list(downs)}


def analyze(session, samples, rate):
    logits = predict(session, logmel(samples, rate))
    return _result(*_markers(logits, len(samples) / rate))


def _bar_support(logits, ticks, beat_strength):
    """Use a recurring accent only when it has several strong observations."""

    def vote(k):
        down = ticks[:, None] % k == np.arange(k)
        votes = np.clip(logits, -2.0, 5.0)[:, None] * down
        support = votes.sum(axis=0) / np.sqrt(np.maximum(1, down.sum(axis=0)))
        return support.max(), k, int(support.argmax())

    _, k, pos = max(vote(k) for k in (2, 3, 4, 6))
    common = ticks % k == pos
    if np.count_nonzero(logits[common] > 3) >= 3 and np.mean(logits[common]) > 4:
        return logits > np.where(common, -1.0, 2.0)
    return logits > np.clip(4 - np.median(beat_strength), -1.5, 1.5)


def _clock_fit(times, strength, duration):
    """Rank trial periods by aligned peak weight versus expected beat count."""
    from scipy.special import expit

    weights = expit(strength - 2.5)
    freqs = np.arange(45, 241, 0.5)
    cycles = times[:, None] * freqs / 60
    angles = cycles * (2 * np.pi)
    real = (weights[:, None] * np.cos(angles)).sum(axis=0)
    imag = (weights[:, None] * np.sin(angles)).sum(axis=0)
    phase = (real + 1j * imag) / weights.sum()
    delta = cycles - np.angle(phase) / (2 * np.pi)
    ticks = np.rint(delta)
    residual = np.abs(delta - ticks)
    error = residual * 60 / freqs
    credit = np.clip((0.28 - residual) / 0.15, 0, 1) * np.exp(
        -0.5 * (error / 0.06) ** 2
    )
    aligned = (weights[:, None] * credit).sum(axis=0)
    fit = 2 * aligned / (freqs * duration / 60 + weights.sum())
    best = fit.argmax()
    if abs(phase[best]) < 0.35 or fit[best] < 0.30:
        return None
    keep = ((residual[:, best] < 0.2) & (error[:, best] < 0.09)) | (strength > 4)
    return keep, ticks[:, best].astype(int)


def _paired_markers(small, full, duration):
    """Keep observed peak times. A fitted grid never creates or shifts markers."""
    from scipy import ndimage

    logits = 0.6 * small.astype(float) + 0.4 * full.astype(float)
    base = _markers(logits, duration)
    orig = base[0]
    if len(orig) < 7:
        return base
    peaks = _peaks(logits[0] + 1)
    peaks = peaks[peaks < duration]
    indices = np.rint(peaks * 50).astype(int)
    strength = logits[0, indices]
    fit = _clock_fit(peaks, strength, duration)
    if fit is None:
        return base
    keep, ticks = fit
    # Strong and regular merged peaks need no thinning or recovery.
    bpm = _tempo(orig)
    if (
        bpm
        and len(orig) >= 10
        and np.mean(abs(np.diff(orig) * bpm / 60 - 1) < 0.15) >= 0.9
        and np.median(logits[0, np.rint(orig * 50).astype(int)]) > 4
    ):
        keep = strength > 0
    # A weak candidate needs an independent positive maximum within 60 ms.
    support = np.zeros_like(logits, dtype=bool)
    for model in (small, full):
        for i in range(2):
            support[i, np.rint(_peaks(model[i]) * 50).astype(int)] = True
    support = ndimage.maximum_filter1d(support, 7, axis=1)
    keep &= support[0, indices]
    beats = peaks[keep]
    if len(beats) < 6:
        return base
    bar = ndimage.maximum_filter1d(logits[1], 7)[indices[keep]]
    marked = _bar_support(bar, ticks[keep], strength[keep])
    return beats, beats[marked & support[1, indices[keep]]].tolist()


def ensemble(open_session, samples, rate):
    """One front end and sequential sessions. Either failure rejects the pair."""
    spect = logmel(samples, rate)
    small = predict(open_session("small"), spect)
    full = predict(open_session("full"), spect)
    return _result(*_paired_markers(small, full, len(samples) / rate))


def decode(raw, frames, duration, paired):
    """Only the fixed number of finite float32 frames can enter the decoder."""
    logits = np.frombuffer(raw, dtype="<f4").reshape(2 if paired else 1, 2, frames)
    if not np.isfinite(logits).all() or np.max(np.abs(logits)) > 1e4:
        raise ValueError("Invalid beat model logits")
    markers = (
        _paired_markers(*logits, duration) if paired else _markers(logits[0], duration)
    )
    return _result(*markers)
