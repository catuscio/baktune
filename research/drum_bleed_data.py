"""Build feature-only training shards from pinned CC BY sources. See drum_bleed.md."""

import argparse
import hashlib
import json
import tempfile
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import numpy as np
from kit_articulations import HATS, render, schedules
from kit_balance import bank
from scipy.io import wavfile
from scipy.signal import fftconvolve, lfilter

from analyze import onset_events
from core import fusion, mic_balance
from core.onsets import NORMAL_CONFIDENCE
from models import drum_bleed, registry
from studio import audio_io

ROLES = ("kick", "snare", "hat")


def _role(part):
    return "hat" if part in HATS else part


def _mix(samples, notes, rate, variation, rng):
    """Change preamp balance, dynamics, leakage, room response and noise."""
    if not variation:
        return render(notes, samples, rate, rng)
    gains = rng.uniform(-5, 5, len(samples))
    spill = 10 ** (rng.uniform(-10, 5) / 20) if variation != 3 else 0
    altered = {}
    for gain, (part, strikes) in zip(gains, samples.items(), strict=True):
        altered[part] = []
        for level, lead, samples_ in strikes:
            y = samples_ * 10 ** (gain / 20)
            for i, role in enumerate(ROLES):
                if role != _role(part):
                    y[i] *= spill
            altered[part].append((level, lead, y))
    if variation == 2:
        notes = [
            (
                t,
                r,
                int(np.clip(v * rng.uniform(0.55, 1.4) + rng.uniform(-10, 10), 4, 127)),
            )
            for t, r, v in notes
        ]
    x, truth = render(notes, altered, rate, rng)
    x = x.astype("f")
    for y in x:
        gain = 10 ** (rng.uniform(-7, 7) / 20)
        tilt = rng.uniform(-0.35, 0.55)
        y[:] = gain * lfilter([1, -tilt], [1, 0.12 * tilt], y)
        if variation == 2:
            length = round(rng.uniform(0.03, 0.3) * rate)
            h = rng.normal(size=length) * np.exp(-6 * np.arange(length) / length)
            h[: round(0.004 * rate)] = 0
            h *= 0.21 / np.linalg.norm(h)
            h[0] = 1
            y[:] = fftconvolve(y, h)[: len(y)]
        if variation != 3:
            noise = rng.normal(size=len(y))
            y[:] += noise * np.sqrt(np.mean(y**2)) * 10 ** (-rng.uniform(35, 55) / 20)
    if variation == 1 and rng.random() < 0.5:
        scale = np.maximum(1, np.max(abs(x), axis=1, keepdims=True))
        x = np.tanh(x / scale * rng.uniform(1.2, 3))
    return np.rint(x / np.max(abs(x)) * 28000).astype("<i2"), truth


def _match(events, roles, truth, rate):
    """One-to-one chronological matching in frames, within 20 ms per voice."""
    positive = np.zeros(len(events), dtype=bool)
    limit = round(0.020 * rate)
    for i, role in enumerate(ROLES):
        times = [t for t, r, _ in truth if _role(r) == role]
        j = 0
        for k in np.flatnonzero(roles == i):
            t = events[k].sample
            while j < len(times) and times[j] < t - limit:
                j += 1
            if j < len(times) and times[j] <= t + limit:
                positive[k] = True
                j += 1
    return positive


def _extract(x, truth, rate, folder):
    paths = {}
    for role, wave in zip(ROLES, x, strict=True):
        path = folder / (role + ".wav")
        wavfile.write(path, rate, wave)
        paths[role + "1"] = path
    groups = {tag: onset_events(p, tag[:-1]) for tag, p in paths.items()}
    width = round(0.024 * rate)
    # Learn from the detector input to the optional model. The final
    # off-axis veto runs *after* inference and cannot supply training labels.
    with patch.object(
        mic_balance,
        "_off_axis",
        side_effect=lambda _p, _s, _i, mask: np.zeros_like(mask),
    ):
        candidates = fusion.fuse(groups, paths, rate)
    events = [
        e
        for _, e in candidates
        if e.confidence >= NORMAL_CONFIDENCE and width <= e.sample <= x.shape[1] - width
    ]
    if not events:
        return np.empty((0, drum_bleed.WIDTH), dtype="f"), np.empty(0, dtype=bool)
    roles = np.array([ROLES.index(e.instrument) for e in events])
    with ExitStack() as stack:
        mics = [stack.enter_context(audio_io.reader(p)) for p in paths.values()]
        frame = np.array([e.sample for e in events])
        energy = mic_balance._energy(mics, frame, rate)
    rows = drum_bleed.observations(events, roles, rate)
    return drum_bleed.features(rows, *energy), _match(events, roles, truth, rate)


def prepare(args, split, variation):
    args.split = split
    rate, samples = bank(args)
    name = f"{args.kit}-{split}-{variation}"
    rng = np.random.default_rng(4201700 + variation if variation else 803341)
    features, labels = [], []
    digest = hashlib.sha256()
    with tempfile.TemporaryDirectory() as tmp:
        for notes, _ in schedules(args.midi, split):
            x, truth = _mix(samples, notes, rate, variation, rng)
            digest.update(x.tobytes())
            digest.update(json.dumps(truth).encode())
            data, target = _extract(x, truth, rate, Path(tmp))
            features.append(data)
            labels.append(target)
    rows = np.vstack(features)
    y = np.concatenate(labels)
    source = digest.hexdigest()
    data_hash = hashlib.sha256(rows.tobytes() + y.tobytes()).hexdigest()
    np.savez(args.output / name, x=rows, y=y, source=source, takes=len(features))
    print(name, len(features), len(rows), y.sum(), source, data_hash, flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kit", required=True, choices=("drs", "mul", "cro", "aasi"))
    p.add_argument("--samples", type=Path, required=True)
    p.add_argument("--midi", type=Path, required=True)
    p.add_argument("--more", type=Path)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.kit in ("drs", "mul") and not args.more:
        p.error("Need --more for DRS and Muldjord.")
    if registry.active():
        p.error("Use an empty temporary HOME with all analysis packs off.")
    args.output.mkdir(parents=True, exist_ok=True)
    # Each of these three names selects only GMD's official train partition.
    for split in ("dev", "test", "reserve"):
        if args.kit != "cro" or split != "dev":
            prepare(args, split, 0)
    for variation in (1, 2, 3):
        prepare(args, "test", variation)


if __name__ == "__main__":
    main()
