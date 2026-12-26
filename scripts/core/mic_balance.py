"""Screen weak drum markers for changes of direction between close mics."""

from dataclasses import replace

import numpy as np
from scipy import fft

from core.onsets import NORMAL_CONFIDENCE

# Split the low body and the cymbal edge into contiguous bands.
_BINS = (40, 125, 350, 750, 3400, 6000, 10500, 16000)
_BODY = {"kick": slice(0, 1), "snare": slice(1, 3), "hat": slice(4, 7)}


def _energy(mics, samples, rate, shell=None):
    """Read each mic at the same source frames, including the attack lead."""
    lead, size = round(0.008 * rate), round(0.024 * rate)
    taper = np.hanning(size).astype("f")
    freq = np.fft.rfftfreq(size, 1 / rate)
    edges = np.searchsorted(freq, _BINS)
    values = np.empty((len(samples), len(mics), len(edges) - 1), dtype="f")
    prior = np.empty_like(values)
    rising = np.zeros((len(samples), len(mics)), dtype=bool)

    lo, hi = np.searchsorted(freq, (200, 900))

    def bands(frames, out=None):
        p = abs(fft.rfft(frames * taper)) ** 2
        values = np.add.reduceat(p[:, : edges[-1]], edges[:-1], axis=-1) / size**2
        if out is not None:
            # Capture post-onset resonance without a second FFT or
            # changing the band layout consumed by the optional model.
            out[:, 0] = p[:, lo:hi].sum(axis=1) / size**2
            out[:, 1] = values.sum(axis=1)
        return values

    # Reuse the same read plan across mics. Nearby attacks may overlap;
    # never read a long silent gap just to save a seek.
    for start in range(0, len(samples), 64):
        points = samples[start : start + 64].tolist()
        blocks = []
        first = 0
        for k in range(1, len(points) + 1):
            if (
                k == len(points)
                or not 0 <= points[k] - points[k - 1] <= 4 * size
                or points[k] - points[first] > 16 * size
            ):
                blocks.append((first, k))
                first = k
        x = np.empty((len(points), size * 2), dtype="f")
        for j, mic in enumerate(mics):
            for first, stop in blocks:
                offset = points[first]
                mic.seek(offset - size)
                count = points[stop - 1] - offset + size * 2
                chunk = mic.read(count, dtype="float32", always_2d=True)[:, 0]
                for k in range(first, stop):
                    pos = points[k] - offset
                    x[k] = chunk[pos : pos + size * 2]

            attack = bands(x[:, size - lead : -lead])
            end = start + len(x)
            body = bands(x[:, size:], None if shell is None else shell[start:end, j])
            prior[start:end, j] = bands(x[:, :size])
            values[start:end, j] = body + 0.5 * attack
            rising[start:end, j] = np.any(body[:, -2:] >= attack[:, -2:], axis=1)
    return values, prior, rising


def _db(power):
    return 10 * np.log10(np.maximum(power, 1e-11))


def _near(times, samples, radius):
    return np.searchsorted(times, samples - radius) < np.searchsorted(
        times, samples + radius, side="right"
    )


def _coupled(power, prior, roles, which, samples, rate):
    """Require recurring spill on an actual close mic, away from loud unisons."""
    active = np.zeros(len(roles), dtype=bool)
    for i, role in enumerate(roles):
        band = _BODY[role]
        level = _db(power[:, :, band].sum(axis=-1))
        before = _db(prior[:, :, band].sum(axis=-1))
        direct = (which == i) & (level[:, i] >= np.percentile(level[:, i], 94) - 9)
        for j, peer in enumerate(roles):
            if i == j:
                continue
            own = _db(power[:, j, _BODY[peer]].sum(axis=-1))
            solo = direct & (own < np.percentile(own, 94) - 10)
            evidence = (
                solo
                & (level[:, j] > -85)
                & (level[:, j] - before[:, j] >= 6)
                & (level[:, i] - before[:, i] >= 6)
            )
            if evidence.sum() < max(4, 0.6 * solo.sum()):
                continue
            # Repeated unisons can be stable too. Require three observations
            # where the receiving mic lacks its own near-simultaneous stroke.
            seen = _near(samples[which == j], samples[evidence], round(0.018 * rate))
            if (~seen).sum() < 3:
                continue
            # Use all quieter reference frames to avoid selecting only coincidental rises.
            transfer = level[solo, j] - level[solo, i]
            lo, hi = np.percentile(transfer, [25, 75])
            if hi - lo <= 8:
                active[i] = active[j] = True
    # A hard gate breaks the assumption of a stationary acoustic path.
    # Keep the markers on any mic that falls fully silent during a stroke.
    return active & (power.sum(axis=-1) > 0).all(axis=0)


