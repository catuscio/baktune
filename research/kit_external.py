"""External drum checks. Local inputs, no downloads or edits. See kit_external.md."""

import argparse
import csv
import hashlib
import io
import json
import tempfile
from collections import Counter, defaultdict
from importlib import import_module
from itertools import permutations
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.io import wavfile

from analyze import onset_events
from core.fusion import fuse
from core.onsets import select

RATE = 44100
MICS = {
    "kick1": "Kdrum_front",
    "kick2": "Kdrum_back",
    "snare1": "Snare_top",
    "bottom1": "Snare_bottom",
    "hat1": "Hihat",
    "tom1": "Tom1",
}
SAMPLES = {
    "kick": "Kdrum_with_contact",
    "snare": "Snare",
    "hat": "Hihat_closed",
    "tom": "Tom1",
}
NOTES = {
    36: "kick",
    37: "snare",
    38: "snare",
    40: "snare",
    42: "hat",
    44: "hat",
    46: "hat",
    48: "tom",
    50: "tom",
    45: "tom",
    47: "tom",
    43: "tom",
    58: "tom",
}
PAIRS = {"kick": ("kick1", "kick2"), "snare": ("snare1", "bottom1")}


def verify(files, expected):
    digest = hashlib.sha256()
    for p in sorted(files):
        digest.update(p.name.encode() + b"\0" + p.read_bytes())
    if digest.hexdigest() != expected:
        raise ValueError("Input collection differs from the frozen set")


def measure(truth, events, ms):
    """Pooled chronological one-to-one matching, including false eligibility."""
    result = Counter(labels=len(truth), ghosts=sum(g for _, g in truth))
    limit = round(ms * RATE / 1000)
    i = 0
    for e in sorted(events, key=lambda e: e.sample):
        while i < len(truth) and truth[i][0] < e.sample - limit:
            i += 1
        if i == len(truth) or truth[i][0] > e.sample + limit:
            result["fp"] += 1
            result["editable_fp"] += int(e.editable)
            continue
        result["tp"] += 1
        result["editable_tp"] += int(e.editable)
        if truth[i][1]:
            result["ghost_tp"] += 1
            result["ghost_editable"] += int(e.editable)
        i += 1
    result["fn"] = result["labels"] - result["tp"]
    return result


def mdb(root):
    sources = sorted(root.glob("*_Drum.wav"))
    verify(
        [*sources, *root.glob("*_subclass.txt")],
        "51995d04e1449d07f60852f85c19366bf7b03694ca39a0d5bb38f85fdf82e236",
    )
    out = defaultdict(Counter)
    tracks = {}
    for path in sources:
        name = path.stem.removesuffix("_Drum")
        rows = (root / (name + "_subclass.txt")).read_text().splitlines()
        notes = sorted((float(t), label) for t, label in map(str.split, rows))
        truth = []
        for i, (at, label) in enumerate(notes):
            frame = round(at * RATE)
            if truth and frame - truth[-1][0] <= round(0.010 * RATE):
                continue
            solo = label == "SDG" and all(
                abs(at - t) > 0.030 for j, (t, _) in enumerate(notes) if j != i
            )
            truth.append((frame, solo))
        events = select(onset_events(path, "drum"), "normal")
        for ms in (5, 10, 20):
            result = measure(truth, events, ms)
            out[str(ms)].update(result)
            if ms == 20:
                tracks[name] = result
    return {"pooled": out, "tracks_20": tracks}


def library(root, reserve=False):
    sf = import_module("soundfile")

    verify(
        root.glob("*.flac"),
        "0dd3fb547f343095b22a6df564e887b1ad10a216b4394de8f6878ec8fbc23deb"
        if reserve
        else "a0b4361e0c4ac7601cc03261b38a05ad99d538c55866c19dcc27a69983604902",
    )
    bank = {}
    for role, name in SAMPLES.items():
        notes = []
        for p in sorted(root.glob(f"*-{name}-Snare_top.flac")):
            data = []
            for mic in MICS.values():
                x, sr = sf.read(p.with_name(p.name.replace("Snare_top", mic)))
                if sr != RATE or x.ndim != 1:
                    raise ValueError("Expected 44.1 kHz mono")
                data.append(x)
            y = np.array(data)
            direct = abs(y[list(MICS).index(role + "1")])
            notes.append(
                (float(direct.max()), int(np.argmax(direct >= 0.10 * direct.max())), y)
            )
        bank[role] = sorted(notes, key=lambda a: a[0])
    return bank


