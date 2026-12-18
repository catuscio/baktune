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


def _position(stream, offset: int, frames: int):
    if offset < 0 or offset + frames > len(stream):
        raise ValueError("Edit outside source")
    stream.seek(offset)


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
                or x.subtype not in ("PCM_16", "PCM_24", "FLOAT")
            ):
                raise ValueError("Check format, rate and length: " + dst)
            channels += y.channels
            floating = y.subtype == "FLOAT"
            unit = 1 if floating else 2 ** (int(y.subtype[-2:]) - 1)
            errors = 0
            peak = 0
            first = None
            for a, b, d, fade in spans:
                for j in range(a, b, 65536):
                    n = min(b - j, 65536)

                    offset = start + j - d
                    _position(x, offset, n)
                    if (
                        fade is None
                        and not floating
                        and isinstance(x, audio_io.WaveReader)
                        and isinstance(y, audio_io.WaveReader)
                    ):
                        if x.read_pcm(n) == y.read_pcm(n):
                            continue
                        # Decode a mismatching block for the original per-frame
                        # error count, first bad frame and maximum LSB delta.
                        x.seek(offset)
                        y.seek(j)
                    expected = x.read(n, always_2d=True)
                    if fade is not None:
                        e, curve = fade
                        idx = np.arange(j - a, j - a + n)
                        # Reconstruct the render's endpoint-inclusive ramp even
                        # across read blocks, without using the rendering helper.
                        phase = np.pi * idx / (b - a - 1)
                        if floating:
                            phase = idx * (np.pi / (b - a - 1))
                            if j + n == b:
                                phase[-1] = np.pi
                        f = (0.5 - 0.5 * np.cos(phase))[:, None]
                        norm = ((1 - f) ** 2 + f**2) ** {
                            "linear_sum": 0,
                            "half": 0.25,
                            "power": 0.5,
                        }[curve]
                        _position(x, start + j - e, n)
                        other = x.read(n, always_2d=True)
                        if floating:
                            expected = expected * ((1 - f) / norm) + other * (f / norm)
                        else:
                            # Retain the legacy integer verifier's rounding diagnostics.
                            expected = (expected * (1 - f) + other * f) / norm
                        # Legacy fades can differ by one code, but that tolerance
                        # must never disguise a clipped theoretical waveform.
                        if not floating and (
                            expected.min() < -1
                            or np.rint(expected.max() * unit) >= unit
                        ):
                            raise ValueError("Fade overload: " + dst)
                    actual = y.read(n, always_2d=True)
                    if floating:
                        # Unlike quantized legacy PCM, a float32 file must match
                        # every rounded bit of both the unmixed and faded spans.
                        with np.errstate(over="ignore"):
                            target = expected.astype("<f4")
                        if (
                            not np.isfinite(target).all()
                            or not np.isfinite(actual).all()
                        ):
                            raise ValueError("Nonfinite float32 audio: " + dst)
                        diff = np.abs(actual - target)
                        changed = actual.astype("<f4").view("<u4") != target.view("<u4")
                        bad = np.flatnonzero(changed.any(axis=1))
                    else:
                        diff = np.abs(actual - expected) * unit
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
                    "max_error_float" if floating else "max_error_lsb": peak,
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
