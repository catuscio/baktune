"""Pinned, explicitly installed add-ons. The catalog is part of the application."""

import hashlib
import json
import os
import platform
import stat
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from connection import SUPPORT
from platform_io import acquire, lock_file


@dataclass(frozen=True)
class Pack:
    filename: str
    version: str
    size: int
    digest: str
    url: str = ""


_RELEASE = "https://github.com/catuscio/baktune/releases/download/v0.1.0-preview.12/"
PACKS = {
    "runtime": Pack(
        "runtime.zip",
        "1.32.0",
        12114334,
        "50cdf7af73fe2e6f74ba3336fa8968ac5116e11bef65ae2d3c255e11290a33bd",
        _RELEASE + "runtime.zip",
    ),
    "small": Pack(
        "small0.onnx",
        "small0-1",
        9985560,
        "24e97e00326ab14053546c2514d79e8be915b5d70c18918b4e4cfde0991e6e2a",
        _RELEASE + "small0.onnx",
    ),
    "full": Pack(
        "final0.onnx",
        "final0-1",
        82592618,
        "67ffc6896445bef22f61bfff267dc24338eb92e7d55b0014edc43f0c886db1ab",
        _RELEASE + "final0.onnx",
    ),
    "guitar": Pack(
        "nmp.onnx",
        "0.4.0",
        230444,
        "2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec",
        "https://raw.githubusercontent.com/spotify/basic-pitch/v0.4.0/basic_pitch/saved_models/icassp_2022/nmp.onnx",
    ),
    # Standalone artifact. No download link until an immutable release exists.
    "drums": Pack(
        "drum-bleed-1.onnx",
        "1",
        65364,
        "45aa4a73cdc02907949b619864b26866386fcc36c4b68603579f5f222b365eca",
    ),
}
# The local distribution includes attribution. Only the separately pinned
# model is installed. This archive is never a download or activation key.
_DRUM_ARCHIVE = Pack(
    "Drum-Bleed-1.zip",
    "1",
    63483,
    "78684cdf4fe9e11a251956ece209a42e3b63fc9e9f81de83591f3d12fb98b4aa",
)
ROOT = SUPPORT / "AnalysisPacks"
BEATS = ("small", "full", "ensemble")
# These modes reuse files. Each has its own explicit consent, never a download.
MODES = {"bass": ("guitar",), "ensemble": ("small", "full")}


def dependencies(key):
    return MODES.get(key, (key,))


def _selection(key):
    if key not in MODES:
        return PACKS[key].digest
    # Pin the precise purpose and both versions. A single-model preference
    # cannot accidentally opt in to another instrument or an ensemble.
    spec = ":".join([key, *(PACKS[k].digest for k in dependencies(key))])
    return hashlib.sha256(spec.encode("ascii")).hexdigest()


def supported():
    return (
        sys.platform == "darwin"
        and platform.machine() == "arm64"
        and sys.version_info[:2] == (3, 12)
        and int(platform.mac_ver()[0].split(".")[0]) >= 14
    )


def location():
    if ROOT.resolve() != ROOT:
        raise OSError("Unexpected pack directory")
    return ROOT


def _source(path, pack):
    try:
        info = path.lstat()
    except FileNotFoundError as error:
        raise ValueError("Missing analysis pack") from error
    if not stat.S_ISREG(info.st_mode) or info.st_size != pack.size:
        raise ValueError("Missing pack or wrong size")
    return path.open("rb")


def verified(path, pack):
    """Use the exact bytes that were checked."""
    with _source(path, pack) as stream:
        data = stream.read(pack.size + 1)
    if len(data) != pack.size or hashlib.sha256(data).hexdigest() != pack.digest:
        raise ValueError("Invalid analysis pack")
    return data