def schedules(path, validation, reserve=False, transfer=False):
    mido = import_module("mido")
    from groove_transfer import DIGEST

    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Expected GMD v1.0.0")
    with ZipFile(path) as z:
        rows = csv.DictReader(io.StringIO(z.read("groove/info.csv").decode()))
        counts = Counter()

        def order(r):
            return (
                hashlib.sha256(r["id"].encode()).hexdigest()
                if reserve and not transfer
                else r["id"]
            )

        for row in sorted(rows, key=order):
            if transfer:
                if (
                    row["split"] != "test"
                    or row["session"].endswith("/eval_session")
                    or row["beat_type"] != "beat"
                    or float(row["duration"]) < 20
                ):
                    continue
            elif reserve:
                if (
                    row["split"] != "train"
                    or row["beat_type"] != "beat"
                    or float(row["duration"]) < 20
                    or counts[row["drummer"]] >= 6
                ):
                    continue
                counts[row["drummer"]] += 1
            elif validation:
                if (
                    row["split"] != "validation"
                    or row["beat_type"] != "beat"
                    or float(row["duration"]) < 20
                ):
                    continue
            elif not row["session"].endswith("/eval_session") or row["split"] != "test":
                continue
            notes = []
            elapsed = 0.0
            for msg in mido.MidiFile(
                file=io.BytesIO(z.read("groove/" + row["midi_filename"]))
            ):
                elapsed += msg.time
                if elapsed >= 20:
                    break
                if msg.type == "note_on" and msg.velocity and msg.note in NOTES:
                    notes.append(
                        (round((elapsed + 0.5) * RATE), NOTES[msg.note], msg.velocity)
                    )
            yield notes


def render(notes, bank, frames, gains=None):
    tracks = np.zeros((len(MICS), frames))
    truth = defaultdict(list)
    for t, role, v in notes:
        samples = bank[role]
        _, lead, wave = samples[round((v - 1) * (len(samples) - 1) / 126)]
        a = t - lead
        b = min(frames, a + wave.shape[1])
        tracks[:, a:b] += wave[:, : b - a]
        truth[role].append((t, v <= 45))
    if gains is not None:
        tracks *= gains
    return np.rint(tracks * 28000 / np.max(abs(tracks))).astype("<i2"), truth


def detect(tracks, folder):
    groups = {}
    paths = {}
    for tag, x in zip(MICS, tracks, strict=True):
        path = folder / (tag + ".wav")
        wavfile.write(path, RATE, x)
        paths[tag] = path
        groups[tag] = onset_events(path, "snare" if tag == "bottom1" else tag[:-1])
    merged = defaultdict(list)
    for tag, e in fuse(groups, paths, RATE):
        if tag != "bottom1" and select([e], "normal"):
            merged[tag[:-1]].append(e)
    return {k: select(v, "normal") for k, v in groups.items()}, merged


def alignment(truth, pre, post, pairs):
    for voice, tags in PAIRS.items():
        counts = pairs[voice]
        for t, _ in truth[voice]:
            counts["labels"] += 1
            raw = [
                [e for e in pre[tag] if abs(e.sample - t) <= round(0.005 * RATE)]
                for tag in tags
            ]
            if not all(raw):
                continue
            counts["both"] += 1
            candidates = [
                e
                for e in post[voice]
                if abs(e.sample - t) <= round(0.005 * RATE)
                and set(tags) <= set(e.sources)
            ]
            if candidates:
                counts["paired"] += 1
                if not all(
                    any(e.sample == a.sample for events in raw for a in events)
                    for e in candidates
                ):
                    raise ValueError("New frame introduced by fusion")
                clocks = [
                    min(events, key=lambda e: abs(e.sample - t)).sample
                    for events in raw
                ]
                counts["sum_abs_lag_frames"] += abs(clocks[0] - clocks[1])


