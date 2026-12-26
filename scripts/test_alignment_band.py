"""Check exact attack assignments, including ties, against a dense oracle."""

import itertools
import unittest

from core.alignment import align


def dense(samples, refs, radius):
    # Reversed index pairs compare last chosen attack, then last reference.
    # The original matcher chose the last inserted path on equal scores.
    prior = [(0, ())] * (len(refs) + 1)
    for i, t in enumerate(samples):
        row = [(0, ())]
        for j, ref in enumerate(refs):
            best = max(row[-1], prior[j + 1])
            if abs(t - ref) < radius:
                score, path = prior[j]
                best = max(best, (score + radius**2 - (t - ref) ** 2, ((i, j), *path)))
            row.append(best)
        prior = row
    result = [None] * len(samples)
    for i, j in prior[-1][1]:
        result[i] = refs[j]
    return result


class AlignmentBand(unittest.TestCase):
    def test_duplicate_ties_and_open_boundary(self):
        seqs = [
            seq
            for n in range(4)
            for seq in itertools.combinations_with_replacement(range(4), n)
        ]
        for samples, refs, r in itertools.product(seqs, seqs, [1, 2, 4]):
            self.assertEqual(
                align(samples, refs, r), dense(samples, refs, r), (samples, refs, r)
            )

    def test_expired_chain_survives_gap_and_long_backtrace(self):
        first = list(range(0, 80000, 4))
        self.assertEqual(
            align([*first, 90000, 100000], [*first, 100000], 3), [*first, None, 100000]
        )

    def test_reject_invalid_inputs_before_empty_or_exhausted_band(self):
        for left, right, radius in [([], [], 0), ([4, 3], [], 1), ([], [4, 3], 1)]:
            with self.assertRaises(ValueError):
                align(left, right, radius)
