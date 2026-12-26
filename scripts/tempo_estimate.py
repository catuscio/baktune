"""A bounded local pulse check. It never groups tracks or places a downbeat."""

from dataclasses import dataclass
from itertools import islice

import numpy as np
from scipy.ndimage import gaussian_filter1d

from analyze import events
from core.downbeat import advise
from core.pulse import alternatives, competing, flux_pairs, metrical_choice
from core.tracks import suggest_role
from models import runtime
from studio import audio_io
from timing_map import SongGrid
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
    def status(self):
        if not self.candidates:
            return "unknown"
        if self.evidence and self.evidence.get("status") in (
            "half_double",
            "different",
        ):
            return "conflicted"
        return "suggested" if len(self.candidates) == 1 else "ambiguous"

    @property
    def bpm(self):
        """The only tempo that may prefill a draft without musician input."""
        return self.candidates[0] if self.status == "suggested" else None

    def summary(self):
        return {
            "status": self.status,
            "bpm": self.bpm,
            **(
                {"downbeat_advice": self.downbeat} if self.downbeat and self.bpm else {}
            ),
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


def _window(index, tracks, start, width, passages, kits=None):
    attacks, beat = [], []
    kit = {}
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
        if hits and role in {"kick", "snare"}:
            kit.setdefault(role, hits)
        attacks.extend(hits)
        if role in _BEAT:
            beat.extend(hits)
    if kits is not None and "kick" in kit and "snare" in kit:
        kits.append((kit["kick"], kit["snare"]))
    # A steady eighth-note hat alone can suggest both 120 and 80 BPM.
    # Keep independent evidence from the kick and snare when available.
    combined = _scores(attacks)
    if combined is not None and beat and len(beat) < len(attacks):
        anchor = _scores(beat)
        if anchor is not None and anchor.max() >= 0.32:
            return (combined + anchor) / 2
    return combined


def _candidates(windows):
    return _primary_candidates(windows) or alternatives(windows, _BPMS)


def _primary_candidates(windows):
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
    if not result or not (pulse := result.get("bpm")):
        return result
    if len(tempos) == 2 and result.get("status") == "agree":
        # Tell the musician which existing reading is close to the model.
        # Never reorder the pair or let the match resolve an octave dispute.
        matches = [t for t in tempos if abs(pulse - t) <= 0.03 * t]
        if len(matches) == 1:
            result = {**result, "matching_candidate": matches[0]}
    if any(
        abs(pulse - scale * t) <= 0.03 * scale * t for t in tempos for scale in (0.5, 2)
    ):
        result = {**result, "status": "half_double"}
    return result


def attach_beats(result, path, bpm, window=None, *, first_bar=None):
    start, end = window or (0, result["frames"])
    rate = result["sample_rate"]
    # Only compare a single model pulse to a single mapped quarter-note rate.
    # The worker reads at most the first minute of this half-open interval.
    tempos = (bpm,)
    config = result.get("config", {})
    if len(config.get("tempoChanges", ())) > 1:
        grid = SongGrid(
            config["tempoChanges"],
            rate,
            config.get("downbeatFrame", 0),
            result["frames"],
        )
        # Event detection reads an extra pickup before the requested bars.
        # Keep the previous tempo out of the beat comparison at a change.
        if (
            first_bar is not None
            and first_bar > 1
            and float(grid.measure(first_bar - 1)[4])
            != float(grid.measure(first_bar)[4])
        ):
            start = max(start, grid.sample(first_bar))
        rates = set()
        for bar in grid.bars:
            frame = grid.sample(bar)
            if frame >= min(end, start + 60 * rate):
                break
            if frame <= start:
                rates.clear()
            rates.add(float(grid.points[bar][0]))
        tempos = tuple(rates) if len(rates) == 1 else ()
    advice = beat_advice(path, rate, start, end - start, tempos)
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
    kits = []
    for i in range(count):
        start = (i + 0.5) * duration / count - width / 2
        score = _window(index, tracks, start, width, passages, kits)
        if score is not None:
            windows.append(score)
    keys = tuple(key for key, _, _ in tracks)
    tempos = _candidates(windows)
    missing = not tempos
    if len(tempos) == 1:
        pulse = tempos[0]
        tempos = (
            ()
            if competing(passages, pulse)
            else metrical_choice(windows, passages, _BPMS, pulse)
        )
    key, role, info = tracks[0]
    length = min(info.frames, round(width * info.samplerate))
    try:
        if not tempos and len(tracks) == 1 and role in ("guitar", "rhythm", "bass"):
            tempos = flux_pairs(index.resolve(key), info, windows, _scores, _BPMS)
        elif missing and len(tracks) == 1 and role == "drum":
            # Do not reopen a singleton already vetoed by a competing clock.
            tempos = flux_pairs(
                index.resolve(key), info, windows, _scores, _BPMS, drums=True
            )
            if tempos and competing(passages, tempos[0]):
                tempos = ()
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
    result = Estimate(tempos, keys, evidence)
    if result.bpm is None:
        return result
    return Estimate(tempos, keys, evidence, advise(passages, tempos, kits=kits))
