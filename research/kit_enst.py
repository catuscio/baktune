"""Noncommercial external audit. Local ENST-Drums v1 only. See kit_enst.md."""

import argparse
import hashlib
import json
from bisect import bisect_left
from collections import Counter, defaultdict
from importlib import import_module
from pathlib import Path

import numpy as np
from scipy.io import wavfile

RATE = 44100
DIGESTS = {
    1: "7f3769064d5af6d51767e04a58652d22bbb92b525b7a6a12f865ccb6dafeb8c7",
    2: "fe1d87258cd280edc3f88af147539c239a073162c2890e076165c324f01348ca",
    3: "bf300254027b03dffdf996e741f9c582ebecf3c46ec77da0433443a781876c7a",
}
ROLES = {"kick": "kick", "snare": "snare", "hat": "hi-hat"}
CODES = {
    "bd": "kick",
    "sd": "snare",
    "sd-": "snare",
    "cs": "snare",
    "rs": "snare",
    "chh": "hat",
    "ohh": "hat",
}
TOLERANCES = (5, 10, 20, 30, 50)


def engine(paths):
    from analyze import onset_events
    from core.fusion import fuse
    from core.onsets import select

    by_mic = {role + "1": path for role, path in paths.items()}
    groups = {tag: onset_events(path, tag[:-1]) for tag, path in by_mic.items()}
    pre = {
        tag[:-1]: [(e.sample, e.editable) for e in select(events, "normal")]
        for tag, events in groups.items()
    }
    post = defaultdict(list)
    for tag, event in fuse(groups, by_mic, RATE):
        if select([event], "normal"):
            post[tag[:-1]].append((event.sample, event.editable))
    return {"raw": pre, "fused": post}


def compare(samples):
    librosa = import_module("librosa")
    if librosa.__version__ != "0.11.0":
        raise ValueError("Expected librosa 0.11.0")
    result = defaultdict(dict)
    for role, y in samples.items():
        for hop in (512, 128):
            hits = librosa.onset.onset_detect(
                y=y, sr=RATE, units="samples", hop_length=hop
            )
            result[f"librosa_{hop}"][role] = [(int(t), False) for t in hits]
    return result


def near(t, others):
    limit = round(0.010 * RATE)
    i = bisect_left(others, t - limit)
    return i < len(others) and others[i] <= t + limit


def describe_fp(counts, t, editable, previous, truth, foreign):
    """Exclusive proximity bins. They do not prove bleed or annotation error."""
    same = min((abs(t - u) for u in truth), default=RATE)
    distance, code = min(
        ((abs(t - u), label) for u, label in foreign), default=(RATE, "none")
    )
    if same <= round(0.020 * RATE):
        kind = "same20"
    elif distance <= round(0.020 * RATE):
        kind = "foreign20"
        counts["foreign_" + code] += 1
    elif same <= round(0.050 * RATE):
        kind = "same50"
    elif distance <= round(0.050 * RATE):
        kind = "foreign50"
    else:
        kind = "outside50"
    counts["fp_" + kind] += 1
    counts["editable_fp_" + kind] += int(editable)
    if not truth:
        counts["fp_role_absent"] += 1
        counts["editable_fp_role_absent"] += int(editable)
    if previous is None:
        gap = "first"
    else:
        gap = next(
            (
                str(ms)
                for ms in (20, 50, 100, 200)
                if t - previous <= round(ms * RATE / 1000)
            ),
            "long",
        )
    counts["fp_gap_" + gap] += 1


