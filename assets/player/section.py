"""Render a static HTML player with aligned, per-section PCM layers."""

import base64
import hashlib
import io
import json
import re
from pathlib import Path
from typing import TypedDict

import audio_io


class _Track(TypedDict):
    key: str
    label: str
    version: bool
    boost: float
    sha256: str


def write_section(
    root, number: int, rate: int, info, versions, parts, *, mode: str = "review"
) -> dict[str, str]:
    """Each layer is (key, display name, frames x channels, optional max dB)."""
    import numpy as np

    layers = versions + parts
    ids = {z[0] for z in versions}
    if len({z[0] for z in layers}) != len(layers) or mode not in ("review", "final"):
        raise ValueError("Need distinct IDs and a supported mode")
    if mode == "review" and not {"A", "B"} <= ids:
        raise ValueError("Need A and B")
    if mode == "final" and (len(ids) != 1 or not re.fullmatch("[A-Z]", versions[0][0])):
        raise ValueError("Final mode needs one version")
    if type(number) is not int or number < 1 or not rate or not len(layers[0][2]):
        raise ValueError("Invalid section")
    if "n" in info and info["n"] != number:
        raise ValueError("Wrong section number")
    frames = len(layers[0][2])
    peak = np.zeros((frames, 2))
    for i, (key, _, wav, *options) in enumerate(layers):
        if wav.shape not in [(frames, 1), (frames, 2)] or not np.isfinite(wav).all():
            raise ValueError(key)
        boost = options[0] if options else 0
        if not np.isfinite(boost) or not 0 <= boost <= 24:
            raise ValueError("Invalid monitoring headroom")
        bound = abs(wav) * 10 ** (boost / 20)
        if i < len(versions):
            np.maximum(peak, bound, out=peak)
        else:
            peak += bound
        del bound
    gain = 0.88 / max(float(np.max(peak)), 0.001)
    del peak
    audio = []
    tracks: list[_Track] = []
    for i, (key, label, wav, *options) in enumerate(layers):
        f = io.BytesIO()
        audio_io.write(f, wav * gain, rate, subtype="PCM_16")
        tracks.append(
            {
                "key": key,
                "label": label,
                "version": i < len(versions),
                "boost": options[0] if options else 0,
                "sha256": hashlib.sha256(f.getvalue()).hexdigest(),
            }
        )
        audio.append(base64.b64encode(f.getvalue()).decode())
    folder = Path(root) / f"{number:02}"
    folder.mkdir(parents=True, exist_ok=True)
    meta = dict(info, n=number, rate=rate, frames=frames, tracks=tracks, gain=gain)
    with (folder / "data.js").open("x", encoding="utf8") as output:
        output.write("const info=")
        json.dump(meta, output, allow_nan=False)
        output.write(",audio=")
        json.dump(audio, output)
    return {t["key"]: t["sha256"] for t in tracks if t["version"]}
