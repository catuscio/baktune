"""Deterministic synthetic dry renders, known attacks and deliberate corruptions."""

import io
import json
from collections import Counter, defaultdict
from itertools import product

import numpy as np

from core.join_review import attacks
from delivery import codes, render_performance
from performance_quality import check_joins, verify_move
from studio import audio_io

RATES = (22050, 32000, 44100, 48000, 96000, 192000)
CURVES = ("linear_sum", "half", "power")


def structural():
    rng = np.random.default_rng(771301)
    counts = Counter()
    for rate, channels, dtype, curve in product(RATES, (1, 2, 9), ("f4", "f8"), CURVES):
        # A noncontiguous reversed view with a very quiet last microphone.
        x = rng.uniform(-0.25, 0.25, (rate // 5 + 1, channels)).astype(dtype)[:, ::-1]
        if channels > 1:
            x[:, -1] *= 1e-6
        x[1] = -0.0
        p = round(rate * 0.1)
        n = round(rate * 0.013)
        j = round(rate * 0.04)
        d = round(0.005 * rate)
        edits = [(j, d, n, curve), (3 * j, 0, n, curve)]
        z = render_performance(x, edits)
        intent = {"source": p + 3000, "destination": p + d + 3000}
        verify_move(x, z, edits, start=3000, intent=intent)
        if z.tobytes() != render_performance(x, edits).tobytes():
            raise AssertionError("Non-repeatable rendering")
        counts["clean"] += 1
        for name in (
            "missing",
            "duplicate",
            "polarity",
            "quiet_arm",
            "gain",
            "one_ulp",
            "negative_zero",
            "late",
            "nan",
            "short",
            "wrong_curve",
        ):
            y = z.copy()
            expected = intent
            if name == "missing":
                y[p : p + 20] = 0
            elif name == "duplicate":
                y[p : p + 20] = z[p - 20 : p]
            elif name == "polarity":
                y[:, -1] *= -1
            elif name == "quiet_arm":
                y[j + n // 2, -1] += abs(x[j + n // 2, -1]) * 0.01
            elif name == "gain":
                y[j : j + n] *= 1.05
            elif name == "one_ulp":
                y[p, -1] = np.nextafter(y[p, -1], np.dtype(dtype).type(1))
            elif name == "negative_zero":
                y[1, -1] = 0.0
            elif name == "late":
                expected = {**intent, "destination": p + d + 3001}
            elif name == "nan":
                y[p, 0] = np.nan
            elif name == "short":
                y = y[:-1]
            else:
                alternate = CURVES[(CURVES.index(curve) + 1) % 3]
                y = render_performance(x, [(j, d, n, alternate), edits[1]])
            try:
                verify_move(x, y, edits, start=3000, intent=expected)
            except ValueError:
                counts[name] += 1
            else:
                raise AssertionError(f"Accepted {name} corruption")
        # Exercise odd PCM24 payload padding, interleaving, FLOAT signed zero
        # and independent quantization after the dry structural check.
        for subtype in ("PCM_24", "FLOAT"):
            buf = io.BytesIO()
            audio_io.write(
                buf, codes(z) << 8 if subtype == "PCM_24" else z, rate, subtype=subtype
            )
            buf.seek(0)
            back, sr = audio_io.read(buf, always_2d=True)
            target = (
                np.rint(z.astype(float) * 2**23) / 2**23
                if subtype == "PCM_24"
                else z.astype("<f4").astype(float)
            )
            if sr != rate or not np.array_equal(back, target):
                raise AssertionError(
                    (rate, channels, dtype, subtype, np.max(abs(back - target)))
                )
            if subtype == "FLOAT" and not np.signbit(back[1]).all():
                raise AssertionError("Lost FLOAT signed zero")
            counts[subtype] += 1
    return dict(counts)


def signal(name, rate, ms):
    d = round(0.005 * rate)
    w = np.arange(rate) * np.pi / d
    mid = 0.23 * np.sin(9 * w)
    side = 0.23 * np.sin(16 * w + 0.52)
    padding = 0.04 * np.sin(2 * w + 0.3) + 0.02 * np.sin(60 * w)
    common = 0.23 * np.sin(8 * w)
    stable = common + padding
    curve = "linear_sum"
    if name == "sum_loss":
        x = np.column_stack((mid + padding + side, mid + padding - side))
    elif name == "low":
        x = np.column_stack((mid + padding + side, mid + padding - side)) * 1e-5
    elif name == "opposed":
        # Strong existing cancellation in each source. A low mono sum
        # alone must not be attributed to the edit.
        x = np.column_stack((side + 0.05 * mid + padding, -side + 0.05 * mid + padding))
    elif name == "natural":
        # Periodic carriers differ by microphone. A one-period shift
        # changes the smooth decay envelope without changing phase.
        x = np.column_stack(
            [
                (
                    0.15 * np.sin(2 * w + 0.1 * c)
                    + 0.09 * np.sin(16 * w + 0.25 * c)
                    + 0.02 * np.sin(60 * w + 0.04 * c)
                )
                * np.exp(-(1.5 + 0.05 * c) * np.arange(rate) / rate)
                for c in range(12)
            ]
        )
    elif name == "phase_long":
        x = np.column_stack(
            (
                0.30 * np.sin(w) + 0.14 * np.sin(2 * w),
                0.30 * np.sin(w) - 0.14 * np.sin(2 * w),
            )
        )
    elif name == "parallel":
        x = np.column_stack(
            (mid + padding + side, mid + padding - side, stable, stable * 0.25)
        )
    elif name == "mono_loss":
        x = mid[:, None]
    elif name in ("gain", "peak"):
        x = (0.8 if name == "peak" else 0.3) * np.sin(8 * w[:, None])
        if name == "peak":
            x[0] = 1.2
        curve = "power"
    elif name == "polarity":
        x = np.column_stack((stable, -stable))
    elif name == "safe":
        x = np.column_stack((stable + side, stable - side))
    elif name == "silent":
        x = np.zeros((rate, 2))
    elif name == "near_edge":
        x = stable[:, None]
    else:
        raise ValueError(name)
    target = rate // 2
    x[target, 0] += 0.3
    j = round((0.025 if name == "near_edge" else 0.25) * rate)
    n = round(ms * rate / 1000)
    edits = [(j, d, n, curve), (round(0.7 * rate), 0, n, curve)]
    intent = {"source": target, "destination": target + d}
    return x, edits, intent


def acoustic(name, rate, ms):
    x, edits, intent = signal(name, rate, ms)
    z = render_performance(x, edits)
    report = check_joins(
        x, z, edits, rate, 120, np.array([rate // 2]), {}, "drums", intent=intent
    )
    j, d, n, _ = edits[0]
    left = j + n // 4
    right = j + n - n // 4

    # Compare summed energy with the quieter arm for loss, louder for gain.
    def energy(y):
        return np.mean(y[:, :2].sum(axis=1) ** 2)

    a, b = energy(x[left:right]), energy(x[left - d : right - d])
    out = energy(z[left:right])
    ref = max(a, b) if name in ("gain", "peak") else min(a, b)
    db = 10 * np.log10(max(out, 1e-16) / ref) if ref > 1e-10 else None
    return report, db


def skips():
    counts = Counter()
    for rate, sign in product(RATES, (1, -1)):
        j, k = rate // 4, 3 * rate // 4
        n = round(0.005 * rate)
        d = sign * round(0.03 * rate)
        edits = [(j, d, n, "half"), (k, 0, n, "linear_sum")]
        a = j + round((n - d) / 2)
        b = k + round((n - d) / 2)
        x = np.zeros((rate, 2))
        x[[a, b, rate // 2]] = [0.6, -0.6]
        z = render_performance(x, edits)
        np.testing.assert_array_equal(
            np.flatnonzero(z[:, 0] == 0.6),
            sorted([rate // 2 + d, *([a, a + d] if sign > 0 else [b, b + d])]),
        )
        for source, hits in (
            ("reference", np.array(sorted((a, b, rate // 2)))),
            ("automatic", attacks(x, rate, 120)),
        ):
            report = check_joins(x, z, edits, rate, 120, hits, {}, "drums")
            for reason in ("repeat", "skip"):
                if reason in report["warnings"]:
                    counts[source + "_" + reason] += 1
    return dict(counts)


def unseen():
    """Perturb the narrow cancellation fixture after freezing the check."""
    counts = Counter()
    for seed in range(144):
        rng = np.random.default_rng(581062 + seed)
        rate = RATES[seed % len(RATES)]
        n = round(rate * rng.uniform(0.014, 0.029))
        d = round(rate * rng.uniform(0.003, 0.009))
        w = np.arange(rate) * np.pi / d
        common = 0.2 * np.sin(
            w * (rng.choice([5, 7, 9, 11]) + rng.uniform(-0.09, 0.09))
            + rng.uniform(0, 6)
        )
        side = rng.uniform(0.18, 0.30) * np.sin(
            w * rng.choice([6, 8, 10, 12, 14]) + rng.uniform(0, 6)
        )
        noise = rng.normal(0, 0.005, (rate, 2))
        envelope = np.exp(-np.arange(rate) * rng.uniform(0.3, 2.0) / rate)[:, None]
        delay = d if (seed // len(RATES)) % 2 else -d
        j = rate // 4
        edits = [(j, delay, n, "linear_sum"), (3 * j, 0, n, "linear_sum")]
        for name, m in (("loss", common), ("control", 0.2 * np.sin(4 * w))):
            x = envelope * (np.column_stack((m + side, m - side)) + noise)
            x[rate // 2, 0] += 0.3
            z = render_performance(x, edits)
            a = j + n // 4
            b = j + n - n // 4

            def energy(y):
                return np.mean(y.sum(axis=1) ** 2)

            ratio = energy(z[a:b]) / min(
                energy(x[a:b]), energy(x[a - delay : b - delay])
            )
            if name == "loss" and ratio > 10 ** (-6 / 10):
                counts["shallower"] += 1
                continue
            if name == "control" and abs(10 * np.log10(ratio)) > 0.2:
                raise AssertionError("Control changed")
            result = check_joins(
                x, z, edits, rate, 120, np.array([rate // 2]), {}, "drums"
            )
            counts[name] += 1
            counts[name + "_phase"] += int("phase" in result["warnings"])
            counts[name + "_review"] += int(result["status"] == "REVIEW")
    return dict(counts)


def run():
    result = defaultdict(list)
    for name in (
        "safe",
        "natural",
        "low",
        "opposed",
        "polarity",
        "silent",
        "near_edge",
        "gain",
        "peak",
        "mono_loss",
        "sum_loss",
        "parallel",
        "phase_long",
    ):
        for rate, ms in product(
            RATES, (120,) if name == "phase_long" else (13, 19, 25)
        ):
            row, db = acoustic(name, rate, ms)
            result[name].append(
                [
                    rate,
                    ms,
                    row["status"],
                    row["warnings"],
                    None if db is None else round(float(db), 4),
                ]
            )
    return {
        "structural": structural(),
        "events": skips(),
        "acoustic": result,
        "perturbed": unseen(),
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
