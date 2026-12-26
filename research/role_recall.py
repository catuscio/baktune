"""Noncommercial follow-up. Add local band renewals and score held-out drummers."""

from argparse import ArgumentParser
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

import kit_enst as enst
import numpy as np
from role_profile import collect, fit
from scipy.signal import find_peaks


def augment(pcm, hits, role):
    # Alternate detector at ~1 ms steps. Positive power change over 4 ms.
    frames = np.lib.stride_tricks.sliding_window_view(pcm, 256)[::22]
    w = np.hanning(256)
    lo, hi = {"kick": (0, 3), "snare": (2, 42), "hat": (48, 124)}[role]
    mag = []
    for i in range(0, len(frames), 512):
        a = np.abs(np.fft.rfft(frames[i : i + 512] * w)[:, lo:hi])
        mag.append(np.log1p(a.sum(axis=1)))
    power = np.concatenate(mag)
    flux = power[4:] - power[:-4]
    indices, _ = find_peaks(flux, distance=18, prominence=0.65, height=0.38)
    centers = [h.sample for h in hits]
    extra = []
    for i in indices:
        t = int((i + 4) * 22 + 128)
        pos = bisect_left(centers, t)
        if any(abs(t - c) < 265 for c in centers[max(0, pos - 1) : pos + 1]):
            continue
        extra.append(SimpleNamespace(sample=t, confidence=0.0, strength=flux[i]))
    return sorted([*hits, *extra], key=lambda h: h.sample)


def main(root):
    rows = [r for d in (1, 2, 3) for r in collect(root, d, augment=augment)]
    scores = defaultdict(Counter)
    for role in enst.ROLES:
        for held in (1, 2, 3):
            model = fit([r for r in rows if r[0] != held and r[1] == role])
            for d, part, ts, x, truth, others, quiet in rows:
                if d != held or part != role:
                    continue
                p = model(x)
                for label, mask in (
                    ("broad", p >= 0.1),
                    ("balanced", p >= 0.3),
                    ("union", (p >= 0.2) | (x[:, 32] > 0)),
                ):
                    events = [(int(u), False) for u in ts[mask]]
                    for ms in (5, 20):
                        c = enst.measure(truth, others, quiet, events, ms)
                        for group in ("all", role, str(held)):
                            scores[group, label, ms].update(c)
    for key, c in sorted(scores.items()):
        print(
            *key,
            c["tp"],
            c["fp"],
            round(200 * c["tp"] / (c["labels"] + c["tp"] + c["fp"]), 2),
            round(100 * c["quiet_tp"] / c["quiet"], 2),
            round(100 * c["simultaneous_tp"] / c["simultaneous"], 2),
        )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    main(parser.parse_args().root)
