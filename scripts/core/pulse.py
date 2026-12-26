"""Recover metrical choices from sparse but coherent autocorrelation peaks."""

import numpy as np


def alternatives(windows, bpms):
    """Only offer two listening choices. Never promote a weak pulse to a grid."""
    if not windows:
        return ()
    scores = np.mean(windows, axis=0)
    best = int(scores.argmax())
    peak = scores[best]
    pulse = float(bpms[best])
    if peak < (0.22 if len(windows) == 1 else 0.17) or peak < 3 * np.median(scores):
        return ()
    ratio = bpms / pulse
    related = np.min(np.abs(ratio[:, None] / [0.5, 1, 2] - 1), axis=1) <= 0.03
    if scores[~related].max() >= 0.85 * peak:
        return ()
    # Do not explain a change of tempo as low-confidence evidence.
    if any(not related[w.argmax()] for w in windows):
        return ()
    options = []
    for scale in (0.5, 2):
        target = pulse * scale
        if bpms[0] <= target <= bpms[-1]:
            near = np.abs(bpms / target - 1) <= 0.015
            support = scores[near].max()
            if support >= 0.6 * peak:
                options.append((support, target))
    if not options:
        return ()
    return pulse, round(max(options)[1], 2)


def _novelty(audio, rate):
    """Equal votes for prominent changes in a log-compressed spectrum."""
    from scipy import fft, signal

    if (
        not np.isfinite(audio).all()
        or len(audio) < rate * 5
        or np.max(np.abs(audio)) < 1e-5
    ):
        return None
    # Low-pass before decimation. Average magnitudes to preserve polarity.
    stride = max(1, rate // 11025)
    hop = round(rate * 0.01 / stride)
    width = 4 * hop
    data = signal.resample_poly(audio, 1, stride, axis=0)
    frames = np.lib.stride_tricks.sliding_window_view(data, width, axis=0)[::hop]
    spectrum = np.abs(fft.rfft(frames * np.hanning(width).astype("f"))).mean(axis=1)[
        :, 2:
    ]
    norm = np.log1p(100 * (spectrum / max(1e-7, spectrum.max())))
    change = np.maximum(norm[2:] - norm[:-2], 0)
    flux = change.mean(axis=1)
    if flux.max() < 0.005:
        return None
    deviation = np.std(flux)
    peaks = signal.find_peaks(flux, distance=7, prominence=deviation * 0.8)[0]
    keep = peaks[flux[peaks] > np.median(flux) + deviation * 0.35]
    if len(keep) < 12:
        return None
    # Each bin covers roughly 25 Hz after decimation, excluding DC and
    # the next bin. Keep three broad envelopes from the same transform.
    bands = np.stack([part.mean(axis=1) for part in np.split(change, [12, 50], axis=1)])
    dt = hop * stride / rate
    return [(i * dt, 1.0) for i in keep], bands, dt


def flux_pairs(path, info, anchors, score, bpms, *, drums=False):
    """Advisory-only dense spectral evidence from the same bounded passages."""
    from studio import audio_io

    duration = info.duration
    width = min(duration, 16)
    if width < (12 if drums else 8) or info.samplerate > 96000:
        return ()
    count = min(3, int(duration // width))
    windows = []
    passages = []
    bands = []
    with audio_io.reader(path) as reader:
        if reader.samplerate != info.samplerate or reader.channels not in (1, 2):
            return ()
        for i in range(count):
            start = (i + 0.5) * duration / count - width / 2
            reader.seek(round(start * info.samplerate))
            audio = reader.read(
                round(width * info.samplerate), dtype="float32", always_2d=True
            )
            novelty = _novelty(audio, info.samplerate)
            if novelty is None:
                continue
            hits, envelopes, dt = novelty
            if not drums:
                local = score(hits)
                if local is None:
                    continue
                windows.append(local)
            passages.append(hits)
            bands.append((envelopes, dt))
    if drums:
        if len(bands) != count:
            return ()
        return _drum_pairs(passages, bands, anchors, bpms)
    if not windows:
        return ()
    return _peaks(windows, anchors, bpms, passages, bands) or _comb(
        windows, anchors, bpms, passages, bands
    )


def _peaks(windows, anchors, bpms, passages, bands):
    avg = np.mean(windows, axis=0)
    peak = avg.max()
    if peak < 0.20 or peak < 1.4 * np.median(avg):
        return ()
    pulse = float(bpms[avg.argmax()])
    related = np.min(np.abs((bpms / pulse)[:, None] / [0.5, 1, 2] - 1), axis=1) <= 0.03

    if avg[~related].max() >= 0.9 * peak:
        return ()
    if any(not related[w.argmax()] for w in windows):
        return ()
    if any(w.max() >= 0.22 and not related[w.argmax()] for w in anchors):
        return ()
    target = pulse / 2 if pulse >= 100 else pulse * 2
    if avg[np.abs(bpms / target - 1) <= 0.02].max() < 0.50 * peak:
        return ()
    # Either the isolated peaks line up on their own or all three bands
    # must corroborate the same metrical family in every usable window.
    if (
        peak >= 0.25
        and peak >= 1.75 * np.median(avg)
        and all(_consistent(np.array(h)[:, 0], pulse) for h in passages)
    ):
        return pulse, round(target, 2)
    if competing(passages, pulse) or not all(
        _band_agreement(x, dt, pulse) for x, dt in bands
    ):
        return ()
    return pulse, round(target, 2)


def _consistent(times, pulse):
    cycles = times[:, None] * pulse / 60
    if np.max(np.abs(np.exp(2j * np.pi * cycles * [0.5, 1, 2, 4]).mean(axis=0))) < 0.4:
        return False
    spectrum = _phase_spectrum(times)
    rates = np.arange(100, 401) * 0.5
    ratios = rates[:, None] / pulse / [0.25, 1 / 3, 0.5, 1, 2, 3, 4]
    rivals = np.min(np.abs(ratios - 1), axis=1) > 0.04
    return not np.any(spectrum[rivals] > 0.24)


def _phase_spectrum(times):
    # 100 samples/s and a padded 12000-point FFT give 0.5 BPM spacing.
    # Retain 50–200 BPM, normalized by the number of events.
    bins = np.bincount(np.rint(times * 100).astype(int))
    return np.abs(np.fft.rfft(bins, n=12000))[100:401] / len(times)


def _clock(times, bpm):
    cycles = times * bpm / 60
    phase = np.angle(np.exp(2j * np.pi * cycles).sum()) / (2 * np.pi)
    delta = cycles - phase
    ticks = np.rint(delta)
    keep = np.abs(delta - ticks) < 0.06
    coverage = len(np.unique(ticks[keep])) / (cycles.max() + 1)
    return keep, coverage


def competing(passages, pulse):
    """Veto a suggestion when another clock explains most off-pulse hits."""
    for hits in passages:
        if len(hits) < 20:
            continue
        times = np.array(hits)[:, 0]
        times = times - times.min()
        if times.max() < 8:
            continue
        main, coverage = _clock(times, pulse)
        if coverage < 0.75 or (~main).sum() < 7:
            continue
        # Search only the residual train, so the dominant beat cannot
        # mask a slower independent pulse. Require coverage on all hits.
        spec = _phase_spectrum(times[~main])
        for j in np.argsort(-spec)[:8]:
            if spec[j] < 0.65:
                break
            other = 50 + j * 0.5
            if (
                min(
                    abs(other / pulse / scale - 1)
                    for scale in (0.25, 1 / 3, 0.5, 1, 2, 3, 4)
                )
                < 0.05
            ):
                continue
            mask, second = _clock(times, other)
            if second >= 0.70 and mask[~main].mean() >= 0.7:
                return True
    return False


def _modulation(bands, dt):
    from scipy import fft, ndimage

    # Clip each band independently, then compare normalized Fourier
    # amplitudes at a common tempo. Resist one-off high-energy accents.
    env = np.maximum(0, bands - ndimage.uniform_filter1d(bands, size=51))
    env = np.minimum(env, np.quantile(env, 0.96, axis=1, keepdims=True))
    env /= np.maximum(1e-8, env.sum(axis=1, keepdims=True))
    return np.abs(fft.rfft(env, n=round(120 / dt), axis=1))[:, :1601]


def _band_agreement(bands, dt, pulse):
    amplitudes = _modulation(bands, dt)[:, 100:]
    support = amplitudes.mean(axis=0)
    top = support.argmax()
    if support[top] < 0.35 or np.min(amplitudes[:, top]) < 0.20:
        return False
    rate = (top + 100) * 0.5
    return min(abs(rate / pulse / scale - 1) for scale in (0.5, 1, 2, 4)) <= 0.02


def _comb(windows, anchors, bpms, passages, bands):
    """Check recurring subdivisions when isolated attack evidence is inconclusive."""
    from scipy.ndimage import maximum_filter1d

    corr = np.mean(windows, axis=0)
    peak = corr.max()
    if peak < 0.14 or peak < 1.25 * np.median(corr):
        return ()
    # The same normalized envelopes are pooled over bands and windows.
    # Weight onset correlation by energy at the first four harmonics.
    spectrum = np.mean([_modulation(x, dt) for x, dt in bands], axis=(0, 1))
    local = maximum_filter1d(spectrum, size=5)
    return _octaves(
        windows, anchors, bpms, passages, corr, spectrum, local
    ) or _divisions(windows, anchors, bpms, passages, corr, spectrum, local)


def _octaves(windows, anchors, bpms, passages, corr, spectrum, local):
    peak = corr.max()
    harmonics = np.interp(bpms[:, None] * [2, 4, 6, 8], np.arange(len(local)), local)
    scores = corr * np.linalg.norm(harmonics, axis=1)
    best = int(scores.argmax())
    pulse = float(bpms[best])
    related = np.min(np.abs((bpms / pulse)[:, None] / [0.5, 1, 2] - 1), axis=1) <= 0.03
    if not related[corr.argmax()] or scores[~related].max() >= 0.85 * scores[best]:
        return ()
    # Do not resolve competing triplet readings on the strength of a
    # third harmonic alone. Reject disagreement across passages or anchors.
    if corr[~related].max() >= 0.92 * peak:
        return ()
    if any(not related[w.argmax()] for w in windows):
        return ()
    if any(a.max() >= 0.22 and not related[a.argmax()] for a in anchors):
        return ()
    if max(harmonics[best, [0, 1, 3]]) < max(0.30, 0.85 * spectrum[100:].max()):
        return ()
    # Check phase in both halves. A tempo ramp can produce a local peak.
    harmonic = [1, 2, 4][np.argmax(harmonics[best, [0, 1, 3]])]
    if not _stable_phase(passages, pulse * harmonic):
        return ()
    if competing(passages, pulse):
        return ()
    alt = pulse * 2 if pulse < 100 else pulse / 2
    if corr[np.abs(bpms / alt - 1) < 0.02].max() < 0.50 * peak:
        return ()
    return pulse, round(alt, 2)


def _stable_phase(passages, rate):
    for hits in passages:
        times = np.array(hits)[:, 0]
        # Require concentration across the whole train, accounting for
        # event count. The Rayleigh statistic is used as a heuristic.
        phase = np.exp(2j * np.pi * times * rate / 60)
        if len(times) * abs(phase.mean()) ** 2 < 9.21:
            return False
        pivot = (times.max() + times.min()) / 2
        sides = (phase[times < pivot], phase[times >= pivot])
        if min(map(len, sides)) < 6:
            return False
        left, right = (part.mean() for part in sides)
        if (
            min(abs(left), abs(right)) < 0.35
            or abs(np.angle(left * right.conjugate())) > np.pi / 3
        ):
            return False
    return True


def _divisions(windows, anchors, bpms, passages, corr, spectrum, local):
    """Offer two readings of a common subdivision. Never choose the meter."""
    top = 100 + int(spectrum[100:].argmax())
    rate = top * 0.5
    if spectrum[top] < 0.30 or not 200 < rate <= 400:
        return ()
    # Two, three and four subdivisions fit at these speeds. Require the
    # accents unique to one of the competing groupings to stand apart.
    # Above 400 the two-way grouping is out of range and longer cycles
    # can masquerade as triplets. Do not guess from the subdivision alone.
    binary = max(local[round(top / 4)], local[round(3 * top / 4)])
    ternary = max(local[round(top / 3)], local[round(2 * top / 3)])
    if max(binary, ternary) < max(0.15, 1.5 * min(binary, ternary)):
        return ()
    pair = (rate / 2, rate / (3 if ternary > binary else 4))
    bins = np.arange(100, len(local))
    residual = np.ones(len(bins), dtype=bool)
    for tempo in pair:
        if corr[abs(bpms / tempo - 1) < 0.015].max() < 0.70 * corr.max():
            return ()
        # A substantial peak outside either harmonic series suggests an
        # independent clock. Allow one Fourier lobe around each multiple.
        residual &= abs(bins - np.rint(bins / (2 * tempo)) * (2 * tempo)) > max(
            10, 0.02 * top
        )
    if np.any(local[100:][residual] > 0.5 * local[top]):
        return ()
    related = np.minimum(abs(bpms / pair[0] - 1), abs(bpms / pair[1] - 1)) < 0.03
    if any(not related[w.argmax()] for w in windows):
        return ()
    if any(a.max() >= 0.22 and not related[a.argmax()] for a in anchors):
        return ()
    if not _stable_phase(passages, rate) or any(competing(passages, v) for v in pair):
        return ()

    # Order for audition using the same four-harmonic energy as the comb.
    # Both readings remain ambiguous regardless of their relative strengths.
    def energy(bpm):
        return sum(local[round(2 * bpm * k)] ** 2 for k in (1, 2, 3, 4))

    first, second = sorted(pair, key=energy, reverse=True)
    return round(first, 2), round(second, 2)


def metrical_choice(windows, passages, bpms, pulse):
    """Keep a weak singleton open if subdivisions explain the phase better."""
    single = (pulse,)
    if not windows or not passages:
        return single
    corr = np.mean(windows, axis=0)
    if corr.max() >= 0.40:
        return single
    # Lag correlation alone also supports multiples of a regular click.
    # Look for a split in the attack phases on the proposed beat first.
    for hits in passages:
        if len(hits) < 7:
            return single
        t, w = np.asarray(hits).T
        level = np.clip(w, 0, 1)
        phase = np.exp(2j * np.pi * t * pulse / 60)
        beat = abs(phase @ level)
        subdivision = abs((phase**2) @ level)
        if subdivision <= max(0.70 * level.sum(), 1.25 * beat):
            return single
    # Only expose a metrical alternative with its own recurrence peak.
    other = pulse * 2 if pulse < 100 else pulse / 2
    near = abs(bpms / other - 1) <= 0.015
    if not near.any() or corr[near].max() < 0.6 * corr.max():
        return single
    return pulse, round(other, 2)


def _drum_pairs(passages, bands, anchors, bpms):
    """Require one dense subdivision and its two adjacent accent harmonics."""
    pulses = []
    for hits, (envelopes, dt) in zip(passages, bands, strict=True):
        # Nearly identical envelopes can be a single click or two superposed
        # click trains. Require independent timbral evidence.
        if (
            np.min(np.std(envelopes, axis=1)) <= 1e-6
            or np.min(np.corrcoef(envelopes)) > 0.8
        ):
            return ()
        profiles = _modulation(envelopes, dt)
        spectrum = profiles.mean(axis=0)
        top = 100 + int(spectrum[100:].argmax())
        peak = spectrum[top]
        pulse = top / 8  # 0.5 BPM bins, four subdivisions per faster beat
        seconds = dt * envelopes.shape[1]
        if (
            not 100 <= pulse <= 200
            or peak < 0.35
            or len(hits) < 2.25 * pulse * seconds / 60
        ):
            return ()
        maxima = 100 + profiles[:, 100:].argmax(axis=1)
        if np.any(abs(maxima / top - 1) > 0.02):
            return ()
        # Require both sidebands within one Fourier lobe. A 4:3 clash
        # can supply a third harmonic without a matching fifth.
        freq = np.arange(len(spectrum)) / 2
        for multiple in (3, 5):
            near = abs(freq - pulse * multiple) <= 60 / seconds
            if spectrum[near].max(initial=0) < max(0.15, 0.30 * peak):
                return ()
        residual = abs(freq - pulse * np.rint(freq / pulse))
        off = (freq >= 50) & (residual > np.maximum(10, 0.03 * freq))
        if spectrum[off].max() > 0.55 * peak or not _stable_phase([hits], 4 * pulse):
            return ()
        pulses.append(pulse)
    bpm = float(np.median(pulses))
    if max(pulses) / min(pulses) > 1.02 or competing(passages, bpm):
        return ()
    for window in anchors:
        if (
            window.max() >= 0.22
            and min(abs(bpms[window.argmax()] / bpm / k - 1) for k in (0.5, 1)) > 0.03
        ):
            return ()
    return round(bpm, 2), round(bpm / 2, 2)
