"""Estimate acoustic events. Keep performance annotations independent."""

from bisect import bisect_left, bisect_right
from itertools import accumulate

import numpy as np
from scipy.fft import rfft
from scipy.ndimage import median_filter
from scipy.signal import find_peaks

from core.onsets import OnsetEvent

DIVISIONS = {4, 8, 12, 16, 24, 32, 48, 64}


def detect(x, rate, bpm, division, style, *, instrument=None):
    if not 30 <= bpm <= 300 or division not in DIVISIONS:
        raise ValueError("Check tempo and subdivisions per bar")
    return detect_interval(x, rate, 240 / bpm / division, style, instrument=instrument)


def detect_interval(x, rate, interval, style, *, instrument=None):
    """Use the local interval in seconds, including non-quarter-note meters."""
    centers, points = attack_candidates(
        x,
        rate,
        interval,
        style,
        recover_pick=style == "picked" and instrument == "guitar",
    )
    if not points:
        return []
    if style in {"finger", "bass"}:
        from core.bass_overlap import select_bass

        return select_bass(x, rate, centers, points)
    # Bass and guitar share "picked". Never apply guitar matching to a bass pick.
    if style in {"strum", "arpeggio"} or (style == "picked" and instrument == "guitar"):
        from core.guitar_attack import hybrid

        return hybrid(x, rate, interval, style, points)
    return points


