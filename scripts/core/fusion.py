"""Associate drum observations without shifting audio or averaging arrival times."""

from collections import defaultdict, deque
from contextlib import ExitStack
from dataclasses import dataclass, replace
from statistics import median

import numpy as np

from core import mic_balance, spill
from core.onsets import NORMAL_CONFIDENCE
from studio import audio_io

BANDS = {
    "kick": (35, 180),
    "tom": (60, 450),
    "snare": (140, 8500),
    "hat": (5000, 16000),
    "ride": (3500, 16000),
}


def _observe(stream, sample, rate):
    start = max(0, sample - round(0.006 * rate))
    stream.seek(start)
    channels = stream.read(round(0.030 * rate), always_2d=True)
    return (
        channels[:, 0]
        if channels.shape[1] == 1
        else channels[:, np.argmax(np.sum(channels**2, axis=0))]
    )


def _focus(x, rate, role):
    power = abs(np.fft.rfft(x)) ** 2
    low, high = BANDS.get(role, (100, 15000))
    return float(
        power[round(low * len(x) / rate) : round(high * len(x) / rate)].sum()
        / (1e-12 + power.sum())
    )


def lag(x, y, limit):
    """Normalized cross-correlation, polarity agnostic. Positive if y is late."""
    return _lag(spill.Correlator(x), y, limit)


def _lag(anchor, y, limit):
    center = len(anchor.x) - 1
    a = max(0, center - limit)
    c = abs(anchor(y)[a : center + limit + 1])
    i = int(c.argmax())
    return a + i - center, float(c[i] / (1e-12 + anchor.norm * spill._norm(y)))


def _auxiliary(tag):
    return tag.startswith(("room", "oh", "bottom"))


def _evidence(item):
    _, tag, event = item
    return event.confidence * min(1, event.strength) * (0.5 if _auxiliary(tag) else 1)


def _independent_energy(x, y, delay, role, rate):
    """Fraction of secondary energy unexplained by the delayed primary in its band.

    Only compare overlapping samples. The least-squares gain can be negative
    for inverted mics. This residual is never rendered back to the recording.
    """
    if role not in BANDS:
        return 0.0
    a = x[max(0, -delay) :]
    b = y[max(0, delay) :]
    n = min(len(a), len(b))
    if n < 0.01 * rate:
        return 1.0
    a, b = a[:n], b[:n]
    residual = b - a * ((a @ b) / (a @ a + 1e-12))
    power = abs(np.fft.rfft(residual)) ** 2
    low, high = BANDS[role]
    return (
        2
        * power[round(low * n / rate) : round(high * n / rate)].sum()
        / (n * (b @ b) + 1e-12)
    )


def _tom_contact(stream, sample, rate):
    """Observe each contact on its own clock, without realigning the tracks."""
    stream.seek(max(0, sample - round(0.003 * rate)))
    channels = stream.read(round(0.015 * rate), always_2d=True)
    return channels[:, np.argmax(np.sum(channels**2, axis=0))]


def _same_tom(a, b, rate):
    # Similar tunings can give two independent heads a high correlation.
    # Compare the short, broadband stick contact near the putative delay.
    if min(len(a), len(b)) < 0.008 * rate:
        return False

    # Second differences of short averages suppress the ringing
    # fundamental and very high frequency microphone noise.
    def attack(x):
        width = max(1, round(rate * 0.000075))
        smooth = np.convolve(x, np.ones(width) / width, mode="valid")
        change = smooth[width:] - smooth[:-width]
        return change[width:] - change[:-width]

    da, db = attack(a), attack(b)
    offset, score = lag(da, db, round(0.002 * rate))
    if score < 0.78:
        return False
    first = a[max(0, -offset) :]
    second = b[max(0, offset) :]
    n = min(len(first), len(second))
    x, y = first[:n], second[:n]
    raw = abs(x @ y) / (1e-12 + np.linalg.norm(x) * np.linalg.norm(y))
    # A smooth sine alone is ambiguous even when pitches nearly match.
    # Require a common broadband contact or a near-exact delayed copy.
    if raw > 0.995:
        return True
    broad = min(
        np.linalg.norm(da) / (np.linalg.norm(a) + 1e-12),
        np.linalg.norm(db) / (np.linalg.norm(b) + 1e-12),
    )
    return (
        raw > 0.45
        and broad > 0.04
        and (
            spill.explained(y, x, rate) or spill.explained(np.diff(y), np.diff(x), rate)
        )
    )


