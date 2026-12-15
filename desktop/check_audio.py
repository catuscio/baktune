"""Inspect the left Web Audio monitor captured in a 48 kHz Mac test run."""

import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from scipy.io.wavfile import read, write


def check(root: Path):
    lines = (root / "first.log").read_text().splitlines()
    rate = int(next(s.split()[-1] for s in lines if s.startswith("PROBE ctx")))
    raw = b"".join(
        base64.b64decode(s[10:], validate=True)
        for s in lines
        if s.startswith("PROBE PCM ")
    )
    pcm = np.frombuffer(raw, dtype="<i2")
    write(root / "monitor.wav", rate, pcm)
    if rate != 48000:
        raise ValueError("This sample-level fixture requires 48 kHz output")
    y = pcm.astype(float) / 32768
    _, encoded = (root / "paper-v1/studio/01/data.js").read_text().split(",audio=")
    a, b, c, g, k = [
        read(io.BytesIO(base64.b64decode(v)))[1] / 32768 for v in json.loads(encoded)
    ]
    backing = g.ravel() + k.ravel()
    tracks = {
        key: track[:, 0] + backing for key, track in zip("ABC", [a, b, c], strict=True)
    }
    times = [(0.02, "A")] + [
        (float(s.split()[3]), s.split()[2])
        for s in lines
        if s.startswith("PROBE switch ")
    ]
    # Find the scheduled start within the first 100 ms and use ONE offset for the entire take.
    ref = tracks["A"]
    start = np.correlate(y[:9600], ref[:4800], mode="valid").argmax()
    if len(y) - start < len(ref) + rate // 2 or abs(y).max() >= 1:
        raise ValueError("Short capture or clipping")
    offsets = (np.arange(len(y)) - start) % len(ref)
    errors = []
    for i, (t, key) in enumerate(times):
        end = times[i + 1][0] if i + 1 < len(times) else len(y) / rate
        sl = slice(round((t + 0.06) * rate), round((end - 0.02) * rate))
        diff = y[sl] - tracks[key][offsets[sl]]
        errors.append(float(np.sqrt(np.mean(diff**2))))
    print(
        "monitor seconds",
        len(y) / rate,
        "offset",
        start,
        "max steady RMS error",
        max(errors),
    )
    if not all(e < 0.0001 for e in errors):
        raise ValueError("Unexpected audio outside the transition guards")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