def drs(folder, root, midi, validation, reserve=False, transfer=False):
    bank = library(root, reserve)
    timing = defaultdict(Counter)
    delays = {}
    for role, samples in bank.items():
        for mic in PAIRS.get(role, (role + "1",)):
            lags = []
            for _, lead, channels in samples:
                x = abs(channels[list(MICS).index(mic)])
                lags.append((int(np.argmax(x >= 0.10 * x.max())) - lead) * 1000 / RATE)
            delays[mic] = np.percentile(lags, [10, 50, 90]).round(3).tolist()
    scores = defaultdict(Counter)
    pairs = defaultdict(Counter)
    digest = hashlib.sha256()
    takes = 0
    preamp = np.random.default_rng(475219)
    for notes in schedules(midi, validation, reserve, transfer):
        takes += 1
        gains = 10 ** (preamp.uniform(-3, 3, (len(MICS), 1)) / 20) if transfer else None
        x, truth = render(notes, bank, 21 * RATE, gains)
        digest.update(x.tobytes())
        digest.update(json.dumps(notes).encode())
        pre, post = detect(x, folder)
        alignment(truth, pre, post, pairs)
        for voice in SAMPLES:
            result = measure(truth[voice], post[voice], 5)
            for tolerance in (2, 10, 20):
                timing[f"{voice}-{tolerance}"].update(
                    measure(truth[voice], post[voice], tolerance)
                )
            scores[voice].update(result)
            scores["all"].update(result)
            scores["before_primary"].update(measure(truth[voice], pre[voice + "1"], 5))
    # Matched source controls. Each ordered pair gets the same 12 probes.
    cases = [
        (a, b, gap, level)
        for a, b in permutations(SAMPLES, 2)
        for gap in (-4, 0, 4)
        for level in (20, 28, 36, 44)
    ]
    rng = np.random.default_rng(84091)
    rng.shuffle(cases)
    width = RATE
    for active in (False, True):
        notes = []
        for i, (leader, other, gap, level) in enumerate(cases):
            t = width * i + RATE // 4
            notes.append((t, leader, 112))
            if active:
                notes.append((t + round(gap * RATE / 1000), other, level))
        x, truth = render(sorted(notes), bank, width * len(cases))
        digest.update(x.tobytes())
        _, post = detect(x, folder)
        for i, (_, other, gap, _) in enumerate(cases):
            t = width * i + RATE // 4 + round(gap * RATE / 1000)
            group = scores["present" if active else "absent"]
            group["probes"] += 1
            near = [e for e in post[other] if abs(e.sample - t) <= round(0.005 * RATE)]
            group["marked"] += int(bool(near))
            group["editable"] += int(any(e.editable for e in near))
    return {
        "timing": timing,
        "mic_delay_ms": delays,
        "takes": takes,
        "input_sha256": digest.hexdigest(),
        "scores": scores,
        "pairs": pairs,
    }


def transfer_passes(baseline, current):
    """GMD test beats outside eval sessions, with independent preamp gains."""
    if baseline["input_sha256"] != current["input_sha256"] or current["takes"] != 30:
        raise ValueError("Expected 30 identical transfer inputs")
    old, new = (r["scores"] for r in (baseline, current))
    return (
        new["all"]["fp"] < old["all"]["fp"]
        and new["all"]["editable_fp"] <= old["all"]["editable_fp"]
        and all(
            new["all"][key] >= old["all"][key]
            for key in ("tp", "ghost_tp", "editable_tp")
        )
        and new["present"]["marked"] >= old["present"]["marked"]
        and new["present"]["editable"] >= old["present"]["editable"]
    )


