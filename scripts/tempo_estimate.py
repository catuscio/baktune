"""A bounded local pulse check. It never groups tracks or places a downbeat."""

from dataclasses import dataclass
from itertools import islice

import numpy as np
from scipy.ndimage import gaussian_filter1d

from analyze import events
from core.downbeat import advise
from core.tracks import suggest_role
from models import runtime
from studio import audio_io
from track_index import identity

# Prefer independent rhythmic parts to repeated close mics, even beyond page 1.
_BEAT = ("kick", "snare", "drum")
_ORDER = (*_BEAT, "bass", "rhythm", "guitar", "oh", "hat", "ride", "other")
_BPMS = np.arange(500, 2001) / 10


@dataclass(frozen=True)
class Estimate:
    candidates: tuple[float, ...] = ()
    sources: tuple[str, ...] = ()

    evidence: dict | None = None
    downbeat: dict | None = None

    @property
    def bpm(self):
        return self.candidates[0] if len(self.candidates) == 1 else None

    def summary(self):
        return {
            "status": "suggested"
            if self.bpm
            else "ambiguous"
            if self.candidates
            else "unknown",
            "bpm": self.bpm,
            **({"downbeat_advice": self.downbeat} if self.downbeat else {}),
            "candidates": list(self.candidates),
            **({"model_evidence": {"beats": self.evidence}} if self.evidence else {}),
        }


def _recordings(index):
    roles = {}
    ranked = []
    for path in index.files():
        role = suggest_role(path.stem)
        priority = _ORDER.index(role) if role in _ORDER else len(_ORDER)
        rank = roles.get(role, 0)
        roles[role] = rank + 1
        ranked.append((rank, priority, path, role))
    for _, _, path, role in sorted(ranked):
        try:
            key = identity(path)
            if index.known.setdefault(key, path) != path:
                continue
            info = audio_io.info(index.resolve(key))
            if (
                info.channels in (1, 2)
                and 22050 <= info.samplerate <= 384000
                and info.duration >= 5
            ):
                yield key, role, info
        except (OSError, ValueError, RuntimeError):
            continue


def _scores(attacks):
    # A strike arriving on several microphones contributes once. Keep the
    # strongest onset within 40 ms and retain timing at millisecond resolution.
    times = []
    for at, weight in sorted(attacks):
        if not times or at - times[-1][0] > 0.04:
            times.append((at, weight))
        elif weight > times[-1][1]:
            times[-1] = (at, weight)
    if len(times) < 7 or times[-1][0] - times[0][0] < 4:
        return None
    t, level = np.array(times).T
    level = np.minimum(1, level)
    # Weighted onset autocorrelation, smoothed for human timing variation.
    i, j = np.triu_indices(len(t), 1)
    lags = np.rint(1000 * (t[j] - t[i])).astype(int)
    hist = np.bincount(lags, weights=level[i] * level[j], minlength=lags.max() + 81)
    corr = gaussian_filter1d(hist, 20, mode="constant")
    corr *= 20 * np.sqrt(2 * np.pi) / (level @ level)
    # Look for repeated support across several beats. Penalize longer periods
    # slightly so a pulse on every beat beats every second or third beat.
    steps = np.arange(1, 9)[:, None]
    support = np.interp(steps * 60000 / _BPMS, np.arange(len(corr)), corr, right=0)
    return np.average(support, axis=0, weights=1 / np.sqrt(steps[:, 0]))


def _window(index, tracks, start, width, passages):
    attacks, beat = [], []
    for key, role, info in tracks:
        begin = round(start * info.samplerate)
        end = round((start + width) * info.samplerate)
        try:
            hits = events(
                index.resolve(key), role, window=(begin, end), purpose="tempo"
            )
        except (OSError, ValueError, RuntimeError):
            continue
        # Avoid treating isolated backbeats and cymbal subdivisions as bar ones.
        if hits and role not in {"snare", "bottom", "hat", "ride", "oh", "room"}:
            passages.append(hits)
        attacks.extend(hits)
        if role in _BEAT:
            beat.extend(hits)
    # A steady eighth-note hat alone can suggest both 120 and 80 BPM.
    # Keep independent evidence from the kick and snare when available.
    combined = _scores(attacks)
    if combined is not None and beat and len(beat) < len(attacks):
        anchor = _scores(beat)
        if anchor is not None and anchor.max() >= 0.32:
            return (combined + anchor) / 2
    return combined


def _candidates(windows):
    if not windows:
        return ()
    scores = np.mean(windows, axis=0)
    best = int(scores.argmax())
    bpm = _BPMS[best]
    # Reject weak, aperiodic and changing performances. Related half/double
    # pulses are a musical choice. Do not equate a pulse with a meter.
    ratio = _BPMS / bpm
    unrelated = np.min(np.abs(ratio[:, None] / [0.5, 1, 2] - 1), axis=1) > 0.03
    if (
        scores[best] < 0.32
        or scores[best] < 2 * np.median(scores)
        or scores[unrelated].max() >= 0.90 * scores[best]
        or any(unrelated[w.argmax()] and w.max() > 0.32 for w in windows)
    ):
        return ()
    pulse = float(round(bpm) if abs(round(bpm) - bpm) <= 0.15 else bpm)
    other = pulse * 2 if pulse < 100 else pulse / 2
    if 65 <= other <= 165:
        return (pulse, other)
    return (pulse,)


def beat_advice(path, rate, start, count, tempos):
    """Retain a metrical ambiguity even when ML agrees with one alternative."""
    result = runtime.beats(path, rate, start, count, tempos)
    if (
        result
        and (pulse := result.get("bpm"))
        and any(
            abs(pulse - scale * t) <= 0.03 * scale * t
            for t in tempos
            for scale in (0.5, 2)
        )
    ):
        result = {**result, "status": "half_double"}
    return result


def attach_beats(result, path, bpm, window=None):
    start, end = window or (0, result["frames"])
    advice = beat_advice(path, result["sample_rate"], start, end - start, (bpm,))
    if advice:
        result.setdefault("model_evidence", {})["beats"] = advice
        if advice["status"] == "dsp_fallback":
            result["warnings"].append("Beat model unavailable. Using DSP.")


def estimate(index):
    """Sample up to three 16-second passages, without reading a whole long song."""
    tracks = list(islice(_recordings(index), 6))
    if not tracks:
        return Estimate()
    duration = float(np.median([info.duration for _, _, info in tracks]))
    width = min(duration, 16)
    count = min(3, int(duration // width))
    windows = []
    passages = []
    for i in range(count):
        start = (i + 0.5) * duration / count - width / 2
        score = _window(index, tracks, start, width, passages)
        if score is not None:
            windows.append(score)
    keys = tuple(key for key, _, _ in tracks)
    tempos = _candidates(windows)
    key, _, info = tracks[0]
    length = min(info.frames, round(width * info.samplerate))
    try:
        evidence = beat_advice(
            index.resolve(key),
            info.samplerate,
            (info.frames - length) // 2,
            length,
            tempos,
        )
        if evidence:
            evidence["source"] = key
        for key in keys:
            index.resolve(key)
    except (ValueError, OSError):
        return Estimate()
    # An octave dispute is a prompt to ask the musician, never a grid anchor.
    conflict = evidence and evidence.get("status") in ("half_double", "different")
    cue = None if conflict else advise(passages, tempos)
    return Estimate(tempos, keys, evidence, cue)
