"""Assemble approved PCM24 and float32 edits and audit dry WAVs and ZIP."""

import argparse
import contextlib
import ctypes
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import unicodedata
import zipfile
import zlib
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from check_group import check
from core.audio import render, working_divisor
from core.tracks import checked_groups, performance
from performance_quality import compact, verify_move
from platform_io import acquire, lock_file, relative_path
from review_plan import boundaries, decode, ownership
from studio import audio_io

_BLOCK = 1024 * 1024


def _deflate_block(data):
    # Noisy PCM benefits little from a dictionary search. Retain it for
    # repetitive audio. Both strategies write ordinary lossless DEFLATE.
    probe = data[:8192]
    repeated = len(zlib.compress(probe, 1)) < len(probe) * 0.625
    strategy = zlib.Z_DEFAULT_STRATEGY if repeated else zlib.Z_RLE
    codec = zlib.compressobj(1, wbits=-15, strategy=strategy)
    return codec.compress(data) + codec.flush(zlib.Z_SYNC_FLUSH)


class _ParallelDeflate:
    """A bounded queue of independent, byte-aligned blocks in file order."""

    def __init__(self, pool, workers):
        self.pool = pool
        self.workers = workers
        self.pending = deque()

    def attach(self, target):
        # Only replace the known CPython per-entry zlib compressor. Keep
        # zipfile's writer on other runtimes and all CRC and ZIP64 handling.
        if isinstance(getattr(target, "_compressor", None), type(zlib.compressobj())):
            target._compressor = self

    def compress(self, data):
        self.pending.append(self.pool.submit(_deflate_block, data))
        if len(self.pending) > self.workers:
            return self.pending.popleft().result()
        return b""

    def flush(self):
        # Z_SYNC_FLUSH leaves the stream open. Only the last block sets BFINAL.
        tail = zlib.compress(b"", wbits=-15)
        return b"".join(task.result() for task in self.pending) + tail


def _archive(folder, names, archive):
    workers = min(4, os.cpu_count() or 1)
    with (
        zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as z,
        ThreadPoolExecutor(max_workers=workers) as pool,
    ):
        for name in names:
            path = folder / name
            if workers == 1 or path.stat().st_size < 4 * _BLOCK:
                z.write(path, name)
                continue
            info = zipfile.ZipInfo.from_file(path, name)
            info.compress_type = zipfile.ZIP_DEFLATED
            with path.open("rb") as source, z.open(info, "w") as target:
                _ParallelDeflate(pool, workers).attach(target)
                shutil.copyfileobj(source, target, _BLOCK)


def digest(stream):
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        h.update(block)
    return h.hexdigest()


def sha(path):
    with Path(path).open("rb") as stream:
        return digest(stream)


def codes(samples):
    if (
        samples.ndim != 2
        or not np.isfinite(samples).all()
        or samples.min() < -1
        or samples.max() >= 1
    ):
        raise ValueError("Invalid or clipped render")
    rounded = np.rint(samples * 8388608)
    if rounded.max() > 8388607:
        raise ValueError("Positive PCM24 overload")
    return rounded.astype("<i4")


