"""Associate drum observations without shifting audio or averaging arrival times."""

from collections import defaultdict
from contextlib import ExitStack
from dataclasses import replace
from statistics import median

import numpy as np

from core import spill
from studio import audio_io

BANDS = {
    "kick": (35, 180),
    "tom": (60, 450),
    "snare": (140, 8500),
    "hat": (5000, 16000),
    "ride": (3500, 16000),
}


def _observe(stream, sample, rate, role):
    start = max(0, sample - round(0.006 * rate))
    stream.seek(start)
    channels = stream.read(round(0.030 * rate), always_2d=True)
    x = (
        channels[:, 0]
        if channels.shape[1] == 1
        else channels[:, np.argmax(np.sum(channels**2, axis=0))]
    )
    power = abs(np.fft.rfft(x)) ** 2
    low, high = BANDS.get(role, (100, 15000))
    ratio = float(
        power[round(low * len(x) / rate) : round(high * len(x) / rate)].sum()
        / (1e-12 + power.sum())
    )
    return x, ratio


def lag(x, y, limit):
    """Normalized cross-correlation, polarity agnostic. Positive if y is late."""
    c = abs(spill.correlate(y, x))
    center = len(x) - 1
    a = max(0, center - limit)
    i = a + int(np.argmax(c[a : center + limit + 1]))
    return i - center, float(c[i] / (1e-12 + np.linalg.norm(x) * np.linalg.norm(y)))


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
        observed = None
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
            if observed is None:
                observed = _observe(streams[main], pos, rate, event.instrument)
            x, focus = observed
            y, ratio = _observe(streams[tag], pos, rate, e.instrument)
            delay, correlation = lag(x, y, radius)
            delays = history[main, tag]
            typical = median(delays) if delays else delay
            mad = median(abs(d - typical) for d in delays) if delays else 0
            consistent = len(delays) < 4 or abs(delay - typical) <= max(
                0.002 * rate, 3 * mad
            )
            coherent = (
                correlation > 0.48
                and consistent
                and abs(t - pos - delay) < 0.004 * rate
            )
            if coherent:
                delays.append(delay)
                del delays[:-24]
            duplicate = same and (coherent or abs(pos - t) <= 0.003 * rate)
            if duplicate or (auxiliary and coherent):
                support.append(tag)
            elif (
                coherent
                and (correlation > 0.86 or ratio < 0.18)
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


def fuse(groups, paths, rate):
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
        leakage = spill.estimate(clusters, rate, streams)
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
                    retained.append(item)
            output.extend(_cluster(retained, streams, rate, radius, history))
    return sorted(output, key=lambda item: item[1].sample)