def _tom_primary(remaining, streams, rate):
    # Strength is normalized per mic. The loudest local observation can
    # be delayed spill. Start with the earliest corroborated contact.
    pos, main, _ = remaining[0]
    contact = None
    matches = [remaining[0]]
    for item in remaining[1:]:
        t, tag, e = item
        if e.instrument != "tom":
            continue
        if contact is None:
            contact = _tom_contact(streams[main], pos, rate)
        other = _tom_contact(streams[tag], t, rate)
        # A filtered spill can be predicted from the original contact,
        # but the lost high frequencies cannot be reconstructed in reverse.
        first, second = (contact, other) if pos <= t else (other, contact)
        if _same_tom(first, second, rate):
            matches.append(item)
    matches.sort(key=lambda item: item[0])
    return matches[0], [tag for _, tag, _ in matches]


def _cluster(cluster, streams, rate, radius, history):
    # A simultaneous kick and snare can each have their own corroborating mics.
    # Try unassigned candidates against the next strongest close mic rather
    # than automatically crediting the loudest event with every observation.
    remaining = sorted(
        cluster, key=lambda item: (_auxiliary(item[1]), -_evidence(item))
    )
    while remaining:
        anchor = remaining[0]
        support = [anchor[1]]
        if anchor[2].instrument == "tom" and len(remaining) > 1:
            anchor, support = _tom_primary(remaining, streams, rate)
        pos, main, event = anchor
        deferred = []
        x = kernel = focus = None
        for item in remaining:
            t, tag, e = item
            if tag in support:
                continue
            same = e.instrument == event.instrument
            auxiliary = _auxiliary(tag)
            if same and event.instrument == "tom":
                deferred.append(item)
                continue
            # A snare underside cannot establish a kick's attack time.
            if (tag.startswith("bottom") and event.instrument != "snare") or (
                not same
                and not auxiliary
                and _evidence(item) >= _evidence(anchor) * 0.75
            ):
                deferred.append(item)
                continue
            if x is None:
                x = _observe(streams[main], pos, rate)
                kernel = spill.Correlator(x)
            y = _observe(streams[tag], pos, rate)
            delay, correlation = _lag(kernel, y, radius)
            coherent = correlation > 0.48 and abs(t - pos - delay) < 0.004 * rate
            if coherent:
                delays = history[main, tag]
                if len(delays) >= 4:
                    typical = median(delays)
                    mad = median(abs(d - typical) for d in delays)
                    coherent = abs(delay - typical) <= max(0.002 * rate, 3 * mad)
                if coherent:
                    delays.append(delay)
                    del delays[:-24]
            if (same and abs(pos - t) <= 0.003 * rate) or (
                coherent and (same or auxiliary)
            ):
                support.append(tag)
                continue
            if not coherent:
                deferred.append(item)
                continue
            # Band ratios only enter the remaining cross-role bleed test.
            if focus is None:
                focus = _focus(x, rate, event.instrument)
            ratio = _focus(y, rate, e.instrument)
            if (
                (correlation > 0.86 or ratio < 0.18)
                and _evidence(item) * (0.5 + ratio)
                < 0.45 * _evidence(anchor) * (0.5 + focus)
                and _independent_energy(x, y, delay, e.instrument, rate) < 0.04
                and (
                    (e.instrument in {"hat", "ride"} and ratio < 0.009)
                    or spill.explained(y[max(0, delay) :], x[max(0, -delay) :], rate)
                )
            ):
                # A quiet mic with substantial independent energy in its own
                # role band can be a real ghost note under a much louder kick.
                yield (
                    tag,
                    replace(
                        e,
                        sources=(tag, main),
                        confidence=min(0.55, e.confidence),
                        articulation="bleed",
                        editable=False,
                        protected=True,
                    ),
                )
            else:
                deferred.append(item)
        yield (
            main,
            replace(
                event,
                sources=tuple(support),
                confidence=min(1.0, event.confidence + 0.04 * (len(support) - 1)),
            ),
        )
        remaining = deferred


