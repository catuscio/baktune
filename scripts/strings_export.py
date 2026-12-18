"""Legacy isolated PCM24 and float32 export for one explicitly identified performance."""

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

import numpy as np

from delivery import (
    _stamp,
    performance_hash,
    publication_lock,
    publish_directory,
    sha,
    write_mic,
)
from review_plan import decode
from strings_review import review
from studio import audio_io


def _inputs(manifest, *, expected_hash=None):
    raw = manifest.read_bytes()
    if expected_hash and hashlib.sha256(raw).hexdigest() != expected_hash:
        raise ValueError("Settings changed. Check them again.")
    spec = json.loads(raw)
    instrument = spec["instrument"]
    if instrument not in ("guitar", "bass") or spec.get("same_performance") is not True:
        raise ValueError("Confirm one guitar or bass performance. Separate doubles.")
    paths = []
    digests = {}
    previous = 0
    origin = None
    for s in spec["sections"]:
        if (
            any(type(s[k]) is not int for k in ("first", "last"))
            or s["first"] <= previous
        ):
            raise ValueError("Choose disjoint, ordered sections")
        previous = s["last"]
        current = s.get("source_first", 1)
        if type(current) is not int or (origin is not None and current != origin):
            raise ValueError("Use one common source origin")
        origin = current
        group = [s["target"], *s.get("linked", [])]
        if paths and paths != group:
            raise ValueError("Keep the same performance and channel order")
        paths = group
        seen = set()
        for p in [*group, *s.get("backing", {}).values()]:
            path = Path(p)
            stat = path.stat()
            ident = (stat.st_dev, stat.st_ino)
            if (
                not path.is_absolute()
                or not path.is_file()
                or path.is_symlink()
                or ident in seen
            ):
                raise ValueError("Use distinct absolute source files without symlinks")
            seen.add(ident)
            if p not in digests:
                digests[p] = sha(path)
    if not paths:
        raise ValueError("Choose at least one section")
    anchor = audio_io.info(paths[0])
    for p in digests:
        meta = audio_io.info(p)
        if (
            meta.samplerate != anchor.samplerate
            or (p in paths and meta.frames != anchor.frames)
            or meta.channels not in (1, 2)
            or meta.format not in ("WAV", "WAVEX")
            or (p in paths and meta.subtype not in ("PCM_24", "FLOAT"))
        ):
            raise ValueError(
                "Use aligned WAVs with mono/stereo PCM24 or float32 performance tracks"
            )
    spec["storage"] = (
        "isolated-v1-"
        + hashlib.sha256(
            json.dumps([spec, digests], allow_nan=False).encode()
        ).hexdigest()
    )
    label = "비교 청취용" if spec.get("locale") == "ko" else "Comparison only"
    spec["song"] = f"{spec['song']} · {label}"
    return spec, paths, digests


def _fresh(dest):
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)


def prepare(manifest, dest):
    _fresh(dest)
    spec, paths, _ = _inputs(manifest)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        root = Path(tmp) / "review"
        review(spec, root, spec["instrument"], fingerprint=performance_hash(paths))
        _fresh(dest)
        publish_directory(root, dest)


# Player shells from 10d102e and Preview 6 (103cca7), excluding only project JSON.
# Never execute a saved shell or accept different project bytes or audio.
_PREVIOUS = {
    ("guitar", "en"): (
        "0b936f647ca68068db394f6607344ee15bb890764a987896c898be063110b954",
        "5963725e8a56af95d64e0dfba10784f017eac08fdd64890f5ab485e4a34f5b20",
    ),
    ("guitar", "ko"): (
        "3628ecdb1deb269a9a09fc48f43f7c4d3bc6d0ae94340e849a175eb4e8cff980",
        "55c36368c642c5b9b6dc3d38549aa643f2b5d279ab1167ae754c6e4fe9a9ab6e",
    ),
    ("bass", "en"): (
        "7273df8b2bad83374111a2f270711a78d336af43c707173853784b89ae1ae4c2",
        "1b70db22b3d2ec4bf3876a5521c582f0a98302fc1f0a3f752a5d7f337591ea07",
    ),
    ("bass", "ko"): (
        "0e9fd64e414e7d4fa68a725239368c804061635b8c1f85b949a7cc82ca372436",
        "e89f36ff0a21c54d6f1b1e145d12246af3492d08eede3d8739569af4454eefb3",
    ),
}


def _same_player(spec, studio, fresh):
    original = studio / "index.html"
    rebuilt = fresh / "index.html"
    if sha(original) == sha(rebuilt):
        return True
    marker = "const project="
    head, _, tail = original.read_bytes().decode().partition(marker)
    _, end = json.JSONDecoder().raw_decode(tail)
    fresh_json = rebuilt.read_bytes().decode().partition(marker)[2]
    _, fresh_end = json.JSONDecoder().raw_decode(fresh_json)
    shell = hashlib.sha256((head + marker + tail[end:]).encode()).hexdigest()
    key = (spec["instrument"], spec.get("locale", "en"))
    return tail[:end] == fresh_json[:fresh_end] and shell in _PREVIOUS.get(key, ())