def _hash_samples(digest, samples, *, floating=False):
    """Stream complete frames in the same order as a C-order bytes copy."""
    if samples.ndim != 2 or not samples.size:
        raise ValueError("Invalid render dimensions")
    frames = max(1, 131072 // samples.shape[1])
    for start in range(0, len(samples), frames):
        block = samples[start : start + frames]
        if floating:
            with np.errstate(over="ignore"):
                data = np.ascontiguousarray(block, dtype="<f4")
            if not np.isfinite(data).all():
                raise ValueError("Invalid float32 render")
        else:
            data = np.ascontiguousarray(codes(block))
        digest.update(data)


def dry_hash(samples):
    """Hash frame-major signed 24-bit codes in little-endian int32 containers."""
    digest = hashlib.sha256()
    _hash_samples(digest, samples)
    return digest.hexdigest()


def performance_hash(paths):
    """Bind the exact output representation of all linked tracks to the approval."""
    formats = [audio_io.info(p) for p in paths]
    if all(f.subtype == "PCM_24" for f in formats):
        return dry_hash

    def fingerprint(samples):
        digest = hashlib.sha256(b"BakTune performance v1")
        offset = 0
        for meta in formats:
            track = samples[:, offset : offset + meta.channels]
            digest.update(f"{meta.subtype}/{meta.channels}/".encode("ascii"))
            _hash_samples(digest, track, floating=meta.subtype == "FLOAT")
            offset += meta.channels
        if offset != samples.shape[1]:
            raise ValueError("Incorrect performance channel count")
        return digest.hexdigest()

    return fingerprint


def render_performance(x, edits):
    """Float WAVs may exceed unity. A power-of-two divisor preserves sample values."""
    if not edits:
        return x
    divisor = working_divisor(x)
    if divisor == 1:
        return render(x, edits)
    return render(x / divisor, edits) * divisor


def safe_names(names):
    if not names or len(
        {unicodedata.normalize("NFC", v).casefold() for v in names}
    ) != len(names):
        raise ValueError("Need distinct microphone names")
    for v in names:
        if not re.fullmatch(
            r"[^/\\:\x00-\x1f]+\.wav", v, re.IGNORECASE
        ) or v.startswith("."):
            raise ValueError("Expected a plain WAV filename")


def recording_info(path):
    m = audio_io.info(path)
    if (
        m.channels not in (1, 2)
        or m.subtype not in {"PCM_24", "FLOAT"}
        or m.frames < 1
        or m.format not in ("WAV", "WAVEX")
    ):
        raise ValueError("Expected mono or stereo PCM24 or float32 WAV")
    return m


def pcm24_info(path):
    m = recording_info(path)
    if m.subtype != "PCM_24":
        raise ValueError("Expected mono or stereo PCM24 WAV")
    return m


def recording_slices(paths):
    """Recover file boundaries after editing a flat array of linked channels."""
    column = 0
    for path in paths:
        stop = column + pcm24_info(path).channels
        yield slice(column, stop)
        column = stop


@dataclass(frozen=True)
class ArchiveAudit:
    """Member hashes from a successful in-process build, never from disk."""

    zip_sha256: str
    files: dict[str, str]


def inspect(group, archive, audit: ArchiveAudit | None = None):
    """Verify an existing dry group and byte-for-byte archive, without extracting."""
    group, archive = Path(group), Path(archive)
    spec = json.loads(group.read_text())
    names = [b for _, b in spec["pairs"]]
    safe_names(names)
    if not check(group)["map_match"]:
        raise ValueError("PCM differs from the shared edit map")
    before = _stamp(archive)
    archive_hash = sha(archive)
    # The final player checks the same release again. Only reuse member
    # digests after hashing the entire ZIP again in the same export.
    if audit and audit.zip_sha256 != archive_hash:
        raise ValueError("Archive changed during export")
    files = {}
    channels = 0
    with zipfile.ZipFile(archive) as z:
        if z.namelist() != names:
            raise ValueError("Unexpected ZIP file list or channel order")

        def verify(name):
            path = group.parent / name
            if path.is_symlink():
                raise ValueError("Unexpected output symlink")
            info = recording_info(path)
            if (info.samplerate, info.frames) != (spec["rate"], spec["frames"]):
                raise ValueError("Output format or length mismatch")
            if z.getinfo(name).file_size != path.stat().st_size:
                raise ValueError("Archived size mismatch")
            expected = sha(path)
            if audit:
                archived = audit.files.get(name)
            else:
                with z.open(name) as entry:
                    archived = digest(entry)
            if archived != expected:
                raise ValueError("Archived file mismatch")
            return name, expected, info.channels

        workers = min(4, os.cpu_count() or 1, len(names))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for name, checksum, width in pool.map(verify, names):
                files[name] = checksum
                channels += width
    if _stamp(archive) != before:
        raise ValueError("Archive changed during verification")
    return {
        "rate": spec["rate"],
        "frames": spec["frames"],
        "channels": channels,
        "files": files,
        "zip_sha256": archive_hash,
        **({"instrument": performance(spec)} if "instrument" in spec else {}),
        "map_verified": True,
    }


def verify_media(group: Path, media: Path, report: dict) -> int:
    """Compare samples to a DAW media folder, ignoring container metadata."""
    if not media.is_dir():
        raise ValueError("Select the DAW audio files folder")
    for name, expected in report["files"].items():
        reference, candidate = group.parent / name, media / name
        if (
            candidate.is_symlink()
            or not candidate.is_file()
            or candidate.samefile(reference)
        ):
            raise ValueError(f"Expected an independent DAW copy of {name}")
        info = recording_info(candidate)
        original = recording_info(reference)
        if (info.samplerate, info.frames) != (
            report["rate"],
            report["frames"],
        ) or (info.channels, info.subtype) != (original.channels, original.subtype):
            raise ValueError(f"DAW format or duration changed for {name}")
        with audio_io.reader(reference) as a, audio_io.reader(candidate) as b:
            dtype = "float32" if info.subtype == "FLOAT" else "int32"
            for start in range(0, report["frames"], 262144):
                left, right = (
                    a.read(262144, dtype=dtype),
                    b.read(262144, dtype=dtype),
                )
                if left.shape != right.shape:
                    raise ValueError(f"Truncated DAW media for {name}")
                if not np.array_equal(left, right):
                    frame = start + int(np.argmax(left != right)) // info.channels
                    raise ValueError(f"DAW samples differ in {name} at frame {frame}")
        if sha(reference) != expected:
            raise ValueError(f"Delivery changed during verification for {name}")
    return len(report["files"])


def selection(plan_path, snapshot_path):
    """Reconstruct every selected window before resolving edit ownership."""
    plan_path = Path(plan_path)
    base = plan_path.parent
    plan = json.loads(plan_path.read_text())
    state = json.loads(Path(snapshot_path).read_text())
    studio = base / plan["studio"]
    project = json.JSONDecoder().raw_decode(
        (studio / "index.html").read_text().split("const project=", 1)[1]
    )[0]
    if (
        not plan["project"]
        or plan["project"] != state.get("project")
        or project.get("storage") != plan["project"]
        or state.get("mode") != "review"
        or project.get("mode") != "review"
        or performance(plan) != performance(project)
        or state.get("schema") != 2
    ):
        raise ValueError("Wrong project, mode or snapshot schema")
    sections = plan["sections"]
    expected = {str(n + 1) for n in range(len(project["ranges"]))}
    if (
        not sections
        or set(sections) != expected
        or set(state["saved"]) != expected
        or {
            p.parent.name for p in studio.glob("*/data.js") if p.parent.name.isdecimal()
        }
        != {f"{int(i):02}" for i in expected}
    ):
        raise ValueError("Incomplete section list")
    sources = plan["sources"]
    names = [entry["name"] for entry in sources]
    safe_names(names)
    paths = [(base / row["file"]).resolve(strict=True) for row in sources]
    if len({(p.stat().st_dev, p.stat().st_ino) for p in paths}) != len(paths):
        raise ValueError("Duplicate microphone source")
    anchor = recording_info(paths[0])
    fingerprint = performance_hash(paths)
    rate, frames = anchor.samplerate, anchor.frames
    channels = 0
    for path, entry in zip(paths, sources, strict=True):
        info = recording_info(path)
        channels += info.channels
        if (info.samplerate, info.frames) != (rate, frames) or sha(path) != entry[
            "sha256"
        ]:
            raise ValueError("Source format or hash changed")
    for part in plan.get("parts", []):
        if sha(base / part["file"]) != part["sha256"]:
            raise ValueError("Backing source changed")
    checked_groups(plan.get("groups", {}), channels)
    matrix = np.asarray(plan["matrix"], dtype=float)
    if (
        matrix.shape not in [(channels, 1), (channels, 2)]
        or not np.isfinite(matrix).all()
        or not np.all(matrix.any(axis=1))
    ):
        raise ValueError("Invalid monitor matrix")
    claims = []
    choices = {}
    maps = {}
    for i, row in sections.items():
        saved = state["saved"][i] or {}
        v = saved.get("approved")
        if (
            not isinstance(v, str)
            or not re.fullmatch("[A-Z]", v)
            or v not in row["versions"]
            or saved.get("flag")
            or saved.get("unknown")
            or saved.get("invalid")
        ):
            raise ValueError("Missing, unresolved or flagged approval in section " + i)
        meta, preview, h = decode(studio / f"{int(i):02}" / "data.js", v)
        if h != saved.get("sha256") or h != project["hashes"][i][v]:
            raise ValueError("Preview changed in section " + i)
        a, b = row["start"], row["end"]
        left, right = row.get("take", [a, b])
        if (
            any(type(t) is not int for t in (a, b, left, right))
            or not 0 <= a <= left < right <= b <= frames
            or meta["n"] != int(i)
            or meta["rate"] != rate
            or meta["frames"] != b - a
            or meta.get("sourceStart") != a
            or not np.isfinite(meta["gain"])
            or meta["gain"] <= 0
        ):
            raise ValueError("Invalid section range or metadata")
        edits = row["versions"][v]
        if v == "A" and edits:
            raise ValueError("Original A cannot contain edits")
        if any(len(e) != 4 or not all(type(k) is int for k in e[:3]) for e in edits):
            raise ValueError("Expected integer sample edits and a curve")
        x = audio_io.read_group(paths, start=a, stop=b, channels=channels)
        z = render_performance(x, edits)
        intent = row.get("intents", {}).get(v)
        verify_move(x, z, edits, start=a, intent=intent)
        quality = meta.get("quality", {}).get(v)
        if quality is not None and (
            quality.get("integrity") != "PASS"
            or quality.get("status") not in ("N/A", "REVIEW", "UNKNOWN", "PASS")
            or quality.get("intent") != intent
        ):
            raise ValueError("Invalid review checks")
        dry = fingerprint(z)
        if dry != saved.get("drySha256") or dry != meta.get("dryHashes", {}).get(v):
            raise ValueError("Dry microphone audio changed in section " + i)
        listening = z @ matrix * meta["gain"]
        if (
            listening.shape != preview.shape
            or not np.isfinite(listening).all()
            or np.max(abs(listening - preview)) * 32768 > 1.00001
        ):
            raise ValueError("Preview does not match dry mix in section " + i)
        claim = {
            "id": i,
            "start": left,
            "end": right,
            "sha256": dry
            if (left, right) == (a, b)
            else fingerprint(z[left - a : right - a]),
        }
        del x, z, listening, preview
        absolute = [[a + j, d, size, c] for j, d, size, c in edits]
        if boundaries(absolute, [claim]):
            raise ValueError("Section cuts through a shift or fade")
        maps[i] = [e for e in absolute if left <= e[0] < right]
        claims.append(claim)
        choices[i] = {
            "version": v,
            "sha256": h,
            "drySha256": dry,
            "ownedSha256": claim["sha256"],
            **({"quality": compact(quality)} if quality is not None else {}),
            **({"intent": intent} if intent is not None else {}),
            "take": [left, right],
            "history": saved.get("history", []),
        }
    order = ownership(claims)
    if order["conflicts"]:
        raise ValueError("Overlapping claims need explicit disjoint take ranges")
    edits = [e for claim in order["unique"] for e in maps[claim["id"]]]
    spec = {"rate": rate, "start": 0, "frames": frames, "edits": edits}
    if "groups" in plan:
        spec["groups"] = plan["groups"]
    if "instrument" in plan:
        spec["instrument"] = performance(plan)
    return spec, paths, names, choices


def write_mic(source, target, spec, *, floating=False):
    """Stream unchanged audio directly, rendering each closed edit interval once."""
    with (
        audio_io.reader(source) as src,
        audio_io.writer(
            target, spec["rate"], src.channels, "FLOAT" if floating else "PCM_24"
        ) as write,
    ):
        if len(src) != spec["frames"] or src.samplerate != spec["rate"]:
            raise ValueError("Source rate or length changed")

        def copy_to(end):
            while src.tell() < end:
                size = min(65536, end - src.tell())
                if (
                    not floating
                    and isinstance(src, audio_io.WaveReader)
                    and src.subtype == "PCM_24"
                ):
                    write(src.read_pcm(size))
                    continue
                block = src.read(
                    size,
                    dtype="float32" if floating else "int32",
                )
                if not len(block):
                    raise ValueError("Truncated source")
                write(block)

        group = []
        for j, d, size, c in spec["edits"]:
            group.append([j, d, size, c])
            if not d:
                anchor = group[0][0]
                copy_to(anchor)
                # Read handles outside the edit interval for both sides of each fade.
                radius = max(abs(row[1]) for row in group)
                start = max(0, anchor - radius)
                stop = min(len(src), j + size + radius)
                src.seek(start)
                x = src.read(stop - start, always_2d=True)
                divisor = working_divisor(x) if floating else 1.0
                if divisor != 1:
                    x /= divisor
                z = render(x, [[k - start, *args] for k, *args in group])
                moved = z[anchor - start : j + size - start]
                write(moved * divisor if floating else codes(moved) << 8)
                src.seek(j + size)
                group = []
        if group:
            raise ValueError("Unclosed edit")
        copy_to(spec["frames"])


@contextlib.contextmanager
def publication_lock(snapshot):
    """Coordinate with the desktop writer only for managed decision files."""
    path = Path(snapshot).resolve(strict=True)
    if (
        path.name == "snapshot.json"
        and path.parent.name == "decisions"
        and path.parent.parent.suffix == ".baktune"
    ):
        # Same file and advisory lock as Rust File::lock. A missing
        # lock is an incomplete managed project, never a reason to publish unlocked.
        with lock_file(path.parent / "write.lock", create=False) as lock:
            acquire(lock)
            yield
    else:
        yield


def publish_directory(staged, dest):
    """Atomically install a complete directory without replacing a competing target."""
    if sys.platform == "win32":
        Path(staged).rename(dest)
        return
    libc = ctypes.CDLL(None, use_errno=True)
    src, dst = os.fsencode(staged), os.fsencode(dest)
    if b"\0" in src or b"\0" in dst:
        raise ValueError("Invalid publication path")
    if sys.platform == "darwin":
        status = libc.renamex_np(src, dst, 4)  # RENAME_EXCL
    elif sys.platform == "linux" and hasattr(libc, "renameat2"):
        status = libc.renameat2(-100, src, -100, dst, 1)  # AT_FDCWD, RENAME_NOREPLACE
    else:
        raise OSError("Exclusive directory rename unavailable")
    if status:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), dest)