@dataclass(slots=True)
class _Transfer:
    """A possible acoustic path. Require recurrence across source levels."""

    index: int
    gain: float
    edge: float
    received: np.ndarray
    sent: np.ndarray
    low: float
    high: float
    missing_hat: bool
    count: int = 1

    def matches(self, other):
        return (
            0.70 * other.gain < self.gain < 1.43 * other.gain
            and 0.66 * other.edge < self.edge < 1.50 * other.edge
            and self.received @ other.received > 0.72
            and self.sent @ other.sent > 0.72
        )

    def vote(self, power, rejected):
        self.count += 1
        self.low = min(self.low, power)
        self.high = max(self.high, power)
        if self.count >= 3 and (self.high > 2.5 * self.low or self.missing_hat):
            rejected.add(self.index)


def _transfer(index, event, ref, receiver, sender, rate):
    t = event.sample
    x, y = (_observe(stream, t, rate) for stream in (receiver, sender))
    if len(x) != len(y) or t < round(0.006 * rate) or len(x) < rate * 0.029:
        return None
    start = round(0.006 * rate)
    a, b = x[start:], y[start:]
    gain = np.linalg.norm(a) / (np.linalg.norm(b) + 1e-12)
    edge = np.linalg.norm(np.diff(a)) / (np.linalg.norm(np.diff(b)) + 1e-12)
    hat = event.instrument == "hat"
    if (not hat and (gain >= 0.25 or edge >= 0.90)) or (hat and edge >= 1.1):
        return None
    f, g = (np.abs(np.fft.rfft(w * spill._taper(len(w)))) for w in (a, b))
    # A delayed copy can keep a sharp high-frequency edge while both
    # fundamental and low harmonics remain weak relative to the sender.
    bass, mid = round(190 * len(a) / rate), round(1200 * len(a) / rate)
    lacks_body = (
        not hat
        and t >= ref.sample - round(0.001 * rate)
        and np.linalg.norm(f[:bass]) < 0.30 * np.linalg.norm(g[:bass])
        and np.linalg.norm(f[bass:mid]) < 0.30 * np.linalg.norm(g[bass:mid])
    )
    f /= np.linalg.norm(f) + 1e-12
    g /= np.linalg.norm(g) + 1e-12
    high = f[round(4500 * len(a) / rate) :]
    # A hat mic dominated by the other drum's body lacks the cymbal's
    # high-frequency attack. The converse is spill into the drum mic.
    # Very attenuated observations still need matching spectral shape
    # and recurrence across different sender levels in _review.
    attenuated = not hat and gain < 0.032 and edge < 0.08 and f @ g > 0.75
    distant_hat = hat and gain < 0.20 and edge < 0.20
    if hat:
        low = f[: round(500 * len(a) / rate)]
        if (
            high @ high >= (0.04 if distant_hat else 0.004)
            or low @ low <= 0.5
            or f @ g <= 0.7
        ):
            return None
    elif not (attenuated or lacks_body):
        if ref.instrument == "hat":
            if high @ high <= 0.10 or edge >= 0.20:
                return None
        elif edge >= 0.30 or f @ g <= 0.65:
            return None
    missing_hat = hat and gain > 0.45
    # For coherent copies the earlier delay/filter residual test already
    # considered independent quiet contacts. Revisit only strong spectral
    # contradictions or a very attenuated, spectrally similar contact.
    if (
        not missing_hat
        and not attenuated
        and not distant_hat
        and not (ref.instrument == "hat" and high @ high > 0.25)
        and lag(np.diff(x), np.diff(y), round(0.007 * rate))[1] >= 0.23
    ):
        return None
    return _Transfer(index, gain, edge, f, g, ref.power, ref.power, missing_hat)


