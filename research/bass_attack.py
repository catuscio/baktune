"""Independent score and power checks for early spectral markers. Local files only."""

import argparse
import hashlib
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
from bass_refine import measure
from groove_transfer import match
from scipy.io.wavfile import write
from scipy.ndimage import maximum_filter1d

from performance_analysis import _measure
from studio import audio_io


def anchors(x, r):
    """First 1 ms power crossing after a quiet gap, independent of the detector."""
    n = round(r / 1000)
    amp = np.mean(x[: len(x) // n * n].reshape(-1, n) ** 2, axis=1)
    ref = maximum_filter1d(amp, 161)
    rise = (amp > 0.02 * ref) & (amp > 1e-9)
    a = np.flatnonzero(
        rise & (np.arange(len(amp)) > 40) & (np.arange(len(amp)) < len(amp) - 50)
    )
    pre = amp[a[:, None] - np.arange(1, 31)]
    post = amp[a[:, None] + np.arange(30)]
    clean = (
        (pre.max(1) < 0.02 * ref[a])
        & (pre.mean(1) < 0.001 * ref[a])
        & (post.mean(1) > 0.10 * ref[a])
        & (post[:, :8].mean(1) > 0.05 * ref[a])
    )
    return a[clean] * n / r


def score_clock(z, k):
    beats = np.loadtxt(
        io.BytesIO(z.read("misc/beats_csv/" + k + "_beats.csv")), delimiter=","
    )[:, 0]
    score = ET.fromstring(z.read("misc/music_xml/" + k + ".xml"))
    pos = 0
    starts = []
    for note in score.findall(".//note"):
        if note.find("pitch") is not None and note.find(".//tie[@type='stop']") is None:
            starts.append(pos)
        pos += int(note.findtext("duration", "0"))
    v = np.array(starts) / int(score.findtext(".//divisions", "0"))
    return v * (beats[-1] - beats[0]) / (len(beats) - 1)


def audit(root):
    offsets = defaultdict(list)
    counts = defaultdict(Counter)
    with ZipFile(root / "bass.zip") as z:
        for i in range(1, 18):
            k = f"{i:03d}"
            events = ET.fromstring(z.read("annotation/" + k + ".xml")).findall(
                ".//event"
            )
            t = np.array([float(a.findtext("onsetSec", "")) for a in events])
            fs = all(a.findtext("excitationStyle") == "FS" for a in events)
            tm = score_clock(z, k)
            wav = io.BytesIO(z.read("audio/" + k + ".wav"))
            x, r = audio_io.read(wav, always_2d=True)
            q = anchors(x[:, 0], r)
            wav.seek(0)
            origins = {}
            points = _measure(wav, 100, None, "bass", "finger", origins=origins)[0]
            # Only late corrections may move a marker after its original sample.
            before = np.array([min(a, origins.get(a, a)) for a in points]) / r
            current = np.asarray(points) / r
            for group in ("all", "FS" if fs else "other"):
                counts[group].update(
                    takes=1,
                    notes=len(t),
                    score=sum(1 for _ in match(t, tm, 0.00025)),
                    anchors=len(q),
                )
                for j, idx in match(q, t, 0.08):
                    near = np.argmin(abs(before - q[j]))
                    offsets[group].append(
                        1000 * (np.array([before[near], current[near], t[idx]]) - q[j])
                    )
    for group, rows in offsets.items():
        a = np.array(rows)
        print(
            group,
            dict(counts[group]),
            len(rows),
            np.sum(abs(a) <= 5, axis=0),
            np.median(a, axis=0).round(2),
        )


def fashion(path, rr):
    with path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    if digest != "3beaa956b8ff97d9f0e7f31d263453fe113a2d07d4be99146b3590c8f5dd5442":
        raise ValueError("Expected Fashionbass v1.001")
    rate = 44100
    banks = {}
    with ZipFile(path) as z:
        for n in sorted(z.namelist()):
            if not n.endswith(f"_rr{rr}.wav"):
                continue
            folder = Path(n).parent.name
            wave, r = audio_io.read(io.BytesIO(z.read(n)))
            assert r == rate and wave.ndim == 1
            if folder == "notes":
                pitch, vel, _ = Path(n).stem.split("_")
                banks.setdefault(vel, {})[pitch] = wave[:rate]
            else:
                banks.setdefault(folder, {})[
                    Path(n).stem.split("_")[0] if folder == "release" else n
                ] = wave
    pitches = sorted(banks["ff"])
    assert len(pitches) == 19
    for j, vel in enumerate(("pp", "p", "mf", "f", "ff")):
        for seed in range(15):
            rng = np.random.default_rng(146981 + rr * 10000 + j * 100 + seed)
            starts = np.rint(rate * np.cumsum(rng.uniform(0.16, 0.36, 12))).astype(int)
            pattern = np.repeat(rng.choice(pitches, 6), 2)
            for mode in ("rest", "ring", "stop", "clatter"):
                y = np.zeros(starts[-1] + 2 * rate)
                for i, (p, note) in enumerate(zip(starts, pattern, strict=True)):
                    next_t = starts[i + 1] if i + 1 < len(starts) else p + rate // 2
                    duration = (
                        next_t - p + (rate // 12 if mode == "ring" else -rate // 18)
                    )
                    x = banks[vel][note][:duration].copy()
                    x[:10] *= np.sin(np.linspace(0, np.pi / 2, 10)) ** 2
                    fade = rate // 10 if mode == "ring" else rate // 170
                    x[-fade:] *= np.cos(np.linspace(0, np.pi / 2, fade)) ** 2
                    y[p : p + len(x)] += x * 0.55
                    if mode == "stop":
                        release = banks["release"][note]
                        y[p + duration : p + duration + len(release)] += release * 0.12
                    if mode == "clatter":
                        noise = banks["noises"][rng.choice(list(banks["noises"]))]
                        y[p + duration : p + duration + len(noise)] += noise * 0.05
                w = io.BytesIO()
                write(w, rate, y.astype("f"))
                w.seek(0)
                yield "fashion", vel + "-" + mode, w, starts / rate


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--audit", type=Path)
    mode.add_argument("--fashion", type=Path)
    args = parser.parse_args()
    if args.audit:
        audit(args.audit)
    else:
        for rr in (1, 2, 3):
            for _, key, w, t in fashion(args.fashion, rr):
                g = "dev" if rr == 1 else "transfer"
                print(json.dumps(measure(g, key, w, t, True, later=True)), flush=True)
