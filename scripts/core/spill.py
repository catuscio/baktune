"""Detect delayed copies on close mics. Never change or combine source clocks."""

from collections import defaultdict
from functools import lru_cache
from math import log10
from statistics import median
from typing import NamedTuple

import numpy as np
from scipy import fft

from core.onsets import accent_power

DRUMS = {"snare", "kick", "tom"}


@lru_cache(maxsize=24)
def _taper(n):
    window = np.hanning(n)
    window.setflags(write=False)
    return window


def correlate(y, x):
    """Linear correlation for real mono windows with the same zero padding as SciPy."""
    size = len(x) + len(y) - 1
    n = fft.next_fast_len(size, real=True)
    spectrum = fft.rfft(y, n)
    spectrum *= fft.rfft(x[::-1], n)
    return fft.irfft(spectrum, n, overwrite_x=True)[:size]


class _Strike(NamedTuple):
    db: float  # Relative to the accents on this mic, independent of preamp gain.
    tag: str
    frame: int
    role: str


def _contact(stream, sample, rate):
    stream.seek(sample)
    channels = stream.read(round(0.024 * rate), always_2d=True)
    if channels.shape[1] == 1:
        return channels[:, 0]
    return channels[:, np.argmax(np.sum(channels**2, axis=0))]


def explained(target, source, rate, profile=None):
    """Test whether a short filter of the source explains a weaker contact.

    Restrict the filter to about 0.25 ms. A longer fit can reconstruct
    independent strikes at similar pitches. In the absence of a consistent
    local timbre, demand a near copy of the waveform or its leading edge.
    """
    taps = min(20, max(3, round(rate * 0.00025)))
    duration = 0.018 if profile is None else 0.024
    n = min(len(target), len(source), round(rate * duration))
    if n < max(taps + 1, rate * 0.009):
        return False
    y = target[taps - 2 : n - 1]
    energy = y @ y
    if energy <= 1e-15:
        return False
    # This is one column of the full filter. If it alone explains over
    # 99.2% of the power, least squares cannot miss the 99.1% bound below.
    x = source[taps - 2 : n - 1]
    if (x @ y) ** 2 > 0.992 * energy * (x @ x):
        return True
    table = np.ascontiguousarray(
        np.lib.stride_tricks.sliding_window_view(source[:n], taps)
    )
    fit = table @ np.linalg.lstsq(table, y, rcond=None)[0]
    residual = y - fit
    unmodelled = (residual @ residual) / energy
    dy, dr = np.diff(y), np.diff(residual)
    edge = (dr @ dr) / (dy @ dy + 1e-15)
    if profile is None:
        return unmodelled < 0.022 or (unmodelled < 0.18 and edge < 0.035)
    # A recognisable quiet contact left behind after fitting is evidence
    # for two instruments, even if most energy came from the loud one.
    r = np.abs(np.fft.rfft(residual * _taper(len(y)), round(rate * 0.024)))
    if r @ profile > 0.56 * np.linalg.norm(r):
        return unmodelled < 0.009
    return unmodelled < 0.48 or (edge < 0.09 and unmodelled < 0.75)


def _spectrum(stream, sample, rate):
    x = _contact(stream, sample, rate)
    if len(x) < 0.020 * rate:
        return None
    mag = np.abs(np.fft.rfft(x * _taper(len(x)), round(0.024 * rate)))
    norm = np.linalg.norm(mag)
    return mag / norm if norm > 1e-12 else None


def _template(stream, samples, rate, minimum, coherence):
    spectra = []
    for sample in samples:
        spectrum = _spectrum(stream, sample, rate)
        if spectrum is not None:
            spectra.append(spectrum)
    if len(spectra) < minimum:
        return None
    mean = np.mean(spectra, axis=0)
    length = np.linalg.norm(mean)
    return mean / length if length >= coherence else None


def _copy(source, target, rate, profile, role):
    # Compare edge polarity and arrival times locally. The inferred offset
    # affects only this identity test, never the sample in the event.
    window = round(0.014 * rate)
    if min(len(source), len(target)) <= window:
        return False
    a = np.diff(source[: window + 1])
    b = np.diff(target[: window + 1])
    shift = round(0.005 * rate)
    c = correlate(b, a)[window - 1 - shift : window + shift]
    peak = int(np.argmax(abs(c)))
    if abs(c[peak]) < 0.28 * (np.linalg.norm(a) * np.linalg.norm(b) + 1e-15):
        return False
    delay = peak - shift
    x = source[max(0, -delay) :]
    y = target[max(0, delay) :]
    if role in {"hat", "ride"}:
        n = min(len(y), len(x))
        power = np.abs(np.fft.rfft(y[:n])) ** 2
        if power[round(n * 5000 / rate) :].sum() > 0.015 * power.sum():
            # A possible cymbal attack needs the stricter near-copy test.
            return explained(y, x, rate)
    return explained(y, x, rate, profile)