def _stamp(path):
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def build(plan, snapshot, dest):
    dest = Path(dest)
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    plan, snapshot = Path(plan), Path(snapshot)
    plan_hash, snapshot_hash = sha(plan), sha(snapshot)
    config = json.loads(plan.read_text())
    name_group = performance(config).title()
    studio = plan.parent / config["studio"]
    review = [studio / "index.html"]
    review.extend(studio / f"{int(i):02}/data.js" for i in config["sections"])
    pinned = {p: sha(p) for p in review}
    for row in [*config["sources"], *config.get("parts", [])]:
        pinned[plan.parent / row["file"]] = row["sha256"]
    inputs = {p: _stamp(p) for p in [plan, snapshot, *pinned]}
    spec, paths, names, choices = selection(plan, snapshot)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".dry-") as tmp:
        root = Path(tmp)
        folder = root / name_group
        fingerprint = performance_hash(paths)
        folder.mkdir()
        pairs = []
        channels = 0
        for path, name in zip(paths, names, strict=True):
            source = recording_info(path)
            channels += source.channels
            write_mic(
                path,
                folder / name,
                spec,
                floating=source.subtype == "FLOAT",
            )
            pairs.append([relative_path(path, folder.resolve()), name])
        for choice in choices.values():
            start, end = choice["take"]
            result_pcm = audio_io.read_group(
                [folder / name for name in names],
                start=start,
                stop=end,
                channels=channels,
            )
            if fingerprint(result_pcm) != choice["ownedSha256"]:
                raise ValueError(
                    "Rendered WAVs differ from the approved microphone samples"
                )
            del result_pcm
        group = folder / "group.json"
        group.write_text(json.dumps(dict(spec, pairs=pairs), indent=2))
        archive = root / (name_group + ".zip")
        _archive(folder, names, archive)
        staged = {p: _stamp(p) for p in [archive, folder, *folder.iterdir()]}
        result = inspect(group, archive)
        result.update(
            choices=choices, plan_sha256=plan_hash, snapshot_sha256=snapshot_hash
        )
        (root / "receipt.json").write_text(json.dumps(result, indent=2))
        staged[root / "receipt.json"] = _stamp(root / "receipt.json")
        staged[root] = _stamp(root)
        if any(sha(p) != expected for p, expected in pinned.items()):
            raise ValueError("Source or review changed during render")
        with publication_lock(snapshot):
            if sha(plan) != plan_hash or sha(snapshot) != snapshot_hash:
                raise ValueError("Plan or snapshot changed during render")
            if any(_stamp(p) != stamp for p, stamp in (inputs | staged).items()):
                raise ValueError("Inputs or verified files changed during render")
            publish_directory(root, dest)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    create = commands.add_parser(
        "build", help="Check approvals and write a new directory"
    )
    create.add_argument("plan", type=Path)
    create.add_argument("snapshot", type=Path)
    create.add_argument("destination", type=Path)
    verify = commands.add_parser("verify", help="Check existing WAVs and archive")
    verify.add_argument("group", type=Path)
    verify.add_argument("archive", type=Path)
    verify.add_argument("--receipt", type=Path)
    verify.add_argument(
        "--media",
        type=Path,
        help="Compare independent DAW copies of all delivered WAVs",
    )
    args = parser.parse_args()
    if args.action == "build":
        result = build(args.plan, args.snapshot, args.destination)
    else:
        result = inspect(args.group, args.archive)
        if args.receipt:
            previous = json.loads(args.receipt.read_text())
            if any(result[k] != previous.get(k) for k in result):
                parser.error("Receipt mismatch")
        if args.media:
            result["media_pcm_verified"] = verify_media(args.group, args.media, result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
