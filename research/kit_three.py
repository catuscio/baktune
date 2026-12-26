"""Three close mics with additional percussion from the same rooms. See kit_three.md."""

import argparse
import hashlib
import json
import tempfile
from collections import Counter, defaultdict
from dataclasses import replace
from importlib import import_module
from itertools import product
from pathlib import Path

import numpy as np
from kit_external import RATE, verify
from scipy.io import wavfile

from analyze import onset_events
from core.fusion import fuse
from core.onsets import select

ROLES = ("kick", "snare", "hat")
MICS = {
    "drs": ("Kdrum_front", "Snare_top", "Hihat"),
    "mul": ("KdrumR", "Snare_top", "Hihat"),
}
NAMES = {
    "drs": (
        "Kdrum_with_contact",
        "Snare",
        "Hihat_closed",
        "Tom1",
        "Ride_tip",
        "Ride_tip_bell",
        "Crash_right_tip",
        "Hihat_open",
        "Hihat_foot",
        "Hihat_closed_whisker",
    ),
    "mul": (
        "KdrumR",
        "Snare",
        "HihatClosed",
        "Tom1",
        "RideL",
        "RideLBell",
        "CrashR",
        "HihatOpen",
    ),
}
TARGETS = (*ROLES, "tom", "ride", "bell", "crash", "open", "foot", "brush")
DIGESTS = {
    "drs": "a0b4361e0c4ac7601cc03261b38a05ad99d538c55866c19dcc27a69983604902",
    "mul": "0dd3fb547f343095b22a6df564e887b1ad10a216b4394de8f6878ec8fbc23deb",
    "more": "aea9471fdcf762aadd832935848f347b2943863fae9b16f8a7896048cedc6168",
}
WIDTH = round(0.58 * RATE)


def bank(kit, main, more, test):
    sf = import_module("soundfile")

    out = {}
    for index, name in enumerate(NAMES[kit]):
        root = main if index < 4 else more
        samples = []
        for path in sorted(root.glob(f"*-{name}-Snare_top.flac")):
            rows = []
            for mic in MICS[kit]:
                y, sr = sf.read(path.with_name(path.name.replace("Snare_top", mic)))
                if sr != RATE or y.ndim != 1:
                    raise ValueError("Expected mono 44.1 kHz")
                rows.append(y)
            a = np.stack(rows)
            direct = abs(a[min(index, 2)]) if index != 3 else np.max(abs(a), axis=0)
            start = int(np.argmax(direct >= 0.1 * direct.max()))
            if len(direct) - start >= 0.024 * RATE:
                samples.append((direct.max(), start, a))
        values = sorted(samples, key=lambda x: x[0])[int(test) :: 2]
        if not values:
            raise ValueError(f"Missing {name}")
        out[TARGETS[index]] = values
    return out


