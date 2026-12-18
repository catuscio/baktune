"""Optional aggregate-only IDMT development diagnostics, no recording writes."""

import io
import json
import os
import subprocess
import sys
import tarfile
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from onset_holdout import BASE, ROOT
from scipy.ndimage import uniform_filter1d
from scipy.signal import find_peaks
from strings_transfer import tracks

from evaluate_onsets import metrics
from performance_analysis import _measure
from studio import audio_io


def regularity(labels, observations):
    """Diagnostics only. Never provide annotation timing to a detector."""
    times = np.sort(labels) * 1000
    middle = len(times) // 2
    train = times[:middle]
    test = times[middle:]
    periods = np.arange(95, 350, 0.01)
    errors = abs(train[:, None] - periods * np.rint(train[:, None] / periods))
    first = periods[np.argmax((errors < 1).sum(axis=0))]
    units = np.rint(train / first)
    period = np.median(train[units > 0] / units[units > 0])
    estimates = np.asarray(observations) * 1000
    matched = estimates[estimates >= test[0]]

    def measure(points):
        return np.sum(abs(points - period * np.rint(points / period)) < 1), len(points)

    return measure(test), measure(matched)


def cues(y, rate, positions):
    """Alternative acoustic clocks measured without interpolation to any grid."""
    hop = round(rate * 0.001)
    n = len(y) // hop
    block = y[: n * hop].reshape(-1, hop)
    edge = np.diff(block, axis=1)
    body = np.sqrt(np.mean(block**2, axis=1))
    contact = np.sqrt(np.mean(edge**2, axis=1))
    centers = np.asarray(positions)
    votes = [centers]
    for name, curve, scale in (
        ("body", body, 16),
        ("contact", contact, 6),
        ("broad", contact, 24),
    ):
        envelope = uniform_filter1d(curve, scale)
        rise = envelope[scale:] - envelope[:-scale]
        peaks = find_peaks(rise, distance=20, height=0)[0]
        samples = (peaks + scale // 2) * hop
        adjusted = []
        for point in positions:
            local = samples[abs(samples - point) < 0.018 * rate]
            adjusted.append(
                int(local[np.argmin(abs(local - point))]) if len(local) else point
            )
        votes.append(np.array(adjusted))
        yield name, adjusted
    yield "consensus", np.rint(np.median(votes, axis=0)).astype(int)
    # Detect a sustained already-active boundary. This is a censored start,
    # never evidence that the note's true attack happened at frame zero.
    boundary = len(body) >= 30 and body[:5].mean() > 0.15 * np.percentile(body, 90)
    if boundary and (not len(positions) or positions[0] > rate * 0.05):
        yield "boundary", [0, *positions]
    else:
        yield "boundary", positions


def clock(positions, rate):
    """Grid diagnostic. Derived only from detections; never an edit position."""
    times = np.asarray(positions) / rate
    if len(times) < 8:
        return times
    periods = np.arange(0.10, 0.36, 0.00002)
    coherence = np.exp(2j * np.pi * times[:, None] / periods).mean(axis=0)
    i = np.argmax(abs(coherence))
    if abs(coherence[i]) < 0.38:
        return times
    phase = np.angle(coherence[i]) / (2 * np.pi)
    nearest = (np.round(times / periods[i] - phase) + phase) * periods[i]
    return np.where(abs(nearest - times) < 0.05, nearest, times)


def samples(root):
    if root == "synthetic":
        # The pinned snapshot has no waveform refinement helper. Load the generator only.
        sys.path.append(str(ROOT / "scripts"))
        from bass_overlap import synth

        for key in (
            "isolated",
            "release",
            "overlap",
            "noise",
            "effects",
            "noise-effects",
        ):
            for i in range(8):
                x, rate, t = synth(700031 + i, (24000, 44100, 48000)[i % 3], key)
                yield x, rate, t
        return
    for label, _, _, wav, truth in tracks(Path(root), None):
        if label != "bass":
            break
        x, rate = audio_io.read(io.BytesIO(wav), always_2d=True)
        yield x[:, 0], rate, truth, wav


def previous(root):
    """Use the pinned baseline on the same recordings in a separate process."""
    with TemporaryDirectory() as tmp:
        archive = subprocess.check_output(
            ["git", "archive", BASE, "scripts", "assets/player"], cwd=ROOT
        )
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(tmp, filter="data")
        return json.loads(
            subprocess.check_output(
                [sys.executable, __file__, root, "--previous"],
                env={**os.environ, "PYTHONPATH": str(Path(tmp) / "scripts")},
            )
        )


def positions_for(take):
    if len(take) == 3:
        from core.events import detect

        y, rate, _ = take
        return detect(y[:, None], rate, 100, 16, "finger")
    return _measure(io.BytesIO(take[-1]), 100, None, "bass", "finger")[0]


def run(root):
    from core.alignment import align

    legacy = previous(root)

    rows = defaultdict(list)
    checks = []
    for take, old in zip(samples(root), legacy, strict=True):
        y, rate, truth = take[:3]
        positions = positions_for(take)
        matched = align(positions, old, round(0.025 * rate))
        rows["old"].append((truth, [p / rate for p in old]))
        rows["paired"].append(
            (
                truth,
                [
                    p / rate
                    for p, m in zip(positions, matched, strict=True)
                    if m is not None
                ],
            )
        )
        rows["midpoint"].append(
            (
                truth,
                [
                    (p if m is None else (p + m) / 2) / rate
                    for p, m in zip(positions, matched, strict=True)
                ],
            )
        )
        times = (np.asarray(positions) / rate).tolist()
        rows["stream"].append((truth, times))
        if root != "synthetic":
            checks.append(regularity(truth, times))
        for label, points in cues(y, rate, positions):
            rows[label].append((truth, sorted((np.asarray(points) / rate).tolist())))
        rows["clock"].append((truth, sorted(clock(positions, rate).tolist())))
    if checks:
        print("label periodicity vs observed", np.sum(checks, axis=0))
    for label, pairs in rows.items():
        print(
            label,
            *[round(metrics(pairs, t)["f1"], 4) for t in (2, 5, 10, 30)],
        )
    # Blocked exploratory model selection. No take contributes to choosing
    # its own rule and the predicted clock is excluded from all choices.
    folds = np.array_split(np.arange(len(checks)), 4)
    if checks:
        selected = []
        for block in folds:

            def training_score(label, block=block):
                return metrics(
                    [pair for i, pair in enumerate(rows[label]) if i not in block], 5
                )["f1"]

            winner = max(
                (key for key in rows if key not in {"clock", "boundary"}),
                key=training_score,
            )
            test = [rows[winner][i] for i in block]
            selected.extend(test)
            print(
                "blocked",
                winner,
                metrics(test, 5)["f1"],
                metrics([rows["stream"][i] for i in block], 5)["f1"],
            )
        print("selected", metrics(selected, 5)["f1"])


if __name__ == "__main__":
    if "--previous" in sys.argv:
        print(json.dumps([positions_for(take) for take in samples(sys.argv[1])]))
    else:
        run(sys.argv[1])