def _import_drums(path, output):
    from io import BytesIO
    from zipfile import ZipFile

    pack = PACKS["drums"]
    # Check the original distribution before letting a parser see it.
    raw = verified(path, _DRUM_ARCHIVE)
    with ZipFile(BytesIO(raw)) as archive:
        if archive.namelist() != [pack.filename, "NOTICE.md"]:
            raise ValueError("Unexpected drum pack contents")
        entry = archive.getinfo(pack.filename)
        if entry.file_size != pack.size:
            raise ValueError("Unexpected drum model size")
        with archive.open(entry) as stream:
            data = stream.read(pack.size + 1)
    if len(data) != pack.size or hashlib.sha256(data).hexdigest() != pack.digest:
        raise ValueError("Invalid drum model")
    output.write(data)


def _check(path, pack, output=None):
    """Keep setup memory bounded even for the large beat model."""
    digest = hashlib.sha256()
    remaining = pack.size
    with _source(path, pack) as stream:
        while remaining:
            chunk = stream.read(min(remaining, 256 * 1024))
            if not chunk:
                raise ValueError("Truncated analysis pack")
            digest.update(chunk)
            if output is not None:
                output.write(chunk)
            remaining -= len(chunk)
        if stream.read(1) or digest.hexdigest() != pack.digest:
            raise ValueError("Invalid analysis pack")


def _private(root):
    info = root.stat()
    return (
        stat.S_ISDIR(info.st_mode)
        and not info.st_mode & 0o077
        and hasattr(os, "getuid")
        and info.st_uid == os.getuid()
    )


def active():
    try:
        root = location()
        if not _private(root):
            return {}
        state = root / "active.json"
        if state.is_symlink() or not state.is_file() or state.stat().st_size > 512:
            return {}
        enabled = json.loads(state.read_bytes())
        if not isinstance(enabled, dict):
            return {}
        selected = {
            k: v
            for k, v in enabled.items()
            if k != "runtime" and (k in PACKS or k in MODES) and v == _selection(k)
        }
        # A damaged preference must never choose one of two conflicting models.
        if sum(k in selected for k in BEATS) > 1:
            for k in BEATS:
                selected.pop(k, None)
        return selected
    except (OSError, RuntimeError, ValueError):
        # Python 3.12 raises RuntimeError for a symlink cycle in Path.resolve.
        return {}


