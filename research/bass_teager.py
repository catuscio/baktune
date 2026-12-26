"""Paired DSP experiment. No model, fitting, proposal or edit."""

import argparse
import io
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import numpy as np
from bass_attack import fashion
from bass_change import FINAL, recorded
from bass_refine import decoy, overlaps
from scipy.io.wavfile import write

import performance_analysis as pa
from core.bass_contact import contacts
from evaluate_onsets import pair
from studio import audio_io


def locate(x, rate, points):
    prior = contacts(x, rate, points)
    y = x[:, np.argmax(np.einsum("ij,ij->j", x, x))]
    hop = round(rate / 1000)
    indices = [
        i
        for i, p in enumerate(points)
        if p == prior[i] and 21 * hop <= p < len(y) - 21 * hop
    ]
    if not indices:
        return prior
    # At constant sinusoidal amplitude this energy is independent of phase.
    p = np.array([points[i] for i in indices])
    w = y[p[:, None] + np.arange(-21 * hop, 21 * hop)].astype(float)
    center = w[:, hop:-hop]
    edges = []
    ok = np.ones(len(indices), bool)
    for lag in (1, hop):
        e = abs(
            center**2
            - w[:, hop - lag : 41 * hop - lag] * w[:, hop + lag : 41 * hop + lag]
        )
        # Choose the split minimizing sum of lengths times log mean energy.
        # Require a 12 dB step and continued excitation in the final 8 ms.
        k = np.arange(12 * hop, 28 * hop + 1, max(1, hop // 4))
        c = e.cumsum(axis=1)
        pre = c[:, k - 1] / k + 1e-15
        post = (c[:, -1:] - c[:, k - 1]) / (e.shape[1] - k) + 1e-15
        score = k * np.log(pre) + (e.shape[1] - k) * np.log(post)
        idx = np.argmin(score, axis=1)
        rows = np.arange(len(indices))
        ok &= (post[rows, idx] >= 16 * pre[rows, idx]) & (
            e[:, -8 * hop :].mean(axis=1) > 4 * pre[rows, idx]
        )
        edges.append(k[idx] - 20 * hop)
    ok &= abs(edges[0] - edges[1]) <= hop
    # A constrained optimum at a boundary has no resolved change point.
    ok &= np.maximum(abs(edges[0]), abs(edges[1])) < 8 * hop
    out = list(prior)
    for j in np.flatnonzero(ok):
        i = indices[j]
        out[i] += int(edges[0][j])
    return out


def measure(path, truth):
    info = audio_io.info(path)
    r = info.samplerate
    if isinstance(path, io.BytesIO):
        path.seek(0)
    stats = Counter(labels=len(truth), takes=1)
    old = None
    for name, fn in (("base", contacts), ("edge", locate)):
        if isinstance(path, io.BytesIO):
            path.seek(0)
        origins = {}
        with patch.object(pa, "contacts", fn):
            data = pa._measure(path, 100, None, "bass", "finger", origins=origins)
        rows, _ = pa._measurements(
            data,
            [],
            "bass",
            r,
            info.frames,
            100,
            None,
            info.frames,
            start=0,
            style="finger",
        )
        p = np.asarray(data[0], int)
        edit = np.asarray([bool(row["editable"]) for row in rows], bool)
        body = np.asarray([origins.get(t, t) for t in p], int)
        if old is None:
            old = p, edit, body
            stats.update(markers=len(p), editable=int(edit.sum()))
        else:
            assert np.array_equal(body, old[2])
            stats.update(
                moved=int((p != old[0]).sum()),
                flips=int((edit != old[1]).sum()),
                prior_changes=int(((p != old[0]) & (old[0] != body)).sum()),
            )
        for suffix, pts in (("", p), ("edit", p[edit])):
            for tol in (2, 5, 10, 20, 50):
                stats[name + suffix + str(tol)] = len(pair(truth, pts / r, tol))
    return stats


def inputs(a):
    if a.final:
        for _, w, t in recorded(None, a.final, FINAL):
            yield "FiloBass", w, t
    if a.fashion:
        for _, _, w, t in fashion(a.fashion, 3):
            yield "Fashionbass", w, t
    if a.controls:
        for fn in (overlaps, decoy):
            for i in range(240):
                key, x, r, t = fn(i)
                w = io.BytesIO()
                write(w, r, x.astype("f"))
                w.seek(0)
                yield key, w, t


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--final", type=Path)
    cli.add_argument("--fashion", type=Path)
    cli.add_argument("--controls", action="store_true")
    args = cli.parse_args()
    groups = {}
    for key, wav, t in inputs(args):
        groups.setdefault(key, Counter()).update(measure(wav, t))
    for key, counts in groups.items():
        print(key, dict(counts))
