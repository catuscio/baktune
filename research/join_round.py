"""One-step gain veto on synthetic joins. See join_round.md."""

import argparse
from time import perf_counter

import joins_transfer as suite
import numpy as np

import adaptive_joins as joins


def probe(x, y, plan, rate):
    """16 ms FFT on each dry arm and render. Never read the audit metric."""
    n = round(0.008 * rate)
    taper = np.hanning(2 * n)[:, None]
    freq = np.fft.rfftfreq(2 * n, 1 / rate)
    bins = np.searchsorted(freq, [40, 250, 3500])
    prev = 0
    result = []

    def power(z):
        if z.shape[1] > 1:
            z = np.column_stack((z, z.mean(axis=1)))
        return (
            np.add.reduceat(abs(np.fft.rfft(z * taper, axis=0)) ** 2, bins, axis=0)
            / n**2
        )

    for p, d, size, _ in plan:
        idx = p + size // 2 + np.arange(-n, n)
        a, b = power(x[idx - prev]), power(x[idx - d])
        wet = power(y[idx])
        db = 10 * np.log10((wet + 1e-8) / (0.5 * (a + b) + 1e-8))
        result.append((max(0.0, -db.min()), max(0.0, db.max())))
        prev = d
    return result


def veto(x, y, plan, review, hits, rate, inst):
    if review["status"] != "PASS":
        return plan, y
    peaks = probe(x, y, plan, rate)
    worst = max(loss for loss, _ in peaks)
    for side in sorted(range(2), key=lambda k: -peaks[k][1]):
        _, gain = peaks[side]
        curve = {"half": "linear_sum", "power": "half"}.get(plan[side][3])
        if gain < 0.65 or not curve:
            continue
        alt = plan.copy()
        alt[side] = [*plan[side][:3], curve]
        wet = joins.render_performance(x, alt)
        loss, boost = probe(x, wet, alt, rate)[side]
        if loss > worst or boost > gain - 0.25:
            continue
        after = joins.check_joins(
            x,
            wet,
            alt,
            rate,
            240,
            hits,
            {},
            inst,
            start=0,
            intent={"source": rate // 2, "destination": rate // 2 + alt[0][1]},
        )
        if (
            after["status"] == "PASS"
            and after["integrity"] == "PASS"
            and joins._prefer(after, review)
        ):
            return alt, wet
    return plan, y


def run(split):
    rows = []
    for inst, rate, hits, x, edits in suite.schedules(split):
        x.flags.writeable = False
        start = perf_counter()
        plan, y, review = joins.refine(
            x, edits, rate, hits, inst, rate // 2, tempo=240, with_audio=True
        )
        middle = perf_counter()
        alt, wet = veto(x, y, plan, review, hits, rate, inst)
        end = perf_counter()
        if (
            review["integrity"] != "PASS"
            or not np.isfinite(wet).all()
            or wet.min() < -1
            or wet.max() >= 1
            or [r[:3] for r in alt] != [r[:3] for r in plan]
        ):
            raise ValueError("Invalid linked render")
        before = suite.deviations(x, y, plan, rate)
        after = suite.deviations(x, wet, alt, rate) if alt != plan else before
        rows.append(
            (
                *before,
                *after,
                review["status"] != "PASS",
                (middle - start) * 1000,
                (end - middle) * 1000,
                alt != plan,
            )
        )
    data = np.array(rows)
    print(
        split,
        len(data),
        "median",
        np.median(data, axis=0),
        "max",
        data[:, :4].max(axis=0),
        "non-pass,changed",
        data[:, [4, 7]].sum(axis=0),
        "worse loss,gain",
        (data[:, 2:4] > data[:, :2] + 1e-6).sum(axis=0),
        "improved",
        (data[:, 2:4] < data[:, :2] - 1e-6).sum(axis=0),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=suite.SPLITS)
    run(parser.parse_args().split)
