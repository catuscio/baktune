"""Locate a renewal of attack energy against its own decaying tail."""

import numpy as np
from scipy import fft, signal


def renewals(x, sr, centers):
    # 1 ms blocks. Stereo energy is measured without any polarity assumption.
    unit = max(1, round(sr * 0.001))
    n = len(x) // unit
    power = np.square(x[: n * unit]).reshape(n, -1).mean(axis=1)
    # Compare a fast forward detector to the previous 6 ms floor.
    padded = np.pad(power, (6, 3))
    fast = np.lib.stride_tricks.sliding_window_view(padded[6:], 3)[:n].mean(axis=1)
    slow = np.lib.stride_tricks.sliding_window_view(padded, 6)[:n].mean(axis=1)
    positions = np.clip(centers[:, None] // unit + np.arange(-8, 5), 0, n - 1)
    rise = fast[positions] - slow[positions]
    idx = positions[np.arange(len(centers)), rise.argmax(axis=1)]
    ratio = np.sqrt((fast[idx] + 1e-12) / (slow[idx] + 1e-12))
    return idx * unit, ratio


def confirms(x, sr, pos):
    """Does a weak renewal exceed the expected decay in both broadband and high-frequency energy?"""
    unit = round(sr * 0.001)
    if pos < 12 * unit or pos + 8 * unit > len(x):
        return False
    clip = x[pos - 12 * unit : pos + 8 * unit]
    # Compare both following 4 ms blocks to the prior 6 ms, adjusted
    # for the tail's local slope. Clamp extrapolation at a 25% power loss.
    older = np.mean(clip[: 6 * unit] ** 2)
    recent = np.mean(clip[6 * unit : 12 * unit] ** 2)
    decay = min(1.0, max(0.75, (recent + 1e-12) / (older + 1e-12)))
    after = clip[12 * unit :].reshape(2, -1)
    weaker = np.min(np.mean(after**2, axis=1))
    if weaker < min(1.8 * recent * decay, 1.4 * (older + recent) / 2) + 1e-12:
        return False
    # A ringing drum head can produce a second envelope peak. Look for
    # broadband attack energy over the full preceding 12 ms too.
    high = np.diff(clip, axis=0) ** 2
    floor = np.mean(high[: 12 * unit - 1])
    if (
        weaker >= 1.8 * recent * decay + 1e-12
        and np.mean(high[12 * unit :]) > 2 * floor + 1e-12
    ):
        return True
    # A second stroke over a loud tail may not double the treble energy.
    # Require independent, sustained rises on BOTH sides of the 4ms boundary
    # in the waveform and its first difference, relative to the whole tail.
    if weaker < 1.4 * (older + recent) / 2 + 1e-12:
        return False
    treble = high[12 * unit - 1 :].reshape(2, -1)
    if np.min(np.mean(treble, axis=1)) < 1.4 * floor + 1e-12:
        return False
    # A few long ringing modes can periodically reinforce one another.
    # Restrict this lower threshold to diffuse tails without a dominant bin.
    prior = clip[: 12 * unit]
    spectrum = np.sum(np.abs(np.fft.rfft(prior, axis=0)) ** 2, axis=1)
    return np.max(spectrum) < 0.2 * np.sum(spectrum)


def shell_edge(x, sr, pos):
    """A pitched re-strike may have less treble than the first snare buzz."""
    unit = round(sr * 0.001)
    if pos < 12 * unit or pos + 8 * unit > len(x):
        return None
    y = x[pos - 12 * unit : pos + 8 * unit]
    before = np.mean(y[: 12 * unit] ** 2)
    after = np.mean(y[12 * unit :] ** 2)
    if after < 2.3 * before + 1e-12:
        return None
    diff = np.diff(y, axis=0)
    if np.mean(diff[12 * unit :] ** 2) < np.mean(diff[: 12 * unit - 1] ** 2) + 1e-12:
        return None
    # Require a distinct resonance. With a repeated stroke the head can
    # crest several milliseconds later than the initial stick contact.
    body = y[12 * unit :]
    band = np.sum(
        abs(np.fft.rfft(body * np.hanning(len(body))[:, None], axis=0)) ** 2, axis=1
    )
    if max(band[1:5]) < 0.3 * band.sum():
        return None
    energies = (y**2).reshape(20, -1).mean(axis=1)
    floor = max(np.mean(energies[:5]), 1e-12)
    for i in range(6, 12):
        if min(energies[i : i + 2]) > 2.0 * floor:
            return pos - (12 - i) * unit
    return pos


def fluctuation(x, sr, pos):
    """Reject a subtle level cycle over a continuous background.

    Require a non-vanishing floor in each of the preceding 4 ms blocks.
    Do not extrapolate this veto to a roll or to a break in the sound.
    """
    unit = round(0.004 * sr)
    if pos < unit * 12 or pos + unit * 2 > len(x):
        return False
    history = (x[pos - 12 * unit : pos] ** 2).reshape(12, -1).mean(axis=1)
    peak = np.mean(x[pos : pos + 2 * unit] ** 2)
    return peak <= 1.25 * np.max(history) and np.min(history) >= 0.25 * np.mean(history)


def head_renewals(x, sr):
    """Find a quiet pitched stroke masked by a louder snare wire tail.

    The 8 ms energy crest is often early enough to see the drum head vibrate
    before the wire responds. Require a sustained 12 ms increase, renewed
    or sustained treble, and a newly dominant resonance near 167–333 Hz.
    These tests use channel power, not the phase-sensitive mono sum.
    """
    unit = round(0.001 * sr)
    n = len(x) // unit
    if n < 36:
        return
    energy = np.mean(x[: n * unit].reshape(n, -1) ** 2, axis=1)

    def mean(width):
        return np.lib.stride_tricks.sliding_window_view(energy, width).mean(axis=1)

    short, medium, long = mean(4), mean(8), mean(12)
    offsets = np.arange(12, n - 16)
    rise = medium[offsets] - medium[offsets - 8]
    ids = offsets[signal.find_peaks(rise, distance=12, height=0)[0]]
    floor = long[ids - 12] + 1e-12
    ids = ids[
        (long[ids] > 2.1 * floor)
        & (np.minimum(short[ids], short[ids + 4]) > 1.65 * floor)
    ]
    taper = np.hanning(12 * unit).astype("f")[:, None]
    for i in ids:
        # Two beating modes can create a local minimum on a decaying hit.
        # Check beyond it before accepting a moderate increase.
        if (
            i >= 20
            and medium[i] < 1.2 * medium[i - 20]
            and long[i] < 3.5 * long[i - 12]
        ):
            continue
        p = i * unit
        prior = x[p - 12 * unit : p]
        after = x[p : p + 16 * unit]
        delta = np.diff(after, axis=0) ** 2
        old = np.mean(np.diff(prior, axis=0) ** 2)
        if (
            np.mean(delta[: 8 * unit]) < 1.12 * old + 1e-12
            and np.mean(delta[8 * unit :]) < 0.88 * old + 1e-12
        ):
            continue
        spectrum = (abs(fft.rfft(after[: 12 * unit] * taper, axis=0)) ** 2).sum(axis=1)
        if max(spectrum[2:5]) < 0.32 * spectrum.sum():
            continue
        previous = (abs(fft.rfft(prior * taper, axis=0)) ** 2).sum(axis=1)
        if spectrum[2:5].sum() > 2.5 * previous[2:5].sum():
            # Include the leading contact before the first full energy block.
            yield int(p - unit), medium[i]


def related_head(x, sr, anchor, point):
    """A quieter contact can shift the main resonance down. Veto a different drum."""
    n = round(0.015 * sr)
    if point + n > len(x):
        return False
    taper = np.hanning(n).astype("f")[:, None]
    both = np.stack((x[anchor : anchor + n], x[point : point + n]))
    power = (abs(fft.rfft(both * taper, n=4 * n, axis=1)) ** 2).sum(axis=2)
    # Fourfold zero padding gives about 16.7 Hz per bin. Compare modes
    # between 100 and 400 Hz, then exclude kick rumble and bright spill.
    before, after = np.argmax(power[:, 6:25], axis=1) + 6
    if after < 9 or not 0.72 * before <= after <= 1.18 * before:
        return False
    total = power.sum(axis=1)
    if (
        min(total) <= 0
        or power[1, 8:22].sum() <= 0.55 * total[1]
        or power[1, :8].sum() >= 0.20 * total[1]
    ):
        return False
    high = power[:, 54:].sum(axis=1) / total
    return high[1] < 0.15 and high[1] <= max(0.06, 4 * high[0])
