"""Check dry PCM slices against a shared sample edit map. No DAW writes."""

import json
import sys
from pathlib import Path

import numpy as np

from studio import audio_io


def channel_sources(path, spec):
    """Resolve zero-based column indices in file order, then L/R within a file."""
    base = Path(path).parent
    return [
        (base / src, base / dst, side)
        for src, dst in spec["pairs"]
        for side in range(audio_io.info(base / dst).channels)
    ]


def channel_at(channels, index):
    if type(index) is not int or not 0 <= index < len(channels):
        raise ValueError("Invalid channel index")
    return channels[index]


def _source(stream, offset: int, frames: int):
    if offset < 0 or offset + frames > len(stream):
        raise ValueError("Edit outside source")
    stream.seek(offset)
    return stream.read(frames, always_2d=True)


def check(path):
    path = Path(path)
    spec = json.loads(path.read_text())
    start, length, rate = (spec[k] for k in ("start", "frames", "rate"))
    pairs = spec["pairs"]
    if (
        not all(type(i) is int for i in (start, length, rate))
        or start < 0
        or min(length, rate) < 1
        or not pairs
    ):
        raise ValueError("Invalid range or insufficient mic pairs")
    spans = []
    last = delay = 0
    for entry in spec["edits"]:
        j, new, size = entry[:3]
        curve = entry[3] if len(entry) == 4 else "linear_sum"
        if len(entry) not in (3, 4) or curve not in ("linear_sum", "half", "power"):
            raise ValueError("Unknown curve")
        if (
            not all(type(i) is int for i in (j, new, size))
            or not last <= j < j + size <= length
            or size < 2
        ):
            raise ValueError("Invalid or overlapping fade")
        spans.extend([(last, j, delay, None), (j, j + size, delay, (new, curve))])
        last, delay = j + size, new
    if delay:
        raise ValueError("Last edit must return to zero delay")
    spans.append((last, length, delay, None))
    results = []
    channels = 0
    seen = set()
    for src, dst in pairs:
        files = [(path.parent / p).resolve() for p in (src, dst)]
        for p in files:
            info = p.stat()
            identity = info.st_dev, info.st_ino
            if identity in seen:
                raise ValueError("Duplicate mic path")
            seen.add(identity)
        with audio_io.reader(files[0]) as x, audio_io.reader(files[1]) as y:
            if (
                x.samplerate != rate
                or y.samplerate != rate
                or start + length > len(x)
                or len(y) != length
                or x.channels != y.channels
                or x.subtype != y.subtype
                or x.subtype not in ("PCM_16", "PCM_24")
            ):
                raise ValueError("Check format, rate and length: " + dst)
            channels += y.channels
            unit = 2 ** (int(y.subtype[-2:]) - 1)
            errors = 0
            peak = 0
            first = None
            for a, b, d, fade in spans:
                for j in range(a, b, 65536):
                    n = min(b - j, 65536)

                    expected = _source(x, start + j - d, n)
                    if fade is not None:
                        e, curve = fade
                        f = (
                            0.5
                            - 0.5
                            * np.cos(np.pi * np.arange(j - a, j - a + n) / (b - a - 1))
                        )[:, None]
                        norm = ((1 - f) ** 2 + f**2) ** {
                            "linear_sum": 0,
                            "half": 0.25,
                            "power": 0.5,
                        }[curve]
                        other = _source(x, start + j - e, n)
                        expected = (expected * (1 - f) + other * f) / norm
                        # Legacy fades can differ by one code, but that tolerance
                        # must never disguise a clipped theoretical waveform.
                        if (
                            expected.min() < -1
                            or np.rint(expected.max() * unit) >= unit
                        ):
                            raise ValueError("Fade overload: " + dst)
                    diff = np.abs(y.read(n, always_2d=True) - expected) * unit
                    bad = np.flatnonzero(
                        diff.max(axis=1) > (0 if fade is None else 1.000001)
                    )
                    if len(bad) and first is None:
                        first = j + int(bad[0])
                    errors += len(bad)
                    peak = max(peak, float(diff.max()))
            results.append(
                {
                    "file": dst,
                    "bad_frames": errors,
                    "first_bad_frame": first,
                    "max_error_lsb": peak,
                }
            )
    return {
        "map_match": not any(r["bad_frames"] for r in results),
        "channels": channels,
        "fades": len(spec["edits"]),
        "tracks": results,
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: uv run --locked scripts/check_group.py manifest.json")
    report = check(sys.argv[1])
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(0 if report["map_match"] else 1)