def reserve_passes(baseline, current):
    """Frozen Muldjord transfer gate vs the previous combined engine."""
    for report in (baseline, current):
        if (
            report["input_sha256"]
            != "35030ab2da267f35af31c4f13b9f6e57827fcda19c5ab40f1033d970d6bc0173"
            or report["takes"] != 57
            or report["scores"]["all"]["labels"] != 7114
            or report["scores"]["present"]["probes"] != 144
        ):
            raise ValueError("Unexpected Muldjord control inputs")
    old, new = (r["scores"]["all"] for r in (baseline, current))
    return (
        new["tp"] * (old["labels"] + old["tp"] + old["fp"])
        > old["tp"] * (new["labels"] + new["tp"] + new["fp"])
        and new["editable_fp"] <= old["editable_fp"]
        and all(new[k] * 100 >= old[k] * 99 for k in ("tp", "ghost_tp", "editable_tp"))
        and current["scores"]["present"]["marked"]
        >= baseline["scores"]["present"]["marked"] - 2
    )


def passes(baseline, current):
    """Paired validation gate. Only compare the same archived human schedules."""
    if baseline["input_sha256"] != current["input_sha256"] or current["takes"] != 42:
        raise ValueError("Expected matched validation inputs")
    old, new = (report["scores"]["all"] for report in (baseline, current))
    if old["labels"] != new["labels"] or new["labels"] != 5551:
        raise ValueError("Validation label count changed")

    def f1(counts):
        return 2 * counts["tp"] / (2 * counts["tp"] + counts["fp"] + counts["fn"])

    return (
        new["editable_fp"] < old["editable_fp"]
        and f1(new) > f1(old)
        and old["tp"] - new["tp"] < 0.01 * old["labels"]
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mdb", type=Path)
    parser.add_argument("--drs", type=Path)
    parser.add_argument("--muldjord", type=Path)
    parser.add_argument("--midi", type=Path)
    parser.add_argument("--transfer", action="store_true")
    parser.add_argument("--validation", action="store_true")
    parser.add_argument(
        "--against", type=Path, help="Baseline validation JSON for a paired gate"
    )
    args = parser.parse_args()
    if args.transfer and (
        args.validation or args.mdb or not (args.drs or args.muldjord)
    ):
        parser.error("Use --transfer with one drum kit and --midi.")
    if (args.validation and not args.drs) or (
        args.against and not (args.validation or args.muldjord or args.transfer)
    ):
        parser.error(
            "--against needs --muldjord or --drs with --validation or --transfer. Both need --midi."
        )
    if not args.muldjord and (
        not (args.mdb or args.drs) or bool(args.drs) != bool(args.midi)
    ):
        parser.error("Supply --mdb and/or both --drs and --midi")
    report = {}
    if args.muldjord:
        if args.drs or args.mdb or not args.midi:
            parser.error("Supply --muldjord and --midi alone")
        MICS = {
            "kick1": "KdrumR",
            "snare1": "Snare_top",
            "bottom1": "Snare_bottom",
            "hat1": "Hihat",
            "tom1": "Tom1",
        }
        SAMPLES = {
            "kick": "KdrumR",
            "snare": "Snare",
            "hat": "HihatClosed",
            "tom": "Tom1",
        }
        del PAIRS["kick"]
        with tempfile.TemporaryDirectory() as tmp:
            report["muldjord"] = drs(
                Path(tmp), args.muldjord, args.midi, False, True, args.transfer
            )
    if args.mdb:
        report["mdb"] = mdb(args.mdb)
    if args.drs:
        with tempfile.TemporaryDirectory() as tmp:
            report["drs"] = drs(
                Path(tmp), args.drs, args.midi, args.validation, transfer=args.transfer
            )
    if args.against:
        baseline = json.loads(args.against.read_text())
        if args.transfer:
            kit = "muldjord" if args.muldjord else "drs"
            report["passed"] = transfer_passes(baseline[kit], report[kit])
        elif args.muldjord:
            report["passed"] = reserve_passes(baseline["muldjord"], report["muldjord"])
        else:
            report["passed"] = passes(baseline["drs"], report["drs"])
    print(json.dumps(report, indent=2, sort_keys=True))
    if report.get("passed") is False:
        raise SystemExit(1)