def signature():
    """Stat changes also invalidate a cached result if a pack vanishes."""
    enabled = active()
    if not enabled:
        return []
    result = []
    for key in ["runtime", *sorted(enabled)]:
        for name in dependencies(key):
            pack = PACKS[name]
            try:
                st = (ROOT / pack.filename).lstat()
                result.append(
                    (key, pack.digest, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
                )
            except OSError:
                result.append((key, pack.digest, None))
    return result


def _generation():
    """Every activation change replaces active.json, including A → B → A."""
    try:
        info = (location() / "active.json").lstat()
        return (
            info.st_dev,
            info.st_ino,
            info.st_size,
            info.st_mtime_ns,
            info.st_ctime_ns,
        )
    except FileNotFoundError:
        return None
    except (OSError, RuntimeError):
        # A broken preferences path must not license a cache hit.
        return object()


def snapshot():
    """Use the generation only for in-flight checks and connection-local caches."""
    before = _generation()
    key = tuple(signature())
    return key, before if before == _generation() else object()


def models_match(result, instrument, signature, *, cached):
    """Only the selected mode may provide evidence, even for shared weights."""
    if not isinstance(result, dict):
        return False
    evidence = result.get("model_evidence", {})
    if not isinstance(evidence, dict):
        return False
    enabled = {key for key, *_ in signature}
    for role, item in evidence.items():
        if not isinstance(item, dict):
            return False
        pack = item.get("pack")
        if not isinstance(pack, str) or pack not in enabled:
            return False
        if role == "beats":
            if pack not in BEATS:
                return False
            statuses = ("agree", "different", "unknown", "half_double")
        elif (
            role == instrument and role in ("guitar", "bass", "drums") and pack == role
        ):
            statuses = ("evidence",)
        else:
            return False
        status = item.get("status")
        if status not in statuses and (cached or status != "dsp_fallback"):
            return False
    return True


@contextmanager
def _atomic(path):
    fd, name = tempfile.mkstemp(dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as f:
            yield f
            f.flush()
            os.fsync(f.fileno())
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def _fetch(pack, output):
    if not pack.url.startswith("https://"):
        raise ValueError("No published download")
    with tempfile.TemporaryDirectory() as scratch:
        path = Path(scratch) / pack.filename
        subprocess.run(
            [
                "/usr/bin/curl",
                "-q",
                "--fail",
                "--silent",
                "--proto",
                "=https",
                "--location",
                "--proto-redir",
                "=https",
                "--max-redirs",
                "4",
                "--max-filesize",
                str(pack.size),
                "--max-time",
                "90",
                "-o",
                str(path),
                pack.url,
            ],
            check=True,
            timeout=95,
        )
        _check(path, pack, output)


def listing():
    enabled = active()
    rows = []
    for key, pack in PACKS.items():
        path = location() / pack.filename
        try:
            _check(path, pack)
            state = "installed"
        except (ValueError, OSError):
            state = "invalid" if path.exists() or path.is_symlink() else "absent"
        rows.append(
            {
                "key": key,
                "version": pack.version,
                "file": pack.filename,
                "size": pack.size,
                "state": state,
                "enabled": key in enabled,
                "download": bool(pack.url),
            }
        )
    return {
        "supported": supported(),
        "packs": rows,
        "modes": {k: k in enabled for k in MODES},
    }


def _disable_dependents(enabled, key):
    for mode in list(enabled):
        if key == "runtime" or key in dependencies(mode):
            enabled.pop(mode)


def _save(root, enabled):
    with _atomic(root / "active.json") as output:
        output.write(json.dumps(enabled).encode())


def manage(action, key="", source=None):
    if action == "list":
        return listing()
    if (key not in PACKS and key not in MODES) or action not in (
        "import",
        "download",
        "enable",
        "disable",
        "remove",
    ):
        raise ValueError("Invalid pack operation")
    if key in MODES and action not in ("enable", "disable"):
        raise ValueError("This mode uses existing analysis packs")
    root = location()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not _private(root):
        raise ValueError("Expected a private directory")
    # Share the installer lock so a concurrent pack change cannot restore
    # the previous selection after an explicit uninstall.
    with lock_file(root.parent / ".setup.lock") as stream:
        acquire(stream, wait=False)
        enabled = active()
        if action in ("import", "download", "enable") and not supported():
            raise ValueError("Unsupported runtime")
        if action in ("import", "download"):
            pack = PACKS[key]
            path = root / pack.filename
            with _atomic(path) as output:
                if action == "download":
                    _fetch(pack, output)
                elif source is None:
                    raise ValueError("Missing pack file")
                elif key == "drums" and Path(source).suffix.lower() == ".zip":
                    _import_drums(Path(source), output)
                else:
                    _check(Path(source), pack, output)
                if enabled:
                    try:
                        _check(path, pack)
                    except (OSError, ValueError):
                        # Repairing a missing dependency must not restart a
                        # model. Commit revocation before publishing the file,
                        # but only after fully verifying the replacement.
                        _disable_dependents(enabled, key)
                        _save(root, enabled)
            return listing()
        if action == "remove":
            (root / PACKS[key].filename).unlink(missing_ok=True)
            _disable_dependents(enabled, key)
        elif key == "runtime":
            raise ValueError("Enable a model instead")
        elif action == "disable":
            enabled.pop(key, None)
        else:
            _check(root / PACKS["runtime"].filename, PACKS["runtime"])
            for name in dependencies(key):
                pack = PACKS[name]
                _check(root / pack.filename, pack)
            if key in BEATS:
                for other in BEATS:
                    enabled.pop(other, None)
            enabled[key] = _selection(key)
        _save(root, enabled)
        return listing()