def _choices(spec, studio, fresh, state):
    keys = {str(i + 1) for i in range(len(spec["sections"]))}
    if (
        state.get("schema") != 2
        or state.get("mode") != "review"
        or state["project"] != spec["storage"]
        or set(state["saved"]) != keys
    ):
        raise ValueError("Wrong project, source, or approval snapshot")
    names = ["analysis.json", *(f"{int(i):02}/data.js" for i in keys)]
    if not _same_player(spec, studio, fresh) or any(
        sha(studio / name) != sha(fresh / name) for name in names
    ):
        raise ValueError("Cannot reproduce the original comparison. Review again.")
    choices = []
    edits = []
    for i, report in enumerate(json.loads((fresh / "analysis.json").read_bytes()), 1):
        saved = state["saved"][str(i)] or {}
        code = saved.get("approved")
        if (
            not code
            or saved.get("flag") is not False
            or saved.get("unknown")
            or saved.get("invalid")
        ):
            raise ValueError(f"Resolve section {i} first")
        meta, _, digest = decode(fresh / f"{i:02}" / "data.js", code)
        if digest != saved.get("sha256") or meta["dryHashes"][code] != saved.get(
            "drySha256"
        ):
            raise ValueError(f"Approval hash mismatch in section {i}")
        start = report["start"]
        variant = report["variants"][code] if code != "A" else {}
        if code != "A":
            edits.extend([[start + j, *args] for j, *args in variant["edits"]])
        choices.append(
            {
                "start": start,
                "end": start + report["frames"],
                "version": code,
                **(
                    {"warnings": variant["warnings"]} if variant.get("warnings") else {}
                ),
                "reviewJoins": [
                    j for j, a in enumerate(variant.get("audit", []), 1) if a["review"]
                ],
                "sha256": digest,
                "drySha256": saved["drySha256"],
            }
        )
    return choices, edits


def _verify(paths, outputs, choices):
    for source, target in zip(paths, outputs, strict=True):
        with audio_io.reader(source) as src, audio_io.reader(target) as dst:
            if (src.channels, src.frames, src.samplerate, src.subtype) != (
                dst.channels,
                dst.frames,
                dst.samplerate,
                dst.subtype,
            ):
                raise ValueError("Output format mismatch")
            for row in [*choices, {"start": src.frames, "end": src.frames}]:
                while src.tell() < row["start"]:
                    count = min(65536, row["start"] - src.tell())
                    if src.subtype == "FLOAT":
                        a = src.read(count, dtype="float32")
                        b = dst.read(count, dtype="float32")
                    else:
                        a = src.read(count, dtype="int32")
                        b = dst.read(count, dtype="int32")
                    if len(a) != count or a.tobytes() != b.tobytes():
                        raise ValueError("Unexpected change outside the review")
                src.seek(row["end"])
                dst.seek(row["end"])
    fingerprint = performance_hash(paths)
    for row in choices:
        wav = np.column_stack(
            [
                audio_io.read(p, start=row["start"], stop=row["end"], always_2d=True)[0]
                for p in outputs
            ]
        )
        if fingerprint(wav) != row["drySha256"]:
            raise ValueError("Output differs from the approved performance")


def export(manifest, studio, snapshot, dest, *, expected=None):
    _fresh(dest)
    pinned = {p: sha(p) for p in (manifest, snapshot)}
    if expected is not None and pinned != expected:
        raise ValueError("Settings or decisions changed. Check them again.")
    spec, paths, source_hashes = _inputs(manifest, expected_hash=pinned[manifest])
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        fresh = Path(tmp) / "review"
        review(spec, fresh, spec["instrument"], fingerprint=performance_hash(paths))
        raw = snapshot.read_bytes()
        if hashlib.sha256(raw).hexdigest() != pinned[snapshot]:
            raise ValueError("Approvals changed. Check them again.")
        state = json.loads(raw)
        choices, edits = _choices(spec, studio, fresh, state)
        anchor = audio_io.info(paths[0])
        plan = {"rate": anchor.samplerate, "frames": anchor.frames, "edits": edits}
        output = Path(tmp) / "isolated"
        output.mkdir()
        tracks = []
        for i, p in enumerate(paths, 1):
            target = output / f"{spec['instrument']}-{i:02}.wav"
            write_mic(p, target, plan, floating=audio_io.info(p).subtype == "FLOAT")
            tracks.append(target)
        stamps = {t: _stamp(t) for t in tracks}
        _verify(paths, tracks, choices)
        receipt = {
            **plan,
            "experimental": True,
            "project": spec["storage"],
            "choices": choices,
            "sources": [source_hashes[p] for p in paths],
            "subtypes": [audio_io.info(p).subtype for p in tracks],
            "files": {t.name: sha(t) for t in tracks},
        }
        record = output / "receipt.json"
        record.write_text(json.dumps(receipt, indent=2))
        stamps[record] = _stamp(record)
        if any(sha(p) != h for p, h in [*source_hashes.items(), *pinned.items()]):
            raise ValueError("Source, manifest or decisions changed during export")
        with publication_lock(snapshot):
            if any(sha(p) != h for p, h in pinned.items()):
                raise ValueError("Settings or decisions changed before publication")
            _choices(spec, studio, fresh, state)
            _fresh(dest)
            if set(output.iterdir()) != set(stamps) or any(
                t.is_symlink() or t.stat().st_nlink != 1 or _stamp(t) != stamp
                for t, stamp in stamps.items()
            ):
                raise ValueError("Staged export changed during verification")
            publish_directory(output, dest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("prepare", "export"):
        cmd = commands.add_parser(name)
        cmd.add_argument("manifest", type=Path)
        cmd.add_argument("studio", type=Path)
        if name == "export":
            cmd.add_argument("snapshot", type=Path)
            cmd.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.manifest, args.studio)
    else:
        export(args.manifest, args.studio, args.snapshot, args.destination)


if __name__ == "__main__":
    main()
