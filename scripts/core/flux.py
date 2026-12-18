"""Independent short-window broad attack evidence at long-window peaks."""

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


def evidence(x, step, sr, low, high, strength, peaks):
    # Compare against the local background, clipping isolated accents' influence.
    avg = uniform_filter1d(strength, 101)
    floor = uniform_filter1d(np.minimum(strength, avg * 1.5), 101)
    contrast = strength[peaks] / (floor[peaks] + 1e-6)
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
    increase = np.maximum(new - old, 0).sum(axis=1) / (new.sum(axis=1) + 1e-7)
    return contrast, increase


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
    contrasts, jumps = evidence(x, step, sr, low, high, strength, indices)
    centers = (indices + 7) * step
    frames_at, ratios = envelope.renewals(x, sr, centers)
    low_drum = role in {"kick", "tom"}
    stamps = (
        drum_edge.refine(x, sr, role, frames_at, centers) if low_drum else frames_at
    )
    previous = reliable = -sr
    last_strength = 0.0
    pending = None
    for j, relative, jump, local, ratio, refined in zip(
        indices, contrasts, jumps, frames_at, ratios, stamps, strict=True
    ):
        stamp = int(refined)
        # Recent loud tails require stronger evidence to retrigger.
        dt = (local - previous) / sr
        minimum = 1.32 + 0.45 * max(0.0, 1 - dt / 0.055)
        if dt < 0.011 or relative < 1.42:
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
                if support:
                    pending = Peak(
                        int(local), float(strength[j]), onsets.NORMAL_CONFIDENCE
                    )
                continue
            if support:
                confidence = onsets.NORMAL_CONFIDENCE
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
        yield Peak(int(stamp), float(strength[j]), float(confidence), tail)
    if pending is not None:
        yield pending


def candidates(peaks, sr, role, source):
    if not peaks:
        return []
    top = float(np.percentile([p.strength for p in peaks], 97))
    direct = []
    tails = []
    for frame, v, confidence, tail, power in peaks:
        score = confidence
        if v < 0.16 * top:
            if score < 0.88:
                continue
            # A large rise from a silent floor can still be faint spill.
            # Preserve such evidence for editing without promoting a low-drum vote.
            if role in {"kick", "tom"}:
                score = min(score, 0.59)
        if tail:
            score = min(0.5, score)
        event = onsets.OnsetEvent(
            frame,
            role,
            v / top,
            score,
            1.0 + 5 * (1 - score),
            (source,),
            "tail" if tail else None,
            True,
            score >= 0.8,
            power,
        )
        (tails if tail else direct).append(event)
    direct.sort(key=lambda e: e.sample)
    return sorted(articulation.classify(direct, sr) + tails, key=lambda e: e.sample)