def _independent(power, roles, which, samples, rate):
    """Protect a second voice above this particular bleed path's usual level."""
    protect = np.zeros(len(samples), dtype=bool)
    for i, role in enumerate(roles):
        target = which == i
        band = _db(power[:, :, _BODY[role]].sum(axis=-1))
        alone = ~_near(samples[target], samples, round(0.018 * rate))
        for j, peer in enumerate(roles):
            if i == j:
                continue
            level = _db(power[:, j, _BODY[peer]].sum(axis=-1))
            reference = (which == j) & (level >= np.percentile(level, 94) - 9)
            solo = reference & alone & (band[:, j] > -85)
            if solo.sum() < 3:
                continue
            ratio = band[:, i] - band[:, j]
            loud = ratio > np.median(ratio[solo]) + 8
            protect |= (
                target & loud & _near(samples[reference], samples, round(0.011 * rate))
            )
    return protect


def _suspect(power, rising, roles, which, samples, rate, active):
    """Compare two neighboring frequency bands against strong hits in this take."""
    level = _db(power)
    suspect = np.zeros(len(which), dtype=bool)
    for i, role in enumerate(roles):
        if not active[i]:
            continue
        target = which == i
        body = _db(power[:, i, _BODY[role]].sum(axis=-1))
        relative = body - np.percentile(body, 94)
        direct = target & (relative >= -9) & (body > -80)
        if direct.sum() < 6:
            continue
        other = which != i
        # Relative dB changes cancel fixed gain on each preamp. Even one
        # other mic supporting the usual balance keeps the marker.
        ratios = level[:, i, None, :] - level[:, np.arange(len(roles)) != i]
        gap = ratios - np.percentile(ratios[direct], 75, axis=0)
        best = gap.max(axis=1)
        worst = gap.min(axis=1)
        if role == "kick":
            away = (relative < -11) & (best[:, 0] < -7) & (best[:, 1] < -9)
        elif role == "snare":
            away = (
                (relative < -14)
                & (best[:, 1] < -9)
                & (best[:, 2] < -7)
                & (worst[:, 1:3].min(axis=1) < -15)
            )
        else:
            # A quiet chick can be masked by a loud simultaneous drum.
            # Keep it if either treble band is growing or its color is stable.
            color = body - _db(power[:, i].sum(axis=-1))
            away = (
                (relative < -10)
                & (best[:, -2] < -8)
                & (best[:, -1] < -10)
                & (worst[:, -2:].max(axis=1) < -13)
                & (color < np.median(color[direct]) - 7)
                & ~rising[:, i]
            )
        if len(roles) == 2:
            # One witness alone needs its own coincident stroke as well.
            times = samples[other]
            limit = round(0.010 * rate)
            away &= _near(times, samples, limit)
        suspect |= target & away
    return suspect


def _off_axis(power, shell, which, eligible):
    """A weak voice must lack its own colour and be quieter on two measures.

    In K/S/H order, compare deep bass, snare resonance and cymbal air
    against a *single* louder witness. A preamp gain difference alone
    cannot satisfy the test relative to each mic's own 94th percentile.
    """
    result = np.zeros(len(which), dtype=bool)
    if not eligible.any():
        return result
    level = _db(power.sum(axis=2))
    core = (_db(power[:, :, 0]), _db(shell[:, :, 0]), _db(power[:, :, -1]))
    for i, band in enumerate(core):
        target = eligible & (which == i)
        if not target.any() or np.count_nonzero(which == i) < 6:
            continue
        relative = band - np.percentile(band, 94, axis=0)
        target &= (relative[:, i] < -6) & (band[:, i] > -90)
        if i == 0:
            target &= band[:, i] - level[:, i] < -6
            other = level
        elif i == 1:
            # An impact with little 200–900 Hz resonance can still have
            # an independent low snare body. Preserve it if it stands out.
            mid = _db(power[:, :, 1:3].sum(axis=2)) - level
            target &= (band[:, i] - _db(shell[:, i, 1]) < -4) & (
                mid[:, i] < mid.max(axis=1)
            )
            other = _db(power[:, :, 3:5].sum(axis=2))
        else:
            # Soft foot closures can be dark. Keep the marker if the hat
            # leads in treble concentration or in relative full-band level.
            colour = band - level
            loudness = level - np.percentile(level, 94, axis=0)
            target &= (
                (colour[:, i] < -26)
                & (colour[:, i] < colour.max(axis=1))
                & (loudness[:, i] < loudness.max(axis=1))
            )
            other = _db(power[:, :, -2:].sum(axis=2))
        margin = 0 if i == 2 else 6
        witness = (
            (band > band[:, i, None] + margin)
            & (other > other[:, i, None] + margin)
            & (relative > relative[:, i, None] + 3)
            & (other > -85)
        )
        result |= target & witness.any(axis=1)
    return result


