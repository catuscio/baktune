"""Test timing sensitivity of hypothetical frame proposals, not model accuracy."""

import numpy as np
from onset_holdout import signal

RATE = 48000
MS = RATE // 1000


def refine(x, frame):
    # Strongest local 1 ms rise of absolute amplitude within ±6 ms.
    y = np.abs(x[frame - 7 * MS : frame + 7 * MS])
    sums = np.cumsum(np.r_[0.0, y])
    rise = sums[2 * MS :] - 2 * sums[MS:-MS] + sums[: -2 * MS]
    return int(frame - 6 * MS + np.argmax(rise))


def main():
    for decay in (42, 20, 14):
        rows = []
        for seed in range(7300, 7310):
            x, times = signal("snare", decay, RATE, seed)
            for t in times:
                true = round(t * RATE)
                frame = round(100 * t) * 10 * MS
                late = frame + 10 * MS
                rows.append(
                    [z - true for z in (frame, refine(x, frame), late, refine(x, late))]
                )
        for name, offsets in zip(
            ("oracle", "rise", "late", "late+rise"), np.abs(rows).T / MS, strict=True
        ):
            print(
                decay,
                name,
                len(offsets),
                *(int((offsets <= tol).sum()) for tol in (2, 5, 10, 50)),
                f"{np.percentile(offsets, 95):.2f}",
            )


if __name__ == "__main__":
    main()
