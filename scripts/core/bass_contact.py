"""Refine a recurring finger-bass attack while retaining its body for safety."""

import numpy as np


def _locate(y, rate, points):
    """Locate a sustained prediction error increase in the accepted attack."""
    # Box-average at about 4 kHz. Train a 14-tap ridge predictor only
    # on the old note. Keep a four-sample gap to its forecast target.
    s = max(1, round(rate / 4000))
    p = np.array(points, dtype=int)
    out = p.copy()
    valid = np.flatnonzero((p >= 240 * s) & (p + 160 * s <= len(y)))
    mids = np.arange(35, 67)
    nl, nr = mids - 15, 85 - mids
    for start in range(0, len(valid), 32):
        idx = valid[start : start + 32]
        w = np.lib.stride_tricks.sliding_window_view(y, 400 * s)[p[idx] - 240 * s]
        x = w.reshape(len(idx), 400, s).mean(axis=-1, dtype=float)
        windows = np.lib.stride_tricks.sliding_window_view(x, 18, axis=-1)
        a = np.ascontiguousarray(windows[:, :111, :14])
        at = a.transpose(0, 2, 1)
        ridge = np.maximum(1e-12, np.mean(a * a, axis=(1, 2)) * 0.01)
        beta = np.linalg.solve(
            at @ a + np.eye(14) * ridge[:, None, None], at @ windows[:, :111, -1:]
        )
        # Drop three predictions to align the first power bin to -55 ms.
        # Compare Gaussian split costs using independent sums at each end.
        e = windows[:, 3:, -1] - np.einsum(
            "ijk,ik->ij", windows[:, 3:, :14], beta[..., 0]
        )
        v = np.maximum(1e-15, np.mean(e.reshape(len(idx), 95, 4) ** 2, axis=-1))
        left = np.cumsum(v[:, 15:85], axis=1)[:, nl - 1] / nl
        right = np.cumsum(v[:, 84:14:-1], axis=1)[:, nr - 1] / nr
        j = np.argmin(nl * np.log(left) + nr * np.log(right), axis=1)
        rows = np.arange(len(idx))
        m = mids[j]
        noise = left[rows, j]
        front = v[rows[:, None], m[:, None] + np.arange(18)]
        # Require 6 dB sustained innovation, including an immediate rise.
        select = (
            (m >= 39)
            & (m <= 53)
            & (right[rows, j] >= 4 * noise)
            & (front[:, :6].mean(axis=1) >= 2 * noise)
            & (front[:, 6:].mean(axis=1) >= 4 * noise)
        )
        out[idx[select]] += (m[select] - 55) * 4 * s
    return out.tolist()


def _curvature_edge(x, weight):
    """Locate the strongest log-power rise in waveform curvature."""
    from scipy.ndimage import uniform_filter1d

    curvature = np.diff(x, n=2, axis=1, prepend=x[:, :2])
    power = (curvature * curvature).reshape(len(x), 80, -1).mean(axis=-1, dtype=float)
    # ~1 ms bins. Compare 7-bin windows separated by 10 bins, with a
    # broad taper to prefer the rise nearest the detected body.
    level = np.log(np.maximum(1e-13, uniform_filter1d(power, 7, axis=1)))
    delta = level[:, 25:65] - level[:, 15:55]
    i = (delta * weight).argmax(axis=1)
    rise = delta[np.arange(len(i)), i]
    # Smoothing can make a sharp pluck appear to start in silence.
    # Require actual excitation 5–1 ms before the body in each signal.
    early = power[:, 35:39].mean(axis=1)
    clear = (early > 2 * power[:, 10:25].mean(axis=1)) & (
        early > 0.01 * power[:, 40:52].mean(axis=1) + 1e-13
    )
    return np.where(rise > 0, i - 20, 0), clear & (rise >= np.log(2))