def measure(truth, foreign, quiet, events, ms):
    """One-to-one chronological pairing. Quiet is an audio proxy only."""
    limit = round(ms * RATE / 1000)
    others = [t for t, _ in foreign]
    joint = [near(t, others) for t in truth]
    counts = Counter(labels=len(truth), simultaneous=sum(joint), quiet=sum(quiet))
    i = 0
    previous = None
    for t, editable in sorted(events):
        prior, previous = previous, t
        while i < len(truth) and truth[i] < t - limit:
            i += 1
        if i == len(truth) or truth[i] > t + limit:
            counts["fp"] += 1
            counts["editable_fp"] += int(editable)
            counts["near_other_fp"] += int(near(t, others))
            if ms == 20:
                describe_fp(counts, t, editable, prior, truth, foreign)
            continue
        counts["tp"] += 1
        counts["editable_tp"] += int(editable)
        counts["quiet_tp"] += quiet[i]
        counts["simultaneous_tp"] += int(joint[i])
        counts["offset_frames"] += t - truth[i]
        i += 1
    counts["fn"] = len(truth) - counts["tp"]
    return counts


def references(waves, annotation):
    labels = []
    for line in annotation.read_text().splitlines():
        if not line.strip():
            continue
        time, code = line.split()
        labels.append((round(float(time) * RATE), code))
    labels.sort()
    for role, y in waves.items():
        truth = [t for t, k in labels if CODES.get(k) == role]
        others = [(t, k) for t, k in labels if CODES.get(k) != role]
        if truth and not (0 <= truth[0] <= truth[-1] < len(y)):
            raise ValueError("Annotation outside track")
        energy = [float(np.mean(y[t : t + round(RATE * 0.015)] ** 2)) for t in truth]
        q = float(np.quantile(energy, 0.25)) if len(energy) >= 4 else 0
        yield role, truth, others, [int(p < q) for p in energy]


def run(root, reference, drummer):
    folder = root / f"drummer_{drummer}"
    digest = hashlib.sha256()
    pooled = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))
    duration = 0
    files = sorted(
        path
        for path in (folder / "annotation").glob("*.txt")
        if "_phrase_" in path.name or "_solo_" in path.name
    )
    if len(files) != {1: 47, 2: 52, 3: 47}[drummer]:
        raise ValueError("Expected published phrases and solos")
    for annotation in files:
        paths = {
            role: folder / "audio" / mic / (annotation.stem + ".wav")
            for role, mic in ROLES.items()
        }
        waves = {}
        for p in [annotation, *paths.values()]:
            digest.update(
                p.relative_to(root).as_posix().encode() + b"\0" + p.read_bytes()
            )
        for role, path in paths.items():
            rate, y = wavfile.read(path)
            if rate != RATE or y.ndim != 1 or y.dtype != np.int16:
                raise ValueError("Expected PCM16 mono, 44.1 kHz")
            waves[role] = y.astype(np.float32) / 32768
        if len(set(map(len, waves.values()))) != 1:
            raise ValueError("Mismatched microphone durations")
        duration += len(waves["kick"])
        estimates = compare(waves) if reference else engine(paths)
        for role, truth, others, quiet in references(waves, annotation):
            for arm, results in estimates.items():
                for ms in TOLERANCES:
                    counts = measure(truth, others, quiet, results[role], ms)
                    pooled[arm][ms][role].update(counts)
                    pooled[arm][ms]["all"].update(counts)
    if digest.hexdigest() != DIGESTS[drummer]:
        raise ValueError("ENST input hash differs from verified take set")
    return {
        "input_sha256": digest.hexdigest(),
        "drummer": drummer,
        "takes": len(files),
        "duration_frames": duration,
        "pooled": pooled,
    }


def evaluate(root, reference, drummer):
    if drummer is not None:
        return run(root, reference, drummer)
    totals = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))
    performers = []
    for number in DIGESTS:
        item = run(root, reference, number)
        for arm, scores in item["pooled"].items():
            for ms, roles in scores.items():
                for role, counts in roles.items():
                    totals[arm][ms][role].update(counts)
        performers.append(item)
    return {"performers": performers, "pooled": totals}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--librosa", action="store_true")
    parser.add_argument("--drummer", type=int, choices=(1, 2, 3))
    args = parser.parse_args()
    print(
        json.dumps(
            evaluate(args.root, args.librosa, args.drummer), indent=2, sort_keys=True
        )
    )