def _kick_decay(stream, t, rate):
    if t < round(0.020 * rate):
        return False
    stream.seek(t - round(0.020 * rate))
    a = stream.read(round(0.016 * rate), always_2d=True)
    b = spill._contact(stream, t, rate)
    return (
        len(b) >= rate * 0.02
        and np.mean(b * b) < 2 * np.mean(a * a)
        and np.mean(np.diff(b) ** 2) < 1.7 * np.mean(np.diff(a, axis=0) ** 2)
    )


def _review(output, streams, rate, radius):
    """Keep samples and witnesses, demote recurrent cross-role leakage."""
    hits = [
        (i, tag, e)
        for i, (tag, e) in enumerate(output)
        if e.confidence >= NORMAL_CONFIDENCE
        and not _auxiliary(tag)
        and e.instrument in (*spill.DRUMS, "hat")
        and e.power > 0
    ]
    previous = None
    paths = defaultdict(lambda: deque(maxlen=20))
    rejected = set()
    for k, (i, tag, event) in enumerate(hits):
        t = event.sample
        if event.instrument == "kick":
            prior, previous = previous, event
            if (
                not event.editable
                and len(event.sources) == 1
                and prior
                # Only the early decay. Fast double kicks can leave a weak
                # single-mic attack even 40 ms after a forceful beater hit.
                and t - prior.sample < 0.036 * rate
                and event.power < prior.power
                and tag in prior.sources
                and sum(s.startswith("kick") for s in prior.sources) > 1
                and _kick_decay(streams[tag], t, rate)
            ):
                output[i] = (
                    tag,
                    replace(
                        event,
                        articulation="tail",
                        confidence=0.55,
                        editable=False,
                        protected=True,
                    ),
                )
                continue
        peer = max(
            (
                (a, b)
                for _, a, b in hits[max(0, k - 10) : k + 11]
                if b.instrument != event.instrument and abs(b.sample - t) <= radius
            ),
            key=lambda v: v[1].power,
            default=None,
        )
        if peer is None:
            continue
        who, ref = peer
        if event.instrument != "hat" and event.power > 0.16 * ref.power:
            continue
        path = _transfer(i, event, ref, streams[tag], streams[who], rate)
        if path is None:
            continue
        if path.missing_hat:
            output[i] = (tag, replace(event, editable=False, protected=True))
        # Only direct neighbors vote. Never propagate support transitively
        # across different drum sounds or a moving microphone.
        recent = paths[tag, who]
        for other, power in recent:
            if path.matches(other):
                path.vote(power, rejected)
                other.vote(ref.power, rejected)
        recent.append((path, ref.power))
    for i in rejected:
        tag, event = output[i]
        output[i] = (
            tag,
            replace(
                event,
                articulation="bleed",
                confidence=0.55,
                editable=False,
                protected=True,
            ),
        )


def _low_hat_profile(stream, t, rate):
    """Check the first 24 ms and veto late or earlier hat energy over 54 ms."""
    size = round(0.006 * rate)
    if t < size or t + 8 * size > stream.frames or stream.channels != 1:
        return None
    stream.seek(t - size)
    buf = stream.read(9 * size, always_2d=True)
    if len(buf) < 9 * size:
        return None
    x = buf[:, 0]
    a = x[size : 5 * size]
    p = abs(np.fft.rfft(a * spill._taper(len(a)))) ** 2
    total = p.sum()
    if total < 1e-12:
        return None
    p /= total
    if (
        p[: round(500 * len(a) / rate)].sum() < 0.65
        or p.max() < 0.15
        or p[round(5000 * len(a) / rate) :].sum() > 0.025
        or p[round(10000 * len(a) / rate) :].sum() > 0.002
    ):
        return None
    frames = np.lib.stride_tricks.sliding_window_view(x, 2 * size)[::size]
    spectrum = abs(np.fft.rfft(frames * spill._taper(2 * size), axis=1)) ** 2
    power = spectrum.sum(axis=1)
    if np.any(
        spectrum[:, round(10000 * 2 * size / rate) :].sum(axis=1) > 0.002 * power
    ):
        return None
    if np.any(spectrum[:, round(5000 * 2 * size / rate) :].sum(axis=1) > 0.035 * power):
        return None
    return np.sqrt(p)


