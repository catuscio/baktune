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


def _windows(x, taps):
    """Consecutive rows overlap by taps - 1 samples. Last cell is x[-1]."""
    data = np.ascontiguousarray(x)
    rows = np.ndarray(
        (len(data) - taps + 1, taps),
        dtype=data.dtype,
        buffer=data,
        strides=(data.itemsize, data.itemsize),
    )
    rows.setflags(write=False)
    return rows


def _difference(x):
    return x[1:] - x[:-1]


def _norm(x):
    """Euclidean length of one real PCM or spectral vector."""
    x = np.asarray(x)
    if x.dtype != np.float64 or not x.flags.c_contiguous:
        return np.linalg.norm(x)
    return np.sqrt(x @ x)


class Correlator:
    """Reuse a single anchor FFT across comparisons in one cluster."""

    def __init__(self, x):
        self.x = x
        self.norm = _norm(x)
        self.size = None

    def __call__(self, y):
        length = len(self.x) + len(y) - 1
        n = fft.next_fast_len(length, real=True)
        if n != self.size:
            self.kernel = fft.rfft(self.x[::-1], n)
            self.size = n
        spectrum = fft.rfft(y, n)
        spectrum *= self.kernel
        return fft.irfft(spectrum, n, overwrite_x=True)[:length]


def correlate(y, x):
    """Linear correlation for real mono windows with zero padding."""
    return Correlator(x)(y)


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
    table = _windows(source[:n], taps).copy()
    fit = table @ np.linalg.lstsq(table, y, rcond=None)[0]
    residual = y - fit
    unmodelled = (residual @ residual) / energy
    # A recognisable residual tightens the threshold. Skip its FFT only
    # when either answer gives the same decision.
    sure = 0.022 if profile is None else 0.009
    limit = 0.18 if profile is None else 0.75
    if unmodelled < sure:
        return True
    if not unmodelled < limit:
        return False
    if profile is None or unmodelled >= 0.48:
        dy, dr = _difference(y), _difference(residual)
        edge = (dr @ dr) / (dy @ dy + 1e-15)
        if profile is None:
            return edge < 0.035
        if not edge < 0.09:
            return False
    # A recognisable quiet contact left behind after fitting is evidence
    # for two instruments, even if most energy came from the loud one.
    r = np.abs(np.fft.rfft(residual * _taper(len(y)), round(rate * 0.024)))
    return not (r @ profile > 0.56 * _norm(r))


def _spectrum(stream, sample, rate):
    x = _contact(stream, sample, rate)
    if len(x) < 0.020 * rate:
        return None
    mag = np.abs(np.fft.rfft(x * _taper(len(x)), round(0.024 * rate)))
    norm = _norm(mag)
    return mag / norm if norm > 1e-12 else None


def _template(values, minimum, coherence):
    spectra = [v for v in values if v is not None]
    if len(spectra) < minimum:
        return None
    mean = np.mean(spectra, axis=0)
    length = _norm(mean)
    return mean / length if length >= coherence else None


def _copy(source, target, rate, profile, role, kernel=None):
    # Compare edge polarity and arrival times locally. The inferred offset
    # affects only this identity test, never the sample in the event.
    window = round(0.014 * rate)
    if min(len(source), len(target)) <= window:
        return False
    if kernel is None:
        kernel = Correlator(_difference(source[: window + 1]))
    b = _difference(target[: window + 1])
    shift = round(0.005 * rate)
    c = kernel(b)[window - 1 - shift : window + shift]
    peak = int(abs(c).argmax())
    if abs(c[peak]) < 0.28 * (kernel.norm * _norm(b) + 1e-15):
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


def _direct_source(target, ranked, rate, streams, profile, rejected, anchors):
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
        if other not in anchors:
            x = _contact(streams[other.tag], max(0, other.frame - lead), rate)
            anchors[other] = x, Correlator(_difference(x[: round(0.014 * rate) + 1]))
        x, kernel = anchors[other]
        if _copy(x, y, rate, profile, target.role, kernel):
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
    # At most 63 template samples. Reuse them for the per-strike checks.
    cached = {t: _spectrum(stream, t, rate) for t in samples}
    centre = _template((cached[t] for t in samples), minimum=8, coherence=0.86)
    if centre is None:
        return
    for a, b in support:
        y = cached[b.frame] if b.frame in cached else _spectrum(stream, b.frame, rate)
        if y is not None and y @ centre > max(0.875, y @ profile + 0.065):
            yield a, b


