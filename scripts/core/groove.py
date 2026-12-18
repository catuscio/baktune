"""Robust local timing tendencies and an experimental perceptual landmark."""

from collections import defaultdict
from statistics import median

import numpy as np


def pockets(keys, offsets):
    groups = defaultdict(list)
    for i, key in enumerate(keys):
        if offsets[i] is not None:
            groups[key].append(i)
    result = [0.0] * len(keys)
    for ids in groups.values():
        for j, i in enumerate(ids):
            peers = [offsets[k] for k in ids[max(0, j - 8) : j + 9] if k != i]
            if len(peers) >= 3:
                center = median(peers)
                mad = median(abs(p - center) for p in peers)
                if mad <= 12:
                    result[i] = max(-40, min(40, center))
    return result


def p_center(audio, rate, sample):
    """Experimental positive energy-rise centroid, never an edit coordinate."""
    x = np.asarray(audio[sample : sample + round(0.06 * rate)], dtype=float)
    hop = max(1, round(0.002 * rate))
    n = len(x) // hop
    if not n:
        return sample
    energy = np.sqrt(np.mean(x[: n * hop].reshape(n, -1) ** 2, axis=1))
    weights = np.maximum(0, np.diff(energy, prepend=0))
    return (
        sample + round(float(np.average(np.arange(n) * hop, weights=weights)))
        if weights.any()
        else sample
    )
