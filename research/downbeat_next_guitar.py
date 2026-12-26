"""Rejected harmonic-change downbeat probes on GuitarSet microphones."""

import argparse
import io
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from pulse_next import guitarset
from real_model_validation import labels
from scipy import fft, ndimage, signal

from studio import audio_io


def features(x, rate, beat):
    stride = max(1, rate // 5500)
    sr = rate / stride
    step = round(0.01 * sr)
    dt = step / sr
    data = signal.resample_poly(x, 1, stride, axis=0)
    width = 8 * step
    frames = np.lib.stride_tricks.sliding_window_view(data, width, axis=0)[::step]
    spec = np.abs(fft.rfft(frames * np.hanning(width).astype("f"))).mean(axis=1)[:, 5:]
    norm = np.sqrt(spec)
    rise = np.maximum(norm[3:] - norm[:-3], 0)
    flux = rise.mean(axis=1)
    low = rise[:, :16].mean(axis=1)
    idx = signal.find_peaks(flux, distance=7, prominence=0.7 * np.std(flux))[0]
    idx = idx[flux[idx] >= np.median(flux) + 0.35 * np.std(flux)]
    t = (idx + 5.5) * dt
    # cosine change in spectra around notes
    win = round(0.45 * beat / dt)
    smoothed = ndimage.uniform_filter1d(norm, size=win, axis=0)
    smoothed /= np.maximum(1e-8, np.linalg.norm(smoothed, axis=1, keepdims=True))
    before = smoothed[np.maximum(0, idx + 1 - win // 2 - 3)]
    after = smoothed[np.minimum(len(smoothed) - 1, idx + 1 + win // 2 + 3)]
    harm = 1 - (before * after).sum(axis=1)
    rows = [t, flux[idx], low[idx], harm]
    for length in (0.5, 1, 2, 4):
        win = round(length * beat / dt)
        # Sum across immediate neighboring windows and test spectral persistence
        cs = np.vstack([np.zeros_like(norm[0]), np.cumsum(norm, axis=0)])
        center = idx + 2
        before = cs[center] - cs[np.maximum(0, center - win)]
        after = cs[np.minimum(len(norm), center + win)] - cs[center]
        before /= np.maximum(1e-8, np.linalg.norm(before, axis=1, keepdims=True))
        after /= np.maximum(1e-8, np.linalg.norm(after, axis=1, keepdims=True))
        harm = 1 - (before * after).sum(axis=1)
        harm[(center < win) | (center + win >= len(norm))] = 0
        rows.append(harm)
    return np.stack(rows, axis=1)


def decisions(rows, beat, long):
    rows = rows[:, [0, 1, 2, 4, 5, 6, 7]] if long else rows[:, :4]
    t = rows[:, 0]
    if len(t) < 16:
        return None
    features = rows[:, 1:] / np.maximum(1e-8, np.quantile(rows[:, 1:], 0.85, axis=0))
    strengths = np.minimum(features, 1.5)
    winners = []
    for period in (3, 4):
        cycle = period * beat
        diffs = (t[:, None] - t[None, :]) / cycle
        residue = (diffs - np.rint(diffs)) * cycle
        kernel = np.exp(-0.5 * (residue / 0.035) ** 2)
        support = (abs(residue) < 0.060).sum(axis=1)
        potential = (t.max() - t.min()) / cycle
        votes = kernel @ strengths / potential
        avg = votes @ (
            [0.02, 0.03, 0.05, 0.2, 0.4, 0.30] if long else [0.20, 0.35, 0.45]
        )
        best = avg.argmax()
        other = abs(residue[best]) > 0.1
        if not np.any(other):
            continue
        separation = avg[best] / max(avg[other].max(), 1e-8)
        agreement = votes[best] / np.maximum(votes[other].max(axis=0), 1e-6)
        winners.append(
            (
                avg[best],
                period,
                t[best],
                support[best],
                support[best] / potential,
                separation,
                agreement,
            )
        )
    if len(winners) < 2:
        return None
    best, other = sorted(winners, reverse=True)
    return (*best, best[0] / max(1e-8, other[0]))


def accept(s, long):
    _, _, _, count, density, sep, ratios, meters = s
    return (
        count >= 4
        and density >= 0.65
        and sep >= 1.25
        and min(ratios[4:6] if long else ratios[1:3]) >= 1
        and meters >= 1.15
    )


def consensus(rows, beat):
    if len(rows) < 20:
        return None
    t = rows[:, 0]
    features = rows[:, [1, 2, -3, -2, -1]]
    z = features / np.maximum(1e-5, np.quantile(features, 0.9, axis=0))
    z = np.minimum(1.5, z)
    cycle = 4 * beat
    diff = (t[:, None] - t[None, :]) / cycle
    dt = np.abs(diff - np.round(diff)) * cycle
    kernel = np.exp(-0.5 * (dt / 0.05) ** 2)
    val = kernel @ z
    choice = val.argmax(axis=0)
    pulse = (val[:, 2:]).mean(axis=1).argmax()
    same = dt[pulse, choice] < 0.075
    left = t < t.mean()
    agree = all(
        dt[pulse, ((kernel[:, q] @ z[q, 2:]).mean(axis=1)).argmax()] < 0.075
        for q in (left, ~left)
    )
    margin = np.mean(val[:, 2:], axis=1)
    ratio = margin[pulse] / max(0.0001, np.max(margin[dt[pulse] > 0.12]))
    return t[pulse], same, agree, ratio


def audit(annotations, paths):
    checks = [[0, 0] for _ in range(4)]
    totals = [[0, 0], [0, 0]]
    with ZipFile(annotations) as ann:
        for batch, path in enumerate(paths):
            with ZipFile(path) as z:
                names = z.namelist()
                start = 60 * batch if len(names) > 60 else 0
                for name, (_, bpm, wav) in zip(
                    names[start : start + 60], guitarset(path, batch=batch), strict=True
                ):
                    truth = labels(ann, name.removesuffix("_mic.wav"))
                    x, sr = audio_io.read(
                        io.BytesIO(wav), always_2d=True, dtype="float32"
                    )
                    width = min(16, len(x) / sr)
                    n = min(3, int(len(x) / sr // width))
                    parts = []
                    for i in range(n):
                        a = round(((i + 0.5) / n * len(x) / sr - width / 2) * sr)
                        rows = features(x[a : a + round(width * sr)], sr, 60 / bpm)
                        rows[:, 0] += a / sr
                        parts.append(rows)
                    outcome = consensus(np.vstack(parts), 60 / bpm)
                    if outcome:
                        t, same, agree, ratio = outcome
                        ok = min(abs(t - d) for d in truth["downbeats"]) <= 0.070
                        for group, keep in zip(
                            checks,
                            (
                                True,
                                agree,
                                agree and ratio > 1.25,
                                agree and ratio > 1.25 and np.all(same),
                            ),
                            strict=True,
                        ):
                            if keep:
                                group[0] += int(ok)
                                group[1] += 1
                    for long in (False, True):
                        result = decisions(np.vstack(parts), 60 / bpm, long)
                        if result and accept(result, long):
                            _, period, t, *_ = result
                            err = min(abs(t - d) for d in truth["downbeats"])
                            totals[long][0] += int(err <= 0.070 and period == 4)
                            totals[long][1] += 1
    print("Four-beat diagnostic, halves, margin, all (hits, offered)", checks)
    print("short and multi-scale (hits, offered)", totals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("annotations", type=Path)
    parser.add_argument("microphones", type=Path, nargs="+")
    args = parser.parse_args()
    audit(args.annotations, args.microphones)