def estimate(clusters, rate, streams, *, uncertain=None):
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
            (_spectrum(streams[tag], t, rate) for t in samples),
            minimum=5,
            coherence=0.78,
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
        anchors = {}
        anchor = ranked[0]
        for target in ranked[1:]:
            source = _direct_source(
                target, ranked, rate, streams, profiles[target.tag], result, anchors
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
    for cluster in clusters:
        if len(cluster) < 2:
            continue
        independent = _delayed(cluster, rate, streams, result, profiles, levels)
        # A quiet low drum can have the timbre of the adjacent drum
        # without a convincing copy. Keep the observation for listening
        # but withhold edit eligibility when it contradicts local accents.
        if uncertain is not None:
            for t, tag, event in cluster:
                if (
                    not event.editable
                    or event.instrument not in {"kick", "tom"}
                    or (tag, t) in independent
                    or (tag, t) in result
                    or profiles.get(tag) is None
                    or event.power > 0.5 * levels[tag]
                ):
                    continue
                if not any(
                    e.instrument != event.instrument
                    and m in levels
                    and e.power >= 0.1 * levels[m]
                    for _, m, e in cluster
                ):
                    continue
                mag = _spectrum(streams[tag], t, rate)
                if mag is not None and mag @ profiles[tag] < 0.75:
                    uncertain.add((tag, t))
    _sparse_toms(clusters, streams, rate, levels, result)
    return result


def _residual(target, sources, taps):
    """Fit short causal paths at known delays. Only the residual is inspected."""
    table = np.empty((len(target), taps * len(sources)), dtype=np.float64)
    for j, (x, delay) in enumerate(sources):
        # Allow one sample of lag rounding error. The measured path delay
        # is always more than one sample, so no future signal is included.
        head = delay + taps - 2
        padded = np.empty(head + len(x), dtype=x.dtype)
        padded[:head] = 0
        padded[head:] = x
        table[:, j * taps : (j + 1) * taps] = _windows(padded, taps)[: len(target)]
    # A small relative ridge keeps coincident mics well conditioned.
    # Solve the short filter system in double precision, with gain scaling
    # per column so a different preamp setting cannot dominate the penalty.
    gram = table.T @ table
    gram.flat[:: len(gram) + 1] += 1e-7 * gram.diagonal() + 1e-15
    fitted = table @ np.linalg.solve(gram, table.T @ target)
    residual = target - fitted
    return residual, (residual @ residual) / (1e-12 + target @ target)


def _paths(target, cluster, edges, rate, anchors):
    """Find foreign close-mic contacts that physically precede this edge."""
    t, tag, event = target
    edge = edges[tag]
    norm = _norm(edge)
    for p, main, other in cluster:
        if main not in edges or main == tag or p >= t:
            continue
        if event.instrument == other.instrument and event.instrument != "tom":
            continue
        x = edges[main]
        zero = len(x) - 1
        if main not in anchors:
            anchors[main] = Correlator(x)
        anchor = anchors[main]
        c = anchor(edge)[zero : zero + round(0.007 * rate) + 1]
        delay = int(abs(c).argmax())
        if delay < max(2, 0.00035 * rate) or abs(t - p - delay) > 0.004 * rate:
            continue
        score = abs(c[delay]) / (1e-12 + norm * anchor.norm)
        if score > 0.25:
            yield score, main, delay


def _delayed(cluster, rate, streams, result, profiles, levels):
    """Check delayed mixtures on a common clock without shifting any event.

    Two loud simultaneous contacts can both leak into an idle mic. A
    single-source residual can then look like an independent hit. Use
    the strongest three delayed edges, with a separate waveform veto for
    quiet pitched strokes whose attack contributes very little treble.
    """
    independent = set()
    close = [item for item in cluster if item[1] in levels]
    if len(close) < 2:
        return independent
    # Read only clusters with a plausible leader and at least one
    # lower-level delayed witness. Already classified spill cannot lead.
    leads = [
        item
        for item in close
        if (item[1], item[0]) not in result and item[2].power >= 0.025 * levels[item[1]]
    ]
    if not leads:
        return independent
    targets = []
    for t, tag, event in close:
        if t <= leads[0][0] or not 0 < event.power <= 0.25 * levels[tag]:
            continue
        bright = event.instrument in {"snare", "hat", "ride"}
        if (tag, t) in result and (
            event.editable
            or not event.protected
            or event.articulation is None
            or not bright
        ):
            continue
        targets.append((t, tag, event))
    if not targets:
        return independent
    start = max(0, cluster[0][0] - round(0.004 * rate))
    tags = {tag for _, tag, _ in leads + targets}
    waves = {tag: _contact(streams[tag], start, rate) for tag in tags}
    n = min(map(len, waves.values()))
    if n < round(0.020 * rate):
        return independent
    edges = {tag: _difference(x[:n]) for tag, x in waves.items()}
    taps = min(20, max(3, round(0.00022 * rate)))
    anchors = {}
    for item in targets:
        t, tag, event = item
        paths = sorted(
            _paths(
                item,
                [a for a in leads if (a[1], a[0]) not in result],
                edges,
                rate,
                anchors,
            ),
            reverse=True,
        )[:3]
        if not paths:
            continue
        edge, fraction = _residual(
            edges[tag], [(edges[m], d) for _, m, d in paths], taps
        )
        # Normalize early derivative energy by the channel's own accents.
        # A faint independent snare or cymbal can survive in this band.
        if (tag, t) not in result and fraction >= 0.16:
            continue
        attack = edge[: t - start + round(0.006 * rate)]
        rms = np.sqrt(np.mean(attack**2) / levels[tag])
        if (tag, t) in result:
            if rms > 0.025:
                # Only restore a protected observation, never edit eligibility.
                del result[tag, t]
            continue
        bright = event.instrument in {"snare", "hat", "ride"}
        if rms >= (0.018 if bright else 0.004):
            continue
        residual, body = _residual(
            waves[tag][:n], [(waves[m][:n], d) for _, m, d in paths], taps
        )
        if body >= 0.60:
            continue
        if body > 0.01:
            # A soft kick can lack a clear stick contact entirely.
            profile = profiles[tag]
            if profile is None:
                continue
            mag = np.abs(np.fft.rfft(residual * _taper(n), round(0.024 * rate)))
            if mag @ profile > 0.86 * _norm(mag):
                independent.add((tag, t))
                continue
            if event.instrument == "kick":
                continue
        result[tag, t] = paths[0][1]
    return independent


def _sparse_toms(clusters, streams, rate, levels, rejected):
    """Recognize a recurring foreign accent on a seldom-played tom mic.

    When the majority of apparent accents are spill, a template trained
    on that same mic can describe the wrong drum. Require corroboration
    from a louder different drum, including consistent polarity, acoustic
    delay and gain. Never veto a mic just because it plays in unison.
    """
    accents = defaultdict(set)
    candidates = defaultdict(list)
    for cluster in clusters:
        lead = None
        toms = []
        for t, tag, event in cluster:
            if tag not in levels or event.power <= 0:
                continue
            if event.instrument == "tom":
                if event.power >= 0.15 * levels[tag]:
                    accents[tag].add(t)
                if (tag, t) not in rejected:
                    toms.append((t, tag, event))
            elif (
                event.instrument in DRUMS
                and (tag, t) not in rejected
                and (lead is None or event.power > lead[2].power)
            ):
                lead = t, tag, event
        if lead is None:
            continue
        pos, main, source = lead
        for t, tag, event in toms:
            if event.power <= 0.09 * source.power and t >= pos - 0.003 * rate:
                candidates[main, tag].append((pos, t))
    window = round(rate * 0.016)
    limit = round(rate * 0.005)
    for (main, tag), times in candidates.items():
        minimum = max(5, 0.6 * len(accents[tag]))
        if len(times) < 6 or sum(t in accents[tag] for _, t in times) < minimum:
            continue
        paths = defaultdict(list)
        for pos, t in times:
            start = max(0, min(pos, t) - round(0.003 * rate))
            x = _contact(streams[main], start, rate)[:window]
            y = _contact(streams[tag], start, rate)[:window]
            if min(len(x), len(y)) < window:
                continue
            c = correlate(y, x)[window - 1 - limit : window + limit]
            d = int(abs(c).argmax()) - limit
            if d < rate * 0.00015 or abs(t - pos - d) > rate * 0.005:
                continue
            dot = c[d + limit]
            norm = _norm(x)
            if abs(dot) < 0.72 * (1e-12 + norm * _norm(y)):
                continue
            gain = abs(dot) / (1e-12 + norm**2)
            if gain <= 0.3:
                paths[dot > 0].append((t, d, 20 * log10(gain)))
        for rows in paths.values():
            if len(rows) < 6:
                continue
            delay = median(r[1] for r in rows)
            level = median(r[2] for r in rows)
            good = {
                t
                for t, d, g in rows
                if abs(d - delay) < rate * 0.00035 and abs(g - level) < 2.5
            }
            if len(good) >= 6 and len(accents[tag] & good) >= minimum:
                for t in good:
                    rejected[tag, t] = main