def _shells(output, streams, rate):
    """Guard recurrent ringing drum bleed on the hat mic, keeping all markers."""
    peers = [
        streams[tag]
        for tag in sorted(streams)
        if tag.startswith(("kick", "snare", "tom"))
    ]
    if not peers or rate < 24000:
        return
    seen = defaultdict(lambda: deque(maxlen=20))
    votes = defaultdict(int)

    for i, (tag, e) in enumerate(output):
        if (
            not e.editable
            or e.instrument != "hat"
            or not tag.startswith("hat")
            or e.confidence < NORMAL_CONFIDENCE
        ):
            continue
        profile = _low_hat_profile(streams[tag], e.sample, rate)
        if profile is None:
            continue
        size = round(0.006 * rate)
        for peer, source in enumerate(peers):
            if e.sample + size * 4 > source.frames:
                continue
            source.seek(e.sample)
            buf = source.read(size * 4, always_2d=True)
            if len(buf) < size * 4:
                continue
            x = buf[:, np.argmax(np.sum(buf**2, axis=0))]
            f = abs(np.fft.rfft(x * spill._taper(len(x))))
            if profile @ f > 0.80 * (np.linalg.norm(f) + 1e-12):
                history = seen[tag, peer]
                for j, a in history:
                    if profile @ a > 0.88:
                        votes[i] += 1
                        votes[j] += 1
                history.append((i, profile))
                break
    # Two additional eligible contacts with the same receiver and drum mic.
    for i, v in votes.items():
        if v < 2:
            continue
        tag, e = output[i]
        output[i] = (
            tag,
            replace(
                e, editable=False, protected=True, articulation="bleed", confidence=0.55
            ),
        )


def fuse(groups, paths, rate, model_evidence=None):
    """Return (primary tag, event) pairs. Ambiguous bleed stays protected."""
    events = sorted(
        ((e.sample, tag, e) for tag, items in groups.items() for e in items),
        key=lambda x: x[:2],
    )
    if len(groups) < 2:
        return [(tag, replace(e, sources=(tag,))) for _, tag, e in events]
    clusters = []
    output = []
    radius = round(0.009 * rate)
    for item in events:
        if item[2].articulation == "tail":
            # Correlated ringing in multiple mics cannot corroborate an attack.
            output.append((item[1], item[2]))
            continue
        if (
            not clusters
            or item[0] - clusters[-1][0][0] > radius
            or any(t == item[1] for _, t, _ in clusters[-1])
        ):
            clusters.append([])
        clusters[-1].append(item)
    history = defaultdict(list)
    with ExitStack() as stack:
        streams = {
            tag: stack.enter_context(audio_io.reader(paths[tag])) for tag in groups
        }
        uncertain = set()
        leakage = spill.estimate(clusters, rate, streams, uncertain=uncertain)
        for cluster in clusters:
            retained = []
            for item in cluster:
                t, tag, event = item
                if (tag, t) in leakage:
                    output.append(
                        (
                            tag,
                            replace(
                                event,
                                confidence=min(event.confidence, 0.55),
                                sources=(tag, leakage[tag, t]),
                                articulation="bleed",
                                editable=False,
                                protected=True,
                            ),
                        )
                    )
                else:
                    if (tag, t) in uncertain:
                        event = replace(event, editable=False, protected=True)
                    retained.append((t, tag, event))
            output.extend(_cluster(retained, streams, rate, radius, history))
        output.sort(key=lambda item: item[1].sample)
        _review(output, streams, rate, radius)
        _shells(output, streams, rate)
        mic_balance.review(output, streams, rate, model_evidence)
    return output
