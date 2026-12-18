"""Synthetic mic attribution with pre-labelled candidates, no event detection.

Run PYTHONPATH=scripts python research/mic_evaluation.py [--test].
The primary metric is exact attribution per scene. A scene must retain all
genuine source frames and articulations, mark only bleed as bleed, attribute
duplicate/ambient captures to the right close mic and leave audio unchanged.
"""

import argparse
import hashlib
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np

from core.fusion import fuse
from core.onsets import OnsetEvent
from studio import audio_io


def scene(name, seed, rate):
    rng = np.random.default_rng(seed)
    n = rate // 6
    t = np.arange(n) / rate
    pos = n // 4
    shift = round(rng.uniform(0.001, 0.003) * rate)
    snare = (rng.normal(size=n) + np.sin(2 * np.pi * 183 * t)) * np.exp(-44 * t)
    kick = np.sin(2 * np.pi * 78 * t) * np.exp(-25 * t)
    tom = np.sin(2 * np.pi * 245 * t) * np.exp(-27 * t)
    cymbal = np.diff(rng.normal(size=n + 1)) * np.exp(-18 * t)
    captures = {}
    candidates = {}
    truth = set()

    def add(tag, x, offset=0, strength=1.0, label=None, primary=None):
        at = pos + offset
        audio = rng.normal(0, 0.0001, n)
        audio[at:] += 0.08 * x[: n - at]
        captures[tag] = audio
        role = tag.rstrip("0123456789")
        art = "ghost" if strength < 0.42 else None
        candidates[tag] = [
            OnsetEvent(
                at,
                "snare" if role == "bottom" else role,
                strength,
                0.9,
                1.0,
                (),
                art,
                True,
                art is None,
            )
        ]
        truth.add((tag, primary or tag, label))

    if name == "pair":
        add("snare1", snare)
        add("bottom1", -snare * 0.6, shift, primary="snare1")
    elif name == "delayed":
        add("snare1", snare)
        add("oh1", snare * 0.44, round(rate * 0.005), primary="snare1")
        add("room1", -snare * 0.22, round(rate * 0.008), primary="snare1")
    elif name == "weak_bleed":
        add("snare1", snare)
        add("tom1", -snare * 0.09, shift, 0.21, label="bleed", primary="snare1")
    elif name == "ghost":
        add("kick1", kick)
        add("snare1", snare * 0.11 + kick * 0.18, shift, 0.23, label="ghost")
    elif name == "coincident":
        add("kick1", kick)
        add("snare1", snare, 0, 0.9)
        add("bottom1", -snare * 0.6, shift, 0.7, primary="snare1")
    elif name == "two_toms":
        add("tom1", tom)
        add("tom2", np.sin(2 * np.pi * 128 * t) * np.exp(-22 * t), shift, 0.77)
    elif name == "independent_oh":
        add("kick1", kick)
        add("oh1", cymbal, shift)
    elif name == "room":
        add("snare1", snare)
        add("room1", snare * 0.28 + 0.04 * cymbal, shift, 0.7, primary="snare1")
    elif name == "other_bleed":
        add("kick1", kick)
        add("snare1", snare, 0, 0.85)
        add("tom1", snare * 0.07, shift, 0.24, label="bleed", primary="snare1")
    else:
        raise ValueError(name)
    return captures, candidates, truth


def check(folder, name, seed, rate):
    captures, groups, truth = scene(name, seed, rate)
    paths = {tag: folder / (tag + ".wav") for tag in captures}
    for tag, x in captures.items():
        audio_io.write(paths[tag], x, rate, subtype="PCM_24")

    def digest():
        return [hashlib.sha256(p.read_bytes()).digest() for p in paths.values()]

    before = digest()
    result = fuse(groups, paths, rate)
    if digest() != before:
        raise AssertionError("Source changed")
    found = set()
    for tag, event in result:
        if event.sample != groups[tag][0].sample or not event.protected:
            raise AssertionError("Source timing or protection changed")
        if event.articulation == "bleed":
            if event.editable:
                raise AssertionError("Bleed made editable")
            found.add((tag, event.sources[1], "bleed"))
        else:
            found.add((tag, tag, event.articulation))
            found.update((s, tag, None) for s in event.sources if s != tag)
    return found == truth


def stress(folder):
    """Vary independent snare amplitude under a delayed copy of the kick."""
    for gain in (0, 0.02, 0.05, 0.08, 0.12, 0.16, 0.24):
        count = 0
        for seed in range(1000, 1010):
            for rate in (24000, 44100, 48000):
                audio, groups, _ = scene("ghost", seed, rate)
                offset = groups["snare1"][0].sample - groups["kick1"][0].sample
                shared = np.roll(audio["kick1"], offset) * 0.18
                audio["snare1"] = shared + (audio["snare1"] - shared) * gain / 0.11
                paths = {k: folder / (k + ".wav") for k in audio}
                for k, x in audio.items():
                    audio_io.write(paths[k], x, rate, subtype="PCM_24")
                result = fuse(groups, paths, rate)
                count += dict(result)["snare1"].articulation == "ghost"
        print(gain, count, "/30 retained")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--stress", action="store_true")
    args = parser.parse_args()
    scores = Counter()
    with tempfile.TemporaryDirectory() as root:
        if args.stress:
            stress(Path(root))
            raise SystemExit(0)
        for kind in (
            "pair",
            "delayed",
            "weak_bleed",
            "ghost",
            "coincident",
            "two_toms",
            "independent_oh",
            "room",
            "other_bleed",
        ):
            for sample_rate in (24000, 44100, 48000):
                for i in range(10):
                    scores[kind] += check(
                        Path(root), kind, i + (900 if args.test else 100), sample_rate
                    )
    print(dict(scores), sum(scores.values()), "/270")