def attack_candidates(x, rate, interval, style, *, recover_pick=False):
    """Pair each accepted spectral center with its waveform landmark."""
    hop = round(rate * 0.002)
    sustained = style in {"finger", "slide", "legato", "bass"}
    size = hop * (24 if sustained else 10)
    lag = 6 if sustained else 3
    if len(x) < size + (lag + 1) * hop:
        return [], []
    # Identical channels differ from mono by fixed factors that cancel
    # during feature normalization. Never average distinct mic signals.
    if x.shape[1] == 2 and np.array_equal(x[:, 0], x[:, 1]):
        x = x[:, :1]
    # Each channel's samples must be unit-stride before overlapping frames.
    windows = np.lib.stride_tricks.sliding_window_view(
        np.asfortranarray(x, dtype=np.float32), size, axis=0
    )[::hop]
    band = np.fft.rfftfreq(size, 1 / rate)
    mask = slice(band.searchsorted(50), band.searchsorted(9000, side="right"))
    body = slice(None, band.searchsorted(1300, side="right"))
    high = slice(band.searchsorted(2300), None)
    # Bound memory even with high-rate stereo prints.
    taper = np.hanning(size).astype(np.float32)
    # Only the lagged overlap crosses chunk boundaries. Keep no full-song
    # spectrogram and cap the transient FFT buffer at high sample rates.
    chunk = min(256, max(1, 512_000 // (size * x.shape[1])))
    flux = np.empty(len(windows) - lag, dtype=np.float64)
    level = np.empty_like(flux)
    contact = np.empty_like(flux)
    for start in range(0, len(flux), chunk):
        frames = windows[start : start + chunk + lag]
        # Squared magnitude goes directly into the two energy accumulators.
        # Only flux needs the fourth root, and only inside its pass band.
        fft = rfft(frames * taper, axis=-1)
        # Square components in the disposable FFT and retain only real energy.
        parts = fft.view(fft.real.dtype)
        np.square(parts, out=parts)
        energy = fft.real + fft.imag
        del parts, fft
        power = np.sqrt(energy[:, :, mask])
        np.sqrt(power, out=power)
        power = power[:, 0] if x.shape[1] == 1 else power.sum(axis=1)
        delta = power[lag:] - power[:-lag]
        np.maximum(delta, 0, out=delta)
        flux[start : start + chunk] = delta.sum(axis=1)
        del power, delta
        # The level and pick bands are polarity independent. Normalize
        # separately so a soft finger contact cannot swamp a strong note.
        for dest, bins in ((level, body), (contact, high)):
            magnitude = np.sqrt(np.sum(energy[:, :, bins], axis=(1, 2)))
            dest[start : start + chunk] = np.maximum(
                magnitude[lag:] - magnitude[:-lag], 0
            )
        del energy
    if not flux.max():
        return [], []

    def norm(values):
        return values / max(1e-12, values.max())

    pluck = style in {"slap", "picked", "arpeggio"}
    flux = (
        norm(flux)
        + (1.3 if sustained else 0.55) * norm(level)
        + (0.65 if pluck else 0.22) * norm(contact)
    )
    local = median_filter(flux, size=101, mode="nearest")
    distance = interval * (0.68 if style == "strum" else 0.43)
    peaks, _ = find_peaks(
        flux,
        prominence=np.maximum(
            local * (3 if sustained else 1.8),
            flux.max() * (0.13 if sustained else 0.09),
        ),
        distance=max(1, min(0.09, distance) * rate / hop),
    )
    centers = []
    found = []
    for p in peaks:
        center = int((p + lag // 2) * hop + size // 2)
        sample = _attack(x, rate, center, sustained, style)
        if sample is None and recover_pick and style == "picked":
            from core.guitar_attack import pick_contact

            if pick_contact(x, rate, center):
                # Use the later of the two hops bracketing the flux midpoint.
                sample = center + hop
        if sample is not None and (not found or sample > found[-1]):
            centers.append(center)
            found.append(sample)
    return centers, found


def _pitched_rise(before, after, rate):
    """Positive harmonic flux at multiples of the new autocorrelation period,
    and change in normalized periodicity. Only score near candidate attacks.
    """
    length = min(len(before), len(after))
    if length < rate * 0.025:
        return 0.0, 0.0
    pair = np.stack((before[-length:], after[:length]), dtype=np.float64)
    pair -= pair.mean(axis=1, keepdims=True)
    n = 2 * length
    ac = np.fft.irfft(abs(np.fft.rfft(pair, n=n)) ** 2)
    ac /= np.maximum(ac[:, :1], 1e-12)
    offset = round(rate / 500)
    peaks = (
        find_peaks(ac[1, offset : min(length * 2 // 3, round(rate / 28))])[0] + offset
    )
    if not len(peaks):
        return 0.0, 0.0
    lag = peaks[ac[1, peaks].argmax()]
    if ac[1, lag] < 0.25:
        return 0.0, 0.0
    bins = np.rint(n / lag * np.arange(1, 7)).astype(int)
    spec = abs(np.fft.rfft(pair * np.hanning(length), n=n))[:, bins]
    return np.maximum(spec[1] - spec[0], 0).sum() / max(1e-12, spec[1].sum()), max(
        0.0, ac[1, lag] - ac[0, lag]
    )


def _attack(x, rate, center, sustained, style):
    """Verify a level or contact rise. Pitch motion alone is insufficient."""
    step = round(rate * 0.001)
    radius = 32 if sustained else 13
    start = max(center - radius * step, 0)
    window = np.asarray(x[start : center + radius * step], dtype=np.float64)
    channel = np.argmax(np.sum(window**2, axis=0))
    y = window[:, channel]
    mid = center - start
    prior = y[: max(1, mid - radius * step // 2)]
    current = y[max(0, mid - radius * step // 2) :]
    peak = np.max(abs(current))
    floor = np.max(abs(prior))
    if not peak:
        return None
    rise = (peak - floor) / peak

    def edge(z):
        return np.max(abs(np.diff(z)), initial=0.0)

    strike = edge(current) > 2.4 * max(edge(prior), 1e-10)
    minimum = 0.19 if style == "slide" else 0.12
    # Only compute pitch when it can change the decision.
    if sustained and 0.06 <= rise < minimum:
        span = round(rate * 0.064)
        harmonic, periodicity = _pitched_rise(
            x[max(0, center - span) : center, channel],
            x[center : center + span, channel],
            rate,
        )
        minimum = max(0.06, minimum - 0.06 * harmonic - 0.03 * periodicity)
    # A hard release produces broadband flux too, but no new body.
    if rise < minimum:
        if not strike:
            return None
        transient = int(np.argmax(abs(np.diff(current)))) + 1
        if np.mean(current[transient:] ** 2) < 1.12 * np.mean(current[:transient] ** 2):
            return None
        return int(start + mid - radius * step // 2 + transient)
    # Backtrack to the first excursion above the preceding tail.
    hits = np.flatnonzero(abs(y) > floor + 0.02 * (peak - floor))
    if len(hits):
        onset = hits[0]
        if sustained and edge(current) < 10 * max(edge(prior), 1e-10):
            # A slow rise can initially cancel the decaying previous note.
            # Look for its slope change, bounded to the immediate lead-in.
            threshold = max(1.3 * edge(prior), 0.025 * edge(current))
            early = np.flatnonzero(abs(np.diff(y[: onset + 1])) > threshold)
            if len(early):
                onset = max(early[0], onset - 8 * step)
        return int(start + onset)
    return center


def string_event(sample, tag, style, strength, flags, attack_ms):
    """Heuristic reliability for proposal selection, not calibrated probability.

    A peak reached late in the 5 ms envelope leaves the perceived onset
    uncertain. Preserve quiet attacks, ornaments and competing grid matches.
    """
    ornament = style in {"slide", "legato"}
    weak = strength < 0.16
    slow = attack_ms is None or attack_ms > 30
    confidence = min(0.96, 0.72 + 0.5 * strength)
    if weak or ornament or flags or slow:
        confidence = min(0.68, confidence)
    return OnsetEvent(
        sample=sample,
        instrument=tag.removesuffix("1"),
        strength=strength,
        confidence=round(confidence, 3),
        uncertainty_ms=round(
            max(2.5, (attack_ms if attack_ms is not None else 40) / 2), 1
        ),
        sources=(tag,),
        articulation=style
        if ornament
        else "weak"
        if weak
        else "slow"
        if slow
        else None,
        protected=True,
        editable=confidence >= 0.8,
    )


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


def rms_blocks(x, rate):
    """Five-millisecond level envelope without summing opposite polarities."""
    step = round(rate * 0.005)
    frames = x[: len(x) // step * step].reshape(-1, step, x.shape[1])
    # Bound the squared PCM temporary, keeping each reduction unchanged.
    width = max(1, 131_072 // (step * x.shape[1]))
    if len(frames) <= width:
        return np.sqrt(np.mean(frames**2, axis=(1, 2)))
    return np.concatenate(
        [
            np.sqrt(np.mean(frames[i : i + width] ** 2, axis=(1, 2)))
            for i in range(0, len(frames), width)
        ]
    )


def landmarks(x, rate, markers, refs, tolerance):
    """Measure reference deltas only for unambiguous one-to-one pairs."""
    return envelope_landmarks(
        rms_blocks(x, rate), len(x), rate, markers, refs, [tolerance] * len(markers)
    )


def envelope_landmarks(rms, frames, rate, markers, refs, tolerances):
    """Match each reference at most once, even across a tempo change.

    Markers, reference positions and each marker's tolerance are in samples.
    Count competing matches with range increments instead of the Cartesian
    product of two entire performances.
    """
    step = round(rate * 0.005)
    refs = sorted(refs)
    windows = []
    counts = [0] * (len(refs) + 1)
    for t, radius in zip(markers, tolerances, strict=True):
        lo = bisect_left(refs, t - int(radius))
        hi = bisect_right(refs, t + int(radius))
        windows.append((lo, hi))
        counts[lo] += 1
        counts[hi] -= 1
    competing = list(accumulate(counts))
    rows = []
    for i, t in enumerate(markers):
        stop = markers[i + 1] if i + 1 < len(markers) else frames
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
        lo, hi = windows[i]
        ref = refs[lo] if hi - lo == 1 and competing[lo] == 1 else None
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