def scene(samples, rng, layout):
    # Pairs differ only in the extra hat. Several sound sources lack a dedicated mic.
    hats = [k for k in ("hat", "open", "foot", "brush") if k in samples]
    cases = list(
        product(
            ("snare", "kick", "tom", "ride", "bell", "crash"),
            hats,
            (-4, 0, 4),
            (1.0, 0.125),
        )
    )
    rng.shuffle(cases)
    plans = []
    for source, hat, lag, gain in cases:
        a = samples[source][rng.integers(len(samples[source]))]
        b = samples[hat][rng.integers(len(samples[hat]))]
        level = rng.uniform(0.4, 1.0)
        plans.extend(
            [(source, hat, lag, gain, a, b, level, active) for active in (True, False)]
        )
    rng.shuffle(plans)
    base = 12
    tracks = np.zeros((3, WIDTH * (len(plans) + base)), dtype=np.float32)

    def add(t, sample, scale):
        _, lead, y = sample
        i = t - lead
        if i < 0:
            raise ValueError("Unexpected pre-roll")
        # Retain real tails into following trials.
        n = min(y.shape[1], tracks.shape[1] - i)
        tracks[:, i : i + n] += scale * y[:, :n]

    for i in range(base):
        add(i * WIDTH + WIDTH // 3, samples["hat"][-1], rng.uniform(0.35, 1.0))
    labels = []
    for i, (src, hat, lag, gain, a, b, level, active) in enumerate(plans, start=base):
        t = i * WIDTH + WIDTH // 3
        target = t + round(lag * RATE / 1000)
        quiet = gain < 1
        source_gain, hat_gain = level, gain
        if layout == "balanced":
            # Expose interleaved ride and bell attacks even in a quiet hat part.
            # Match the leader and the calibration pulse at the receiver.
            target_peak = samples["hat"][-1][0]
            source_gain *= target_peak / np.max(abs(a[2][2]))
            hat_gain *= target_peak / np.max(abs(b[2][2]))
        add(t, a, source_gain)
        if active:
            add(target, b, hat_gain)
        labels.append((target, src, hat, quiet, active))
    if layout == "crowded":
        lag = round(0.001 * RATE)
        bleed = tracks.sum(axis=0)
        tracks[:, lag:] += 0.20 * (bleed[:-lag] - tracks[:, :-lag])
    tracks *= 10 ** (rng.uniform(-4, 4, (3, 1)) / 20)
    return np.rint(tracks * 28000 / np.max(abs(tracks))).astype("<i2"), labels


def alternative_guards(x, events):
    """Offline ablation on this three-mic fixture only, 44.1 kHz."""
    observed = []
    decisions = {name: list(events) for name in ("spatial", "bands", "arrival")}
    for i, e in enumerate(events):
        t = e.sample
        if t < 265 or t + 1058 > x.shape[1]:
            continue
        waves = x[[2, 0, 1], t - 265 : t + 1058].astype(np.float64) / 32768
        contact = waves[:, 265:]
        power = abs(np.fft.rfft(contact * np.hanning(1058))) ** 2
        high = power[:, 108:].sum(axis=1)
        if high[0] < 0.20 * power[0].sum():
            continue
        rel = 10 * np.log10((high[0] + 1e-15) / (high[1:] + 1e-15))
        # Strong local hat energy in a short sub-band can reveal a quiet
        # independent contact beneath the competing cymbal.
        frames = waves[:, :1320].reshape(3, 15, 88)
        band_power = abs(np.fft.rfft(frames * np.hanning(88))) ** 2
        band_power = band_power[:, :, 8:40].reshape(3, 15, 4, 8).sum(axis=3)
        active = band_power[0] > 0.03 * band_power[0].max()
        if not np.any(active):
            continue
        ratios = 10 * np.log10((band_power[0] + 1e-15) / (band_power[1:] + 1e-15))
        upper = np.percentile(ratios[:, active], 90, axis=1)
        # Require a peer's consistent temporal lead at multiple rise levels.
        edges = np.diff(waves, n=2, axis=1)[:, :1320].reshape(3, 60, 22)
        env = np.mean(edges**2, axis=2)
        lead = []
        for fraction in (0.05, 0.1, 0.2):
            starts = np.argmax(env > fraction * env.max(axis=1)[:, None], axis=1)
            lead.append(starts[0] - min(starts[1:]))
        observed.append((i, np.clip(rel, -60, 60), upper, min(lead)))
    if len(observed) < 20:
        return decisions
    paths = np.stack([p for _, p, _, _ in observed])
    direct = np.percentile(paths, 90, axis=0)
    if np.all(paths > direct - 4, axis=1).sum() < 5:
        return decisions
    for i, path, upper, lead in observed:
        if not events[i].editable or not np.all(path < direct - 12):
            continue
        if np.count_nonzero(np.all(abs(paths - path) < 2.5, axis=1)) < 3:
            continue
        guarded = replace(events[i], protected=True, editable=False)
        decisions["spatial"][i] = guarded
        if np.all(upper < direct - 10):
            decisions["bands"][i] = guarded
            if lead >= 8:
                decisions["arrival"][i] = guarded
    return decisions


def markers(x, folder):
    paths = {}
    groups = {}
    for role, channel in zip(ROLES, x, strict=True):
        tag = role + "1"
        path = folder / (tag + ".wav")
        wavfile.write(path, RATE, channel)
        paths[tag] = path
        groups[tag] = onset_events(path, role)
    events = [e for tag, e in fuse(groups, paths, RATE) if tag == "hat1"]
    return select(events, "normal")


def run(args):
    for key, digest in DIGESTS.items():
        verify(getattr(args, key).glob("*.flac"), digest)
    test = args.split == "test"
    totals = defaultdict(lambda: defaultdict(Counter))
    digest = hashlib.sha256()
    with tempfile.TemporaryDirectory() as tmp:
        for kit in MICS:
            samples = bank(kit, getattr(args, kit), args.more, test)
            for layout in ("original", "crowded", "balanced"):
                x, labels = scene(
                    samples, np.random.default_rng(17327 if test else 1811), layout
                )
                digest.update(x.tobytes())
                digest.update(json.dumps(labels).encode())
                events = markers(x, Path(tmp))
                arms = {"engine": events, **alternative_guards(x, events)}
                for arm, events in arms.items():
                    for t, src, hat, quiet, active in labels:
                        near = [
                            e
                            for e in events
                            if abs(e.sample - t) <= round(0.005 * RATE)
                        ]
                        bucket = "present" if active else "absent"
                        for category in (
                            "all",
                            kit,
                            layout,
                            src,
                            hat,
                            "weak" if quiet else "full",
                        ):
                            counts = totals[arm][f"{category}/{bucket}"]
                            counts["labels"] += 1
                            counts["marked"] += int(bool(near))
                            counts["editable"] += int(any(e.editable for e in near))
                            counts["duplicates"] += max(0, len(near) - 1)
    return {"split": args.split, "input_sha256": digest.hexdigest(), "counts": totals}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in DIGESTS:
        p.add_argument("--" + key, type=Path, required=True)
    p.add_argument("--split", choices=["dev", "test"], required=True)
    print(json.dumps(run(p.parse_args()), indent=2, sort_keys=True))
