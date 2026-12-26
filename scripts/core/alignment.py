"""Sparse monotone matching. Each unused attack or reference may be skipped."""

import itertools


def align(samples, refs, radius):
    """Maximize total savings over leaving both sides unmatched.

    Sorted attacks imply a nondecreasing left edge. Fold expired reference
    endpoints into a single optimum. Each row then needs only one scan of
    the eligible band, giving linear work in inputs plus nearby pairs.
    """
    if radius <= 0 or any(
        a > b for seq in (samples, refs) for a, b in itertools.pairwise(seq)
    ):
        raise ValueError("Expected sorted attacks and positive radius")

    # The former insertion index broke ties in row-major order. (i, j)
    # has the same order, and every endpoint has a unique pair of indices.
    empty = (0, -1, -1, ())
    expired = empty
    ends: list[tuple[int, int, int, tuple]] = [empty] * len(refs)
    left = 0
    size = len(refs)
    reward = radius**2
    for i, t in enumerate(samples):
        low, high = t - radius, t + radius
        while left < size and refs[left] < low:
            if ends[left] > expired:
                expired = ends[left]
            ends[left] = empty
            left += 1
        if left == size:
            break
        best = expired
        j = left
        while j < size and refs[j] <= high:
            prior = ends[j]
            delta = t - refs[j]
            if abs(delta) < radius:
                score = best[0] + (reward - delta**2)
                if score >= prior[0] and score > 0:
                    ends[j] = (score, i, j, best)
            # Only the old row at j can feed j+1. Consuming the new
            # endpoint here would allow this same attack to match twice.
            if prior > best:
                best = prior
            j += 1
    result = [None] * len(samples)
    tail = max(expired, max(ends, default=empty))
    while tail is not empty:
        _, i, j, tail = tail
        result[i] = refs[j]
    return result