def _direct_source(target, ranked, rate, streams, profile, rejected):
    loudest = ranked[0]
    if (
        target.db > loudest.db - 6
        or (target.role == loudest.role and target.role != "tom")
        or target.frame < loudest.frame - rate * 0.002
        or profile is None
    ):
        return None
    spectrum = _spectrum(streams[target.tag], target.frame, rate)
    if spectrum is None or spectrum @ profile > 0.78:
        return None
    lead = round(0.003 * rate)
    y = _contact(streams[target.tag], max(0, target.frame - lead), rate)
    for other in ranked[:4]:
        if other.db < max(target.db + 6, -12):
            break
        if (other.tag, other.frame) in rejected:
            continue
        if (
            other.role == target.role and target.role != "tom"
        ) or other.frame > target.frame + rate * 0.002:
            continue
        x = _contact(streams[other.tag], max(0, other.frame - lead), rate)
        if _copy(x, y, rate, profile, target.role):
            return other.tag
    return None


def _recurring(pairs, stream, rate, profile):
    """Find repeated leakage with consistent delay, gain and *foreign* timbre."""
    if len(pairs) < 10 or profile is None:
        return
    typical = median(b.db - a.db for a, b in pairs)
    lag = median(b.frame - a.frame for a, b in pairs)
    mad = median(abs(b.frame - a.frame - lag) for a, b in pairs)
    tolerance = min(rate * 0.0025, max(rate * 0.001, 2.5 * mad))
    support = [
        (a, b)
        for a, b in pairs
        if abs(b.frame - a.frame - lag) <= tolerance and abs(b.db - a.db - typical) < 4
    ]
    if len(support) < 10:
        return
    samples = [b.frame for _, b in support[:: max(1, len(support) // 32)]]
    centre = _template(stream, samples, rate, minimum=8, coherence=0.86)
    if centre is None:
        return
    for a, b in support:
        y = _spectrum(stream, b.frame, rate)
        if y is not None and y @ centre > max(0.875, y @ profile + 0.065):
            yield a, b


def estimate(clusters, rate, streams):
    """Map a suspected copy to its source tag. Keep inconclusive observations."""
    by_mic = defaultdict(list)
    for cluster in clusters:
        for t, tag, event in cluster:
            if event.power > 0 and not tag.startswith(("oh", "room", "bottom")):
                by_mic[tag].append((event.power, t))
    levels = {
        tag: accent_power([p for p, _ in strikes])
        for tag, strikes in by_mic.items()
        if len(strikes) >= 12
    }
    if len(levels) < 2:
        return {}
    profiles = {}
    for tag in levels:
        strikes = sorted(by_mic[tag], reverse=True)
        count = min(24, max(5, len(strikes) // 8))
        samples = [t for _, t in strikes[:count]]
        profiles[tag] = _template(
            streams[tag], samples, rate, minimum=5, coherence=0.78
        )

    pairs = defaultdict(list)
    result = {}
    for cluster in clusters:
        ranked = sorted(
            (
                _Strike(10 * log10(event.power / levels[tag]), tag, t, event.instrument)
                for t, tag, event in cluster
                if tag in levels and event.power > 0
            ),
            reverse=True,
        )
        if len(ranked) < 2 or ranked[0].db < -12:
            continue
        anchor = ranked[0]
        for target in ranked[1:]:
            source = _direct_source(
                target, ranked, rate, streams, profiles[target.tag], result
            )
            if source is not None:
                result[target.tag, target.frame] = source
            if (
                anchor.db >= -10
                and anchor.role in DRUMS
                and target.role in DRUMS
                and target.role != anchor.role
                and target.db <= anchor.db - 8
                and target.frame >= anchor.frame - rate * 0.001
            ):
                pairs[anchor.tag, target.tag].append((anchor, target))

    # A repeated musical unison also has a stable delay. Require two
    # independent secondary voices or two toms for this weaker test.
    shared = defaultdict(list)
    for (_, tag), observations in pairs.items():
        for main, witness in _recurring(
            observations, streams[tag], rate, profiles[tag]
        ):
            shared[main].append(witness)
    for main, witnesses in shared.items():
        roles = {w.role for w in witnesses}
        if len(witnesses) >= 2 and (len(roles) > 1 or roles == {"tom"}):
            for w in witnesses:
                result[w.tag, w.frame] = main.tag
    return result
