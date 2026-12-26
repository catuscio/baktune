"""Independent short-window broad attack evidence at long-window peaks."""

from bisect import bisect_left, bisect_right
from typing import NamedTuple

import numpy as np
from scipy import fft, signal
from scipy.ndimage import uniform_filter1d

from core import articulation, drum_edge, drum_tail, envelope, onsets


class Peak(NamedTuple):
    frame: int
    strength: float
    confidence: float
    tail: bool = False
    power: float = 0.0
    confirmed: bool = False
    head: bool = False


def _contrast(strength, peaks):
    # Compare against the local background, clipping isolated accents' influence.
    avg = uniform_filter1d(strength, 101)
    floor = uniform_filter1d(np.minimum(strength, avg * 1.5), 101)
    return strength[peaks] / (floor[peaks] + 1e-6)


def _jump(x, step, sr, low, high, peaks):
    width = step * 4
    bins = np.fft.rfftfreq(width, 1 / sr)
    band = slice(bins.searchsorted(low), bins.searchsorted(high, side="right"))
    frames = np.lib.stride_tricks.sliding_window_view(x, width, axis=0)[::step]
    # Compare 8 ms frames centred 10 ms apart, including the leading edge.
    taper = np.hanning(width).astype("f")

    def magnitude(idx):
        bins = np.abs(fft.rfft(frames[idx] * taper)[..., band])
        return bins[:, 0] if bins.shape[1] == 1 else bins.mean(axis=1)

    old, new = magnitude(peaks + 1), magnitude(peaks + 6)
    return np.maximum(new - old, 0).sum(axis=1) / (new.sum(axis=1) + 1e-7)


def _retained_jumps(x, step, sr, low, high, peaks, admitted):
    # The FFT backend can use different arithmetic in its final scalar
    # lanes. Remove whole SIMD batches and retain the original tail so
    # admitted confidences also match before rounding.
    compute = admitted.copy()
    compute[-32:] = True
    unused = np.flatnonzero(~compute)
    compute[unused[: len(unused) % 32]] = True
    return _jump(x, step, sr, low, high, peaks[compute])[admitted[compute]]


def evidence(x, step, sr, low, high, strength, peaks):
    return _contrast(strength, peaks), _jump(x, step, sr, low, high, peaks)