def _supplement(y, rate, points, accepted):
    """Fill only unresolved contacts when two bandwidths agree repeatedly."""
    s = max(1, round(rate / 4000))
    p = np.asarray(points, dtype=int)
    valid = np.flatnonzero((p >= 160 * s) & (p + 160 * s <= len(y)))
    if len(valid) < 3:
        return accepted
    out = np.array(accepted, dtype=int)
    # An advance of at most 8 ms must leave the previous 120 ms guard intact.
    available = (out == p) & (np.diff(p, prepend=-rate) >= rate * 0.128)
    windows = np.lib.stride_tricks.sliding_window_view(y, 320 * s)
    weight = np.hanning(40) ** (1 / 3)
    leading = added = 0
    for start in range(0, len(valid), 32):
        idx = valid[start : start + 32]
        w = windows[p[idx] - 160 * s]
        low = w.reshape(len(idx), 320, s).mean(axis=-1, dtype=float)
        mid, a = _curvature_edge(low, weight)
        high, b = _curvature_edge(w, weight)
        leading += np.count_nonzero((mid < 0) & (high < 0))
        use = available[idx] & a & b & (high < -5) & (mid < -2) & (abs(mid - high) < 7)
        added += np.count_nonzero(use)
        # Keep half the lead, as for the prediction-error contact.
        advance = np.rint(-high[use] * 2 * s).astype(int)
        out[idx[use]] -= np.minimum(advance, rate * 8 // 1000)
    return out.tolist() if added >= 3 and leading * 3 >= len(points) else accepted


def _later(y, rate, points, accepted):
    """Check for a sharp attack after a spectral marker in a quiet gap."""
    p = np.asarray(points, dtype=int)
    # The 2 ms spectral lattice starts at song zero. A streaming block can
    # start between hops. Require recurring phase, never one coincidence.
    phase = p % round(0.002 * rate)
    counts = np.bincount(phase)
    # A tie has no preferred clock. Choosing the smallest residue would
    # change which notes move after padding or shifting a streaming block.
    modes = np.flatnonzero(counts == counts.max())
    if len(modes) != 1:
        return accepted
    spectral = phase == modes[0]
    count = np.count_nonzero(spectral)
    if count < 3 or count * 3 < len(p):
        return accepted
    out = np.array(accepted, dtype=int)
    valid = np.flatnonzero(
        spectral
        & (p == out)
        & (p >= 0.04 * rate)
        & (p + 0.060 * rate < len(y))
        & (np.diff(p, prepend=-rate) >= 0.14 * rate)
        & (np.diff(p, append=len(y) + rate) >= 0.14 * rate)
    )
    if not len(valid):
        return accepted
    step = round(rate / 1000)
    windows = np.lib.stride_tricks.sliding_window_view(y, 51 * step)
    for start in range(0, len(valid), 32):
        idx = valid[start : start + 32]
        w = windows[p[idx] - 21 * step]
        # Power per millisecond in the waveform and its first difference.
        # Both must rise from a quiet floor, without an earlier loud spike.
        signals = np.stack((w[:, step:], np.diff(w, axis=1)[:, step - 1 :]), axis=1)
        x = (signals * signals).reshape(len(idx), 2, 50, step).mean(axis=3, dtype=float)
        prior = x[:, :, :21]
        peak = x[:, :, 20:].max(axis=2)
        body = x[:, :, 25:45].mean(axis=2)
        floor = prior.mean(axis=2)
        maximum = prior.max(axis=2)
        quiet = (peak > 300 * floor) & (body > 80 * floor) & (peak > 25 * maximum)
        # First rise 6 dB above the previous peak, with both cues within
        # 4 ms. Reject a slow swell or a click without a strong follow-up.
        high = x[:, :, 20:36] > np.maximum(peak * 0.0001, maximum * 4)[:, :, None]
        times = high.argmax(axis=2)  # Missing cues give zero and fail the lower bound.
        t = times.min(axis=1)
        agree = (t >= 4) & (t < 15) & (np.ptp(times, axis=1) <= 4)
        head = x[
            np.arange(len(idx))[:, None, None],
            np.arange(2)[None, :, None],
            20 + t[:, None, None] + np.arange(-5, 5),
        ]
        after = head[:, :, 5:]
        sharp = (after.mean(axis=2) > 16 * head[:, :, :5].mean(axis=2)) & (
            after.max(axis=2) > peak / 16
        )
        # A lone click in silence can pass every rise ratio.
        held = x[np.arange(len(idx))[:, None], 0, 20 + t[:, None] + np.arange(5, 14)]
        use = (
            agree & (quiet & sharp).all(axis=1) & (held.mean(axis=1) > peak[:, 0] / 64)
        )
        # Leave a quarter of the gap for a weak leading excitation.
        out[idx[use]] += np.minimum(
            rate * 8 // 1000, np.rint(t[use] * 0.75 * step).astype(int)
        )
    return out.tolist()


def contacts(x, rate, points):
    """Resolve repeated early contacts before checking for silent lead-ins."""
    if len(points) < 3:
        return points
    y = x[:, 0] if x.shape[1] == 1 else x[:, np.argmax(np.einsum("ij,ij->j", x, x))]
    proposed = _locate(y, rate, points)
    count = sum(i != j for i, j in zip(points, proposed, strict=True))
    accepted = points
    if count >= 3 and count * 3 >= len(points):
        # The predictor works on a rounded decimation step. At 22.05 kHz,
        # 32 steps span 8.71 ms. Enforce the limit in source samples.
        limit = rate * 8 // 1000
        accepted = [
            max(p - limit, (p + q) // 2) for p, q in zip(points, proposed, strict=True)
        ]
    early = _supplement(y, rate, points, accepted)
    return _later(y, rate, points, early)


def guard(pos, alt, env, rate, start, slot):
    """Keep timing and edit confidence separate. Reject ambiguous landmark changes."""
    out = pos.copy()
    step = round(0.005 * rate)

    # RMS starts on the song clock. A contact still has to be in the passage.
    anchor = start - start % step

    def quick(t):
        frame = (t - anchor) // step
        w = env[frame : frame + 20]
        return (
            len(w) == 20
            and w.max() > 1e-6
            and ((frame + int(np.argmax(w))) * step + anchor - t) * 1000 <= 30 * rate
        )

    for i, (p, q) in enumerate(zip(pos, alt, strict=True)):
        if (
            p == q
            or q < start
            or (
                q > p
                and i + 1 < len(pos)
                and min(alt[i + 1], pos[i + 1]) - q < 0.12 * rate
            )
            or (max(p, q) - anchor) // step + 20 > len(env)
            or (i and q - pos[i - 1] < 0.12 * rate)
            or (i + 1 < len(pos) and alt[i + 1] - p < 0.12 * rate)
        ):
            continue
        if slot(p) != slot(q) or quick(p) != quick(q):
            continue
        out[i] = q
    return out
