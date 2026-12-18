"""Sparse monotone matching. Each unused attack or reference may be skipped."""

import itertools
from bisect import bisect_left, bisect_right


def align(samples, refs, radius):
    """Maximize total savings over leaving both sides unmatched.

    Prefix maxima over reference indices make memory proportional to nearby
    pairs. Updates are deferred until all alternatives for one hit are scored.
    """
    if radius <= 0 or any(
        a > b for seq in (samples, refs) for a, b in itertools.pairwise(seq)
    ):
        raise ValueError("Expected sorted attacks and positive radius")
    tree = [(0, -1)] * (len(refs) + 1)
    links = []

    def prefix(j):
        best = (0, -1)
        while j:
            best = max(best, tree[j])
            j -= j & -j
        return best

    for i, t in enumerate(samples):
        updates = []
        for j in range(bisect_left(refs, t - radius), bisect_right(refs, t + radius)):
            score, index = prefix(j)
            score += radius**2 - (t - refs[j]) ** 2
            if score > 0 and abs(t - refs[j]) < radius:
                updates.append((j + 1, (score, len(links))))
                links.append((i, j, index))
        for node, value in updates:
            k = node
            while k < len(tree):
                tree[k] = max(tree[k], value)
                k += k & -k
    result = [None] * len(samples)
    index = prefix(len(refs))[1]
    while index >= 0:
        i, j, index = links[index]
        result[i] = refs[j]
    return result
