"""Compare candidate and baseline at identical output times. Preview DSP only."""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from check_group import channel_sources
from core.tracks import checked_groups
from dry_report import fingerprint
from studio import audio_io


def compress(x, r):
    hop = round(r * 0.001)
    k = len(x) // hop
    rms = np.sqrt(np.mean(x[: k * hop].reshape(k, -1) ** 2, axis=1))
    targets = np.maximum(20 * np.log10(rms + 1e-12) + 24, 0) * 0.875
    v = 0.0
    gain = []
    for t in targets:
        v = t + (v - t) * np.exp(-hop / r / (0.002 if t > v else 0.08))
        gain.append(v)
    env = np.interp(np.arange(len(x)), np.arange(k) * hop, gain)
    return x * 10 ** ((10 - env[:, None]) / 20), env


def modes(x, r, m, oh):
    kit = x @ m
    wet, gr = compress(kit, r)

    def boost(freq, kind):
        return kit + 3 * sosfiltfilt(
            butter(3, freq, fs=r, btype=kind, output="sos"), kit, axis=0
        )

    return {
        "kit": kit,
        "mono": kit.mean(1, keepdims=True),
        **({"oh": x[:, oh] @ m[oh]} if len(oh) else {}),
        "comp": wet,
        "parallel": (kit + wet) / 2,
        "bright": boost(5000, "highpass"),
        "bass": boost(160, "lowpass"),
    }, gr


def read(path, s, start, n):
    return np.column_stack(
        [
            audio_io.read(path.parent / b, start=start, frames=n)[0]
            for a, b in s["pairs"]
        ]
    )


def run(a, b, m):
    info = json.loads((b.parent / "search.json").read_text())
    if fingerprint(a) != info["source"] or fingerprint(b) != info["output"]:
        raise ValueError("File mismatch")
    s, t = [json.loads(p.read_text()) for p in [a, b]]
    r = s["rate"]
    channels = len(channel_sources(a, s))
    oh = checked_groups(s.get("groups", {}), channels).get("oh", [])
    if m is None:
        m = np.repeat(np.array(info["weights"])[:, None], 2, axis=1)
    if m.shape != (channels, 2) or not np.isfinite(m).all():
        raise ValueError("Expected channel by stereo matrix")
    rows = []
    for row in info["rows"]:
        j, _, L = row["original"][:3]
        mid = j + L // 2
        start = max(0, mid - round(0.6 * r))
        n = min(s["frames"], mid + round(0.3 * r)) - start
        u, v = [modes(read(p, h, start, n), r, m, oh) for p, h in [(a, s), (b, t)]]
        c = mid - start
        delta = {}
        for mode, x in u[0].items():
            y = v[0][mode]

            def level(w):
                return 10 * np.log10(np.mean(w * w) + 1e-16)

            for ms in [60, 100]:
                span = round(ms * r / 2000)
                sl = slice(max(0, c - span), c + span)
                delta[f"{mode}_{ms}"] = float(level(y[sl]) - level(x[sl]))
        rows.append(
            dict(
                index=row["index"],
                status=row["status"],
                max_gr_delta_db=float(abs(v[1] - u[1]).max()),
                **delta,
            )
        )
    return rows


if __name__ == "__main__":
    print(
        json.dumps(
            run(
                Path(sys.argv[1]),
                Path(sys.argv[2]),
                np.load(sys.argv[3]) if len(sys.argv) > 3 else None,
            ),
            indent=2,
        )
    )