def _linked_kick(power, prior, which, samples, rate, keep, eligible):
    """Require weak kick evidence AND a nearby rising snare or hat witness.

    Keep uses pre-model row indices. Only eligible survivors can be demoted.
    Both clocks and levels come from the windows already read for mic review.
    """
    ids = keep[which[keep] == 0]
    if len(ids) < 12 or not eligible[ids].any():
        return ids[:0]
    level = _db(power[ids, 0])
    low = level[:, 0]
    lo, hi = np.percentile(low, [25, 75])
    direct = low >= hi
    # Fit only two well-separated modes within this take. Neither a
    # uniform kick nor a few isolated accents justify a spill decision.
    for _ in range(16):
        split = low >= (lo + hi) / 2
        if split.sum() < 3 or (~split).sum() < 3:
            return ids[:0]
        centers = np.median(low[~split]), np.median(low[split])
        if centers == (lo, hi):
            break
        lo, hi = centers
    if hi - lo < 10:
        return ids[:0]

    colour = low - np.median(level[:, 1:], axis=1)
    rise = low - _db(prior[ids, 0, 0])
    candidates = ids[
        eligible[ids]
        & (low < (lo + hi) / 2)
        & (colour < np.median(colour[direct]) - 6)
        & (rise < 10)
    ]
    if not len(candidates):
        return candidates

    # Compare bass relative to each preamp. The very same donor must
    # explain the low band and have its own broadband onset within 8 ms.
    reference = np.percentile(_db(power[keep, :, 0]), 94, axis=0)
    relative = _db(power[candidates, :, 0]) - reference
    witness = np.zeros(len(candidates), dtype=bool)
    for donor in (1, 2):
        rows = keep[which[keep] == donor]
        growth = _db(power[rows, donor].sum(axis=1)) - _db(
            prior[rows, donor].sum(axis=1)
        )
        direct_times = samples[rows[growth >= 6]]
        witness |= (relative[:, donor] > relative[:, 0] + 6) & _near(
            direct_times, samples[candidates], round(0.008 * rate)
        )
    return candidates[witness]


def _model_review(
    events, power, prior, rising, roles, which, samples, rate, mask, evidence
):
    """Consider only close-mic markers retained by DSP, in original order."""
    from models import registry

    if "drums" not in registry.active():
        return
    from models import drum_bleed, runtime

    keep = np.flatnonzero(~mask)
    if len(keep) > drum_bleed.MAX_ROWS:
        if evidence is not None:
            evidence["drums"] = {"pack": "drums", "status": "dsp_fallback"}
        return
    index = which[keep]
    if min(np.bincount(index, minlength=3)) < 6:
        return
    active = _coupled(power[keep], prior[keep], roles, index, samples[keep], rate)
    if not active.any():
        return
    rows = drum_bleed.observations((events[k] for k in keep), index, rate)
    status, votes = runtime.drums(rows, power[keep], prior[keep], rising[keep], rate)
    if status is not None and evidence is not None:
        evidence["drums"] = status
    for k in votes:
        if active[index[k]]:
            mask[keep[k]] = True


def review(output, streams, rate, model_evidence=None):
    """Never move a marker, remove protection or suppress an editable hit."""
    if rate < 32000:
        return
    tags = {}
    for role in _BODY:
        close = [tag for tag in streams if tag.rstrip("0123456789") == role]
        if len(close) == 1 and streams[close[0]].channels == 1:
            tags[role] = close[0]
    if len(tags) < 2:
        return
    roles = list(tags)
    mics = [streams[tag] for tag in tags.values()]
    end = min(mic.frames for mic in mics) - round(0.024 * rate)
    ids = [
        i
        for i, (tag, e) in enumerate(output)
        if tags.get(e.instrument) == tag
        and e.confidence >= NORMAL_CONFIDENCE
        and round(0.024 * rate) <= e.sample <= end
    ]
    events = [output[i][1] for i in ids]
    weak = np.array([not e.editable for e in events], dtype=bool)
    if not weak.any():
        return
    which = np.array([roles.index(e.instrument) for e in events])
    if (np.bincount(which, minlength=len(roles)) >= 6).sum() < 2:
        return
    samples = np.array([e.sample for e in events])
    shell = (
        np.empty((len(which), 3, 2), dtype="f")
        if len(roles) == 3 and rate in (44100, 48000)
        else None
    )
    power, prior, rising = _energy(mics, samples, rate, shell)
    active = _coupled(power, prior, roles, which, samples, rate)
    if not active.any():
        return
    suspect = _suspect(power, rising, roles, which, samples, rate, active)
    independent = _independent(power, roles, which, samples, rate)
    exclude = weak & suspect & ~independent
    if shell is not None:
        keep = np.flatnonzero(~exclude)
        _model_review(
            events,
            power,
            prior,
            rising,
            roles,
            which,
            samples,
            rate,
            exclude,
            model_evidence,
        )
        # Use the same pre-model context regardless of pack status. Only
        # reconsider weak markers that both previous stages left in place.
        eligible = weak & ~exclude & ~independent & active[which]
        if eligible.any():
            exclude[keep] |= _off_axis(
                power[keep], shell[keep], which[keep], eligible[keep]
            )
            if active[0]:
                eligible &= ~exclude
                exclude[
                    _linked_kick(power, prior, which, samples, rate, keep, eligible)
                ] = True
    # Every stage must preserve edit eligibility and coincident direct energy.
    for k in np.flatnonzero(weak & exclude & ~independent):
        i = ids[k]
        tag, e = output[i]
        output[i] = (
            tag,
            replace(
                e,
                confidence=0.55,
                articulation="bleed",
                protected=True,
                guard_neighbors=True,
            ),
        )
