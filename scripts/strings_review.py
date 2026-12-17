"""Generate private guitar and bass review windows from aligned WAVs."""

import argparse
import json
from pathlib import Path

import numpy as np

from core.audio import working_divisor
from core.events import contour, detect, landmarks
from core.join_review import reuses_audio
from core.phrase import phrase
from core.splice import edit
from studio import audio_io, write_section
from studio import render as page


def positions(values, length):
    if (
        not isinstance(values, list)
        or any(type(t) is not int or not 0 <= t < length for t in values)
        or values != sorted(set(values))
    ):
        raise ValueError("Expected increasing section-relative sample positions")
    return values


def section(s, bpm, instrument, ko, dest, number, analyze, *, fingerprint=None):
    first, last = s["first"], s["last"]
    path = Path(s["target"])
    rate = audio_io.info(path).samplerate
    bar = rate * 240 / bpm
    origin = s.get("source_first", 1)
    start = round((first - origin) * bar)
    length = round((last - origin + 1) * bar) - start
    if (
        not 1 <= origin <= first <= last
        or length > rate * 20
        or not 8000 <= rate <= 192000
    ):
        raise ValueError("Select up to 20 seconds at 8–192 kHz")
    used = set()

    def read(p):
        stat = Path(p).stat()
        key = stat.st_dev, stat.st_ino
        if key in used:
            raise ValueError("Duplicate performance path")
        used.add(key)
        wav, r = audio_io.read(p, start=start, frames=length, always_2d=True)
        if (
            r != rate
            or len(wav) != length
            or wav.shape[1] > 2
            or not np.isfinite(wav).all()
        ):
            raise ValueError("Check aligned mono or stereo exports")
        return wav

    target = read(path)
    reference = s.get("reference")
    if reference and reference not in s.get("backing", {}):
        raise ValueError("Choose an existing backing label as reference")
    # During screening only the target and reference enter the detector.
    # Still validate every companion WAV, releasing each buffer immediately.
    linked = []
    widths = [target.shape[1]]
    for name in s.get("linked", []):
        data = read(name)
        widths.append(data.shape[1])
        if not analyze:
            linked.append(data)
        del data
    backing = {}
    for label, name in s.get("backing", {}).items():
        if analyze and label != reference:
            read(name)
        else:
            backing[label] = read(name)
    division = s.get("division", 16)
    bass = instrument == "bass"
    style = s.get("style", "finger" if bass else "picked")
    events = detect(target, rate, bpm, division, style)
    markers = positions(s.get("marker_samples", events), length)
    protected = positions(s.get("protect", markers), length)
    refs = (
        detect(backing[reference], rate, bpm, division, "reference")
        if reference
        else []
    )
    refs = positions(s.get("reference_samples", refs), length)
    notes = landmarks(
        target, rate, markers, refs, min(0.075 * rate, 0.44 * bar / division)
    )
    pitch = [] if style in ("strum", "chord") else contour(target, rate, bass)
    evidence = {
        "notes": notes,
        "pitch": pitch,
        "candidates": events,
        "style": style,
        "reference": reference,
        "reviewed": "marker_samples" in s,
        "expected": s.get("expected_notes"),
        "accents": s.get("expected_accents"),
        "phrase": s.get("phrase", ""),
        "division": division,
    }
    report = {
        "first": first,
        "instrument": instrument,
        "bpm": bpm,
        "start": start,
        "rate": rate,
        "frames": length,
        "estimated_picks": events,
        "marker_samples": markers,
        "evidence": evidence,
        "channels": widths,
        "variants": {},
    }
    if analyze:
        # Compare the leading 40 ms of each marked attack without allowing
        # a strong subsequent hit or opposing stereo polarities to bias it.
        levels = []
        for i, t in enumerate(markers):
            stop = markers[i + 1] if i + 1 < len(markers) else length
            attack = target[t : min(stop, t + round(0.04 * rate))]
            levels.append(float(np.sqrt(np.mean(attack**2))))
        maximum = max(levels, default=0)
        report["attack_db"] = [
            round(float(20 * np.log10(level / maximum)), 1) if level > 1e-8 else None
            for level in levels
        ]
        return report, {}
    group = [target, *linked]
    x = np.column_stack(group)

    def listen(z):
        parts = np.split(z, np.cumsum([a.shape[1] for a in group])[:-1], axis=1)
        return sum(parts[1:], parts[0]) / len(parts)

    layers = [(f"part{i}", name, w) for i, (name, w) in enumerate(backing.items())]
    versions = [("A", "원본" if ko else "Original", listen(x))]
    hashes = {"A": fingerprint(x)} if fingerprint else {}
    # Float recordings can exceed 0 dBFS. Use one exact binary divisor for
    # the shared edit, restoring the original level before hashing or playback.
    divisor = working_divisor(x)
    working = x / divisor if divisor != 1 else x
    alternatives: dict[str, dict[str, object]] = {}
    plans = s.get("variants") or [{"ms": s["ms"]}]
    if len(plans) > 25:
        raise ValueError("Maximum 25 alternatives")
    for i, plan in enumerate(plans):
        key = chr(66 + i)
        if "transitions" in plan:
            transitions = [
                [round(v * rate / 1000) for v in row] for row in plan["transitions"]
            ]
            y, edits, audits = edit(
                working, rate, transitions, protected, bass, plan.get("stretch", False)
            )
            label = plan["label"]
        else:
            y, edits = phrase(working, rate, plan["ms"])
            audits = []
            label = plan.get("label", f"{edits[0][1] * 1000 / rate:+.1f} ms")
        if divisor != 1:
            y *= divisor
        cuts = [[j / rate, span / rate, d * 1000 / rate, c] for j, d, span, c in edits]
        alternatives[key] = {"cuts": cuts, "review": any(a["review"] for a in audits)}
        report["variants"][key] = {"edits": edits, "audit": audits}
        # Whole-phrase handles are already required to be quiet. Inspect each
        # local edit map for repeated source spans across all linked channels.
        if "transitions" in plan and reuses_audio(working, edits):
            alternatives[key].update(review=True, warnings=["reused"])
            report["variants"][key]["warnings"] = ["reused"]
        if fingerprint:
            hashes[key] = fingerprint(y)
        versions.append((key, label, listen(y)))
    report["edits"] = report["variants"]["B"]["edits"]
    rows = []
    for note in notes:
        sample = note["sample"]
        slot = round(sample * division / bar)
        grid = slot * bar / division
        delta = round((sample - grid) * 1000 / rate, 3)
        offsets = [
            (note["ref"] - grid) * 1000 / rate
            if name == reference and note["ref"] is not None
            else None
            for name in backing
        ]
        rows.append(
            [
                first + slot // division,
                (slot % division) * 16 / division,
                "BASS" if bass else "G",
                delta,
                0,
                *offsets,
            ]
        )
    info = {
        "first": first,
        "lo": first,
        "hi": last,
        "title": s["title"],
        "desc": s.get("desc", ""),
        "localRows": rows,
        "localCuts": alternatives["B"]["cuts"],
        "alternatives": alternatives,
        "evidence": evidence,
        "lanes": [{"key": k, "label": name} for k, name, _ in layers],
    }
    if fingerprint:
        info["dryHashes"] = hashes
    return report, write_section(dest, number, rate, info, versions, layers)