def _strength(frames, taper, band):
    """Stream the positive three-frame differences without a full spectrogram."""
    count, channels, width = frames.shape
    # Keep SIMD groups on each FFT worker intact. Each worker processes a
    # half of the original input. Reserve the original longer last batch
    # so even the shorter half always supplies three rows of history.
    half = (count + 1) // 2
    batch = 32 * max(1, (2 * 1024 * 1024) // (64 * channels * taper.nbytes))
    work = np.empty((min(4 * batch, count), channels, width), dtype=taper.dtype)
    previous = np.zeros((2, 3, band.stop - band.start), dtype=taper.dtype)
    first_right = np.empty_like(previous[0])
    result = np.empty(count, dtype=taper.dtype)
    for start in range(0, half, batch):
        end = half if half - start <= 2 * batch else start + batch
        left = frames[start:end]
        right = frames[half + start : half + end]
        block = work[: len(left) + len(right)]
        np.multiply(left, taper, out=block[: len(left)])
        np.multiply(right, taper, out=block[len(left) :])
        bins = np.abs(fft.rfft(block, axis=-1, workers=2)[..., band])
        energy = bins[:, 0] if channels == 1 else bins.mean(axis=1)
        np.sqrt(energy, out=energy)
        if start == 0:
            first_right[:] = energy[len(left) : len(left) + 3]
        for side, chunk in enumerate((energy[: len(left)], energy[len(left) :])):
            # Preserve column-major summation order, including at seams.
            diff = np.empty_like(chunk, order="F")
            np.subtract(chunk[:3], previous[side], out=diff[:3])
            np.subtract(chunk[3:], chunk[:-3], out=diff[3:])
            previous[side] = chunk[-3:]
            np.maximum(diff, 0, out=diff)
            offset = start + side * half
            result[offset : offset + len(chunk)] = diff.sum(axis=1)
        if end == half:
            break
    # Only now is the true predecessor of the right half available.
    seam = np.subtract(first_right, previous[0], order="F")
    result[half : half + 3] = np.maximum(seam, 0).sum(axis=1)
    return result[3:]


def detect(x, sr, role):
    if role != "snare":
        yield from _primary(x, sr, role)
        return
    peaks = list(_primary(x, sr, role))
    strong = [p for p in peaks if p.confidence >= 0.80]
    if not strong:
        yield from peaks
        return
    # A quiet head can emerge beneath loud, continuously rattling wires.
    # Only a direct peak can license the search. No chained detections.
    index = 0
    occupied = {p.frame for p in peaks}
    previous = -sr
    for stamp, energy in envelope.head_renewals(x, sr):
        while index + 1 < len(strong) and strong[index + 1].frame < stamp:
            index += 1
        anchor = strong[index]
        if (
            stamp in occupied
            or not 0.012 * sr <= stamp - anchor.frame <= 0.18 * sr
            or stamp - previous < 0.011 * sr
            or (
                index + 1 < len(strong) and strong[index + 1].frame - stamp < 0.011 * sr
            )
        ):
            continue
        attack = x[anchor.frame : anchor.frame + round(0.008 * sr)]
        ratio = energy / (np.mean(attack**2) + 1e-12)
        if ratio < 0.005 or not envelope.related_head(x, sr, anchor.frame, stamp):
            continue
        strength = anchor.strength * min(0.4, ratio**0.5)
        peaks.append(Peak(stamp, float(strength), onsets.NORMAL_CONFIDENCE, head=True))
        previous = stamp
    yield from sorted(peaks, key=lambda p: p.frame)


def _primary(x, sr, role):
    step = round(0.002 * sr)
    w = step * 8
    if len(x) < w * 3:
        return
    taper = np.hanning(w).astype("f")
    freq = np.fft.rfftfreq(w, 1 / sr)
    low, high = {
        "oh": (7500, 16000),
        "hat": (5500, 16000),
        "ride": (3500, 16000),
        "bass": (40, 2400),
        "kick": (40, 4200),
        "snare": (500, 8500),
        "tom": (60, 3500),
    }.get(role, (100, 10500))
    band = slice(freq.searchsorted(low), freq.searchsorted(high, side="right"))
    frames = np.lib.stride_tricks.sliding_window_view(x, w, axis=0)[::step]
    strength = _strength(frames, taper, band)
    if not strength.size:
        return
    indices = signal.find_peaks(strength, distance=6, prominence=1e-5)[0]
    if not len(indices):
        return
    # Do not spend two short FFTs per peak on contacts already rejected
    # by the long-window floor. A tom's edge-order veto still needs every
    # neighbor, including a weak one that cannot become a contact itself.
    contrasts = _contrast(strength, indices)
    admitted = contrasts >= 1.42
    if not admitted.any():
        return
    selected = indices[admitted]
    jumps = _retained_jumps(x, step, sr, low, high, indices, admitted)
    centers = ((indices if role == "tom" else selected) + 7) * step
    frames_at, ratios = envelope.renewals(x, sr, centers)
    low_drum = role in {"kick", "tom"}
    stamps = (
        drum_edge.refine(x, sr, role, frames_at, centers) if low_drum else frames_at
    )
    if role == "tom":
        frames_at, ratios, stamps = (
            frames_at[admitted],
            ratios[admitted],
            stamps[admitted],
        )
    previous = reliable = -sr
    last_strength = 0.0
    pending = None
    for j, relative, jump, local, ratio, refined in zip(
        selected, contrasts[admitted], jumps, frames_at, ratios, stamps, strict=True
    ):
        stamp = int(refined)
        # Recent loud tails require stronger evidence to retrigger.
        dt = (local - previous) / sr
        minimum = 1.32 + 0.45 * max(0.0, 1 - dt / 0.055)
        if dt < 0.011:
            continue
        weak = ratio < minimum or jump < 0.40
        # Use secondary evidence only for nearby snare strokes. A recovered
        # stroke may protect an ornament, never become an editable anchor.
        confidence = min(
            0.99,
            0.23 * min(relative / 2.6, 1.0)
            + 0.42 * min(ratio / 2.5, 1.0)
            + 0.35 * jump,
        )
        if (
            low_drum
            and last_strength
            and local - reliable < 0.14 * sr
            and relative > 5
            and jump > 0.15
        ):
            center = int((j + 7) * step)
            edge = drum_tail.contact(x, sr, center)
            if edge is not None:
                if weak or abs(stamp - edge) > sr * 0.004:
                    stamp = edge
                    confidence = onsets.NORMAL_CONFIDENCE
                weak = False
        if weak or confidence < onsets.NORMAL_CONFIDENCE:
            support = (
                role in {"snare", "drum"}
                and (local - reliable) < 0.083 * sr
                and relative >= 1.8
                and jump >= 0.32
                and ratio >= 1.22
                and envelope.confirms(x, sr, local)
            )
            if weak:
                hit = local if support else None
                if (
                    not support
                    and role == "snare"
                    and local - reliable < 0.11 * sr
                    and relative >= 1.9
                    and jump >= 0.24
                    and ratio >= 1.4
                ):
                    hit = envelope.shell_edge(x, sr, local)
                if hit is not None and hit - previous >= 0.011 * sr:
                    pending = Peak(
                        int(hit), float(strength[j]), onsets.NORMAL_CONFIDENCE
                    )
                continue
            if support:
                confidence = onsets.NORMAL_CONFIDENCE
        if (
            role == "snare"
            and onsets.NORMAL_CONFIDENCE <= confidence < 0.72
            and local - reliable > 0.25 * sr
            and relative < 3.0
            and envelope.fluctuation(x, sr, local)
        ):
            confidence = 0.60
        # A secondary snare observation must never displace a primary hit.
        if pending is not None:
            if local - pending.frame >= sr * 0.011:
                yield pending
            pending = None
        tail = (
            low_drum
            and bool(last_strength)
            and drum_tail.uncertain(
                x, sr, reliable, local, strength[j] / last_strength, relative
            )
        )
        if not tail and confidence >= 0.80:
            reliable = local
            last_strength = float(strength[j])
        if not tail:
            previous = local
        # When the take-wide relative gate would remove a soft snare,
        # retain a pronounced broadband renewal as protected evidence only.
        confirmed = (
            role == "snare"
            and 0.80 <= confidence < 0.88
            and relative >= 2.6
            and ratio >= 2.5
            and jump >= 0.55
            and envelope.confirms(x, sr, local)
        )
        yield Peak(
            int(stamp), float(strength[j]), float(confidence), tail, confirmed=confirmed
        )
    if pending is not None:
        yield pending


def _merge_heads(direct, heads, sr):
    """Merge after the take-wide gate. Keep strong attacks at their original samples."""
    if not heads:
        return direct
    points = [e.sample for e in direct]
    merged = direct.copy()
    for hit in heads:
        lo = bisect_right(points, hit.sample - 0.011 * sr)
        hi = bisect_left(points, hit.sample + 0.011 * sr)
        if lo == hi:
            merged.append(hit)
        elif hi - lo == 1 and merged[lo] is direct[lo]:
            old = direct[lo]
            lag = old.sample - hit.sample
            # A low-confidence edge may be the later wire, several ms
            # behind the head. Never break a cluster at its trailing edge.
            if (
                old.confidence < 0.8
                and (
                    (
                        old.confidence < onsets.NORMAL_CONFIDENCE
                        and abs(lag) <= 0.004 * sr
                    )
                    or 0.005 * sr < lag < 0.010 * sr
                )
                and (hi == len(points) or points[hi] - old.sample > 0.083 * sr)
                and (lo == 0 or lag >= 0 or old.sample - points[lo - 1] > 0.083 * sr)
            ):
                merged[lo] = hit
    return sorted(merged, key=lambda e: e.sample)


def candidates(peaks, sr, role, source):
    # Secondary head evidence cannot change the threshold for a primary.
    primary = [p for p in peaks if not p.head]
    if not primary:
        return []
    top = float(np.percentile([p.strength for p in primary], 97))
    strongest = max(p.power for p in primary)
    heads = []
    direct = []
    tails = []
    for frame, v, confidence, tail, power, confirmed, head in peaks:
        score = confidence
        if v < 0.16 * top:
            if score < 0.88:
                if not (confirmed or head) or v < 0.08 * top:
                    continue
                score = onsets.NORMAL_CONFIDENCE
            # A large rise from a silent floor can still be faint spill.
            # Preserve such evidence for editing without promoting a low-drum vote.
            if role in {"kick", "tom"}:
                score = min(score, 0.59)
        # A sparse PCM tail can have a near-infinite rise from digital
        # zero. Retain it for splice protection without a normal drum vote.
        fading = (
            role == "snare" and 0 < power < strongest * 1e-4 and v < top * 0.1
        ) or (0 < power < strongest * 1e-5 and v < top * 0.05)
        if tail or fading:
            score = min(0.5, score)
        event = onsets.OnsetEvent(
            frame,
            role,
            v / top,
            score,
            1.0 + 5 * (1 - score),
            (source,),
            "tail" if tail or fading else None,
            True,
            score >= 0.8,
            power,
        )
        if head:
            if not fading:
                heads.append(event)
        elif tail or fading:
            tails.append(event)
        else:
            direct.append(event)
    direct.sort(key=lambda e: e.sample)
    direct = _merge_heads(direct, heads, sr)
    return sorted(articulation.classify(direct, sr) + tails, key=lambda e: e.sample)