def review(spec, dest, instrument="guitar", analyze=False, *, fingerprint=None):
    bpm = spec["bpm"]
    locale = spec.get("locale", "en")
    if (
        not 30 <= bpm <= 300
        or not spec["sections"]
        or not spec["storage"]
        or instrument not in ("guitar", "bass")
    ):
        raise ValueError("Check tempo, instrument, sections and storage")
    dest.mkdir(parents=True, exist_ok=False)
    projects = {
        "song": spec["song"],
        "storage": spec["storage"],
        "locale": locale,
        "instrument": instrument,
        "bpm": bpm,
        "beats": 4,
        "ranges": [],
        "titles": {},
        "hashes": {},
        "preferred": {},
    }
    reports = []
    for number, s in enumerate(spec["sections"], 1):
        report, hashes = section(
            s,
            bpm,
            instrument,
            locale == "ko",
            dest,
            number,
            analyze,
            fingerprint=fingerprint,
        )
        projects["hashes"][str(number)] = hashes
        projects["ranges"].append(f"{s['first']}–{s['last']}")
        projects["titles"][str(number)] = s["title"]
        projects["preferred"][str(number)] = "A"
        reports.append(report)
    if not analyze:
        (dest / "index.html").write_text(page(projects), encoding="utf8")
    (dest / "analysis.json").write_text(
        json.dumps(reports, indent=2, allow_nan=False), encoding="utf8"
    )


def main(instrument):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--analyze", action="store_true")
    args = parser.parse_args()
    review(
        json.loads(args.manifest.read_text(encoding="utf8")),
        args.output,
        instrument,
        args.analyze,
    )
