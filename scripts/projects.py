"""Local desktop project operations. Never expose this dispatcher as an MCP tool."""

from __future__ import annotations

import contextlib
import csv
import hashlib
import heapq
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
from collections import defaultdict, deque
from pathlib import Path
from statistics import median
from uuid import uuid4

from core.tracks import (
    MICS,
    REFERENCES,
    ROLES,
    TARGETS,
    accompaniment,
    performance,
    playing_style,
    suggest_role,
)
from models import registry
from platform_io import acquire, lock_file
from timing_map import song_grid
from track_index import song_folder, wav_files

APP = Path.home() / "Library/Application Support/BakTune"
DEFAULT_CACHE = Path.home() / "Library/Caches/BakTune"
LIMIT = 5_000_000_000
TTL = 30 * 86400
_LOCAL = threading.local()


def _key(value):
    if not isinstance(value, str) or not re.fullmatch("[a-zA-Z0-9_-]{1,80}", value):
        raise ValueError("잘못된 작업 또는 버전 ID입니다.")
    return value


def _bytes(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode()


def _digest(value):
    return hashlib.sha256(_bytes(value)).hexdigest()


def _read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 64_000_000:
        raise ValueError(f"{path.name} 파일을 확인하세요.")
    return json.loads(path.read_bytes())


def _write(path, value, *, immutable=False):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(_bytes(value))
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()  # Windows requires a closed handle before replacement.
            # Writers hold the project lock. FAT volumes lack hard links.
            if immutable and (path.exists() or path.is_symlink()):
                if _read(path) != value:
                    raise ValueError("같은 버전 이름에 다른 내용이 있어요.")
            else:
                tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def _directory(path):
    if path.is_symlink():
        raise ValueError(f"{path.name} 링크 폴더는 열 수 없습니다.")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def _cache():
    preference = APP / "cache.json"
    root = Path(_read(preference)["folder"]) if preference.exists() else DEFAULT_CACHE
    if not root.is_dir() and root != DEFAULT_CACHE:
        raise ValueError("캐시 드라이브를 다시 연결하거나 위치를 변경하세요.")
    return _directory(_directory(root) / "analysis-v1")


def _jobfile(job):
    return APP / "Jobs" / (_key(job) + ".cancel")


def cancel_point(job):
    if job and _jobfile(job).exists():
        raise InterruptedError("작업을 취소했어요.")


@contextlib.contextmanager
def _exclusive(path, job=None, *, wait=True):
    with lock_file(path) as stream:
        while True:
            cancel_point(job)
            try:
                acquire(stream, wait=False)
                break
            except BlockingIOError:
                if not wait:
                    raise
                time.sleep(0.05)
        yield


def _root(path):
    root = Path(path)
    if root.is_symlink() or not root.is_dir() or root.suffix != ".baktune":
        raise ValueError("박튠 프로젝트 폴더를 다시 선택하세요.")
    root = root.resolve()
    if any(
        (root / name).is_symlink()
        for name in (
            "versions",
            "sources",
            "history",
            "analysis",
            "decisions",
            "exports",
        )
    ):
        raise ValueError("프로젝트 내부 링크를 제거하세요.")
    return root


@contextlib.contextmanager
def lock(path):
    root = _root(path)
    held = getattr(_LOCAL, "held", set())
    if root in held:
        yield
        return
    with _exclusive(root / "write.lock"):
        _LOCAL.held = held | {root}
        try:
            yield
        finally:
            _LOCAL.held = held


def _sha(path, job=None):
    with path.open("rb") as f:
        before = os.fstat(f.fileno())
        h = hashlib.sha256()
        while data := f.read(2**20):
            cancel_point(job)
            h.update(data)
        after = path.stat()
        if (before.st_dev, before.st_ino, before.st_ctime_ns, before.st_size) != (
            after.st_dev,
            after.st_ino,
            after.st_ctime_ns,
            after.st_size,
        ):
            raise ValueError(f"{path.name} 파일이 작업 중 바뀌었습니다.")
        return h.hexdigest()


def scan(folder):
    from studio import audio_io

    try:
        root = song_folder(folder)
    except ValueError as exc:
        raise ValueError("이 곡의 WAV 폴더를 선택하세요.") from exc
    tracks: list[dict] = []
    for path in wav_files(root):
        rel = unicodedata.normalize("NFC", str(path.relative_to(root)))
        track = {
            "id": hashlib.sha256(rel.encode()).hexdigest()[:16],
            "name": rel,
            "path": str(path),
            "role": suggest_role(path.stem),
            "bytes": path.stat().st_size,
        }
        try:
            info = audio_io.info(path)
            track.update(
                rate=info.samplerate,
                channels=info.channels,
                frames=info.frames,
                format=info.subtype,
                eligible=info.channels in (1, 2)
                and info.subtype in ("PCM_24", "FLOAT")
                and 22050 <= info.samplerate <= 384000
                and info.frames > 0,
            )
        except (OSError, ValueError, RuntimeError):
            track.update(
                eligible=False,
                role="skip",
                rate=0,
                channels=0,
                frames=0,
                format="invalid",
                error="WAV를 다시 내보내세요.",
            )
        tracks.append(track)
    if len({t["id"] for t in tracks}) != len(tracks):
        raise ValueError("같은 이름으로 인식되는 파일이 있어요. 이름을 구분해 주세요.")
    return {
        "folder": str(root),
        "tracks": sorted(tracks, key=lambda t: t["name"].casefold()),
    }


def _check_space(folder, size):
    deficit = size + 1024 * 1024 - shutil.disk_usage(folder).free
    if deficit > 0:
        raise ValueError(
            f"{folder}에 {(deficit + 999999) // 1000000} MB가 더 필요해요. 저장 위치를 바꿔 주세요."
        )


def _commit(root, state):
    token = _digest(state)
    _write(root / "history" / (token + ".json"), state, immutable=True)
    # Only a published manifest may be recovered. If the process is interrupted
    # between writes, never infer approval from a newer, uncommitted history file.
    marker = root / "history" / "published.json"
    marker.unlink(missing_ok=True)
    _write(root / "project.json", {**state, "commit": token})
    # A missing receipt disables recovery, without turning a published
    # transaction into a repeatable write.
    with contextlib.suppress(OSError):
        _write(marker, {"commit": token})


def _load(root):
    state = _read(root / "project.json")
    token = state.pop("commit")
    if state.get("schema") != 1 or _digest(state) != token:
        raise ValueError("프로젝트 기록이 손상되었습니다.")
    return state


def recover_manifest(path, expected=None):
    """Inspect or explicitly restore a damaged manifest using a published hash."""
    root = _root(path)
    with lock(root):
        target = root / "project.json"
        damaged = "프로젝트 기록이 손상되었습니다."
        if target.is_symlink() or (
            target.exists()
            and (not target.is_file() or target.stat().st_size > 64_000_000)
        ):
            raise ValueError(damaged)
        try:
            _load(root)
        except (ValueError, KeyError, FileNotFoundError, AttributeError, TypeError):
            pass
        else:
            raise ValueError("다른 창에서 변경되었습니다. 다시 열어 주세요.")
        original = target.read_bytes() if target.exists() else None
        marker = _read(root / "history" / "published.json")
        token = marker["commit"]
        if not isinstance(token, str) or not re.fullmatch("[0-9a-f]{64}", token):
            raise ValueError(damaged)
        state = _read(root / "history" / (token + ".json"))
        if (
            _digest(state) != token
            or state["schema"] != 1
            or _digest(_read(root / "sources.json")) != state["sourceHash"]
        ):
            raise ValueError(damaged)
        for identifier in state["versions"]:
            _version(root, state, identifier)
        proof = _digest(
            [
                token,
                hashlib.sha256(original).hexdigest() if original is not None else None,
            ]
        )
        if expected is None:
            return {"proof": proof, "revision": state["revision"]}
        if proof != expected:
            raise ValueError("다른 창에서 변경되었습니다. 다시 열어 주세요.")
        if original is not None:
            backup = root / "history" / ("damaged-" + uuid4().hex + ".bak")
            with backup.open("xb") as out:
                out.write(original)
                out.flush()
                os.fsync(out.fileno())
        if (
            target.is_symlink()
            or (target.read_bytes() if target.exists() else None) != original
        ):
            raise ValueError("다른 창에서 변경되었습니다. 다시 열어 주세요.")
        _write(target, {**state, "commit": token})
        return {"restored": True}


def _draft_sections(rows):
    # A draft may have overlapping or incomplete ranges. Musical validation
    # belongs to preparation. Never store markup, paths or player decisions.
    if not isinstance(rows, list) or len(rows) > 100:
        raise ValueError("비교안 구간을 확인하세요.")
    fields = {"first", "last", "bar", "beat", "ms"}
    for row in rows:
        if (
            not isinstance(row, dict)
            or not fields <= row.keys() <= fields | {"sample"}
            or any(
                type(row[k]) is not int
                or not (0 if k == "sample" else 1) <= row[k] < 2**53
                for k in row.keys() - {"beat", "ms"}
            )
            or any(
                type(row[k]) not in (int, float)
                or not -(2**53) < row[k] < 2**53
                or not math.isfinite(row[k])
                for k in ("beat", "ms")
            )
        ):
            raise ValueError("비교안 수치를 확인하세요.")
    return rows


def _read_draft(root, state):
    file = root / "draft.json"
    if file.is_symlink():
        raise ValueError("초안 파일을 확인하세요.")
    if not file.exists():
        return {"draftToken": None, "sections": []}
    if file.stat().st_size > 64_000:
        raise ValueError("초안 파일을 확인하세요.")
    value = _read(file)
    token = value.pop("commit", None) if isinstance(value, dict) else None
    if (
        not token
        or value.get("schema") != 1
        or value.get("id") != state["id"]
        or token != _digest(value)
        or not value.get("sections")
    ):
        raise ValueError("저장된 초안을 확인하세요.")
    return {"draftToken": token, "sections": _draft_sections(value["sections"])}


def comparison_draft(req):
    """Keep one local scratchpad separate from the project and review revisions."""
    root = _root(req["project"])
    with lock(root):
        state = _load(root)
        if req.get("id") != state["id"]:
            raise ValueError("프로젝트가 변경됐어요. 다시 열어 주세요.")
        current = _read_draft(root, state)
        if "sections" not in req:
            return current
        if (
            type(req.get("revision")) is not int
            or req["revision"] != state["revision"]
            or "draftToken" not in req
            or req["draftToken"] != current["draftToken"]
        ):
            return {"conflict": True}
        rows = _draft_sections(req["sections"])
        if not rows:
            (root / "draft.json").unlink(missing_ok=True)
            return {"draftToken": None}
        value = {"schema": 1, "id": state["id"], "nonce": uuid4().hex, "sections": rows}
        token = _digest(value)
        _write(root / "draft.json", {**value, "commit": token})
        return {"draftToken": token}


def consume_draft(root, state, req):
    """Under the project lock, remove only the draft actually rendered."""
    current = _read_draft(root, state)
    if (
        not current["draftToken"]
        or req.get("draftToken") != current["draftToken"]
        or current["sections"] != req["sections"]
    ):
        return False
    (root / "draft.json").unlink()
    return True


def _version(root, state, identifier):
    index = state["versions"].index(_key(identifier))
    value = _read(root / "versions" / (identifier + ".json"))
    if _digest(value) != state["versionHashes"][index]:
        raise ValueError("버전 내용이 바뀌었습니다. 기존 기록을 확인하세요.")
    return value


def version(path, identifier):
    root = _root(path)
    return _version(root, _load(root), identifier)


def _fingerprint(path):
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def _matches(source, expected, job, quick):
    fingerprints = getattr(_LOCAL, "verified", {})
    identity = _fingerprint(source)
    key = (str(source), expected)
    if quick and fingerprints.get(key) == identity:
        return True
    if _sha(source, job) != expected or _fingerprint(source) != identity:
        return False
    if len(fingerprints) > 1024:
        fingerprints.clear()
    fingerprints[key] = identity
    _LOCAL.verified = fingerprints
    return True


def open_project(path, *, job=None, quick=False):
    root = _root(path)
    state = _load(root)
    sources = _read(root / "sources.json")
    if _digest(sources) != state["sourceHash"]:
        raise ValueError("원본 목록이 바뀌었습니다.")
    ready = True
    for t in sources:
        location = state["locations"].get(t["id"], t["path"])
        source = Path(location)
        if not source.is_absolute():
            if location != "sources/" + _key(t["id"]) + ".wav":
                raise ValueError("잘못된 내장 파일 경로입니다.")
            source = root / location
        t["path"] = str(source)
        try:
            if (
                source.suffix.lower() != ".wav"
                or source.is_symlink()
                or not source.is_file()
                or source.resolve() != source
            ):
                t["status"] = "missing"
            else:
                t["status"] = (
                    "ok" if _matches(source, t["sha256"], job, quick) else "changed"
                )
        except InterruptedError:
            raise
        except OSError:
            t["status"] = "missing"
        if t["status"] != "ok":
            ready = False
    current = state["current"]
    return {
        **state,
        "project": str(root),
        "tracks": sources,
        "ready": ready,
        "latest": _version(root, state, current) if current else None,
    }


def _advance(root, expected, **changes):
    state = _load(root)
    if type(expected) is not int or expected != state["revision"]:
        raise ValueError("다른 창에서 변경되었습니다. 다시 열어 주세요.")
    return {**state, **changes, "revision": expected + 1, "previous": _digest(state)}


def record_version(path, revision, plan):
    root = _root(path)
    key = _key(plan.get("review") or plan.get("id"))
    with lock(root):
        state = _advance(root, revision, current=key)
        if key in state["versions"]:
            raise ValueError("이미 존재하는 버전입니다.")
        _write(root / "versions" / (key + ".json"), plan, immutable=True)
        state["versions"].append(key)
        state["versionHashes"].append(_digest(plan))
        _commit(root, state)
    return open_project(root, quick=True)


def check_tempo_estimate(estimate_id, scanned, bpm):
    """An automatic value must still belong to this import at publication."""
    if estimate_id is None:
        return
    from project_link import HOME
    from session_setup import proposal

    hint = proposal(HOME, scanned)
    if (
        not hint
        or hint.get("estimated") is not True
        or hint.get("id") != estimate_id
        or hint.get("bpm") != bpm
    ):
        raise ValueError("추정 템포가 만료됐어요. BPM을 직접 확인해 주세요.")


def _create(req):
    instrument = performance(req)
    style = playing_style(req)
    dest = Path(req["project"]).absolute()
    if dest.exists() or dest.is_symlink() or dest.suffix != ".baktune":
        raise ValueError("사용하지 않은 .baktune 이름을 지정하세요.")
    bpm = float(req["bpm"])
    if (
        ("tempoChanges" not in req and not 30 <= bpm <= 300)
        or req.get("downbeat_sec", 0) != 0
        or req.get("beats", 4) != 4
    ):
        raise ValueError("1마디 시작점이 0인 4/4 고정 템포 녹음과 BPM을 확인하세요.")
    scan_result = scan(req["folder"])
    if req.get("snapshot") is not None:
        from session_setup import fingerprint

        if fingerprint(scan_result) != req["snapshot"]:
            raise ValueError("폴더의 파일 목록이 바뀌었어요. 다시 불러와 주세요.")
    # Embedded copies replace track paths. Keep original paths for the last
    # identity check, including recordings outside the selected group.
    tracks = [t.copy() for t in scan_result["tracks"]]
    roles = req.get("roles", {})
    if roles and set(roles) != {t["id"] for t in tracks}:
        raise ValueError("폴더의 파일 목록이 바뀌었어요. 다시 불러와 주세요.")
    for t in tracks:
        t["role"] = roles.get(t["id"], t["role"])
        if t["role"] not in ROLES:
            raise ValueError(f"{t['name']}의 역할을 확인하세요.")
    tracks = [t for t in tracks if t["role"] != "skip"]
    by_id = {t["id"]: t for t in tracks}
    mics = req["microphones"]
    reference = req.get("reference") or None
    if (
        not isinstance(mics, list)
        or not mics
        or len(set(mics)) != len(mics)
        or not set(mics) <= by_id.keys()
    ):
        raise ValueError("작업할 연주를 한 트랙 이상 선택하세요.")
    # Older callers explicitly passed only a drum group, without this flag.
    if "instrument" in req and len(mics) > 1 and req.get("confirmed") is not True:
        raise ValueError("한 번의 연주를 동시에 녹음한 트랙끼리만 묶어 주세요.")
    if reference is not None and (
        reference not in by_id
        or reference in mics
        or by_id[reference]["role"] not in accompaniment(instrument)
    ):
        raise ValueError("기준 악기를 다시 선택하세요.")
    anchor = by_id[mics[0]]
    grid = song_grid(req, anchor["rate"], anchor["frames"])
    initial_tempo = grid.fields["bpm"] if grid else bpm
    check_tempo_estimate(req.get("estimateId"), scan_result, initial_tempo)
    physical = set()
    for t in tracks:
        st = Path(t["path"]).stat()
        inode = (st.st_dev, st.st_ino)
        if inode in physical:
            raise ValueError(f"{t['name']} 파일을 중복 선택했습니다.")
        physical.add(inode)
        if t["id"] in mics and t["role"] not in TARGETS[instrument]:
            raise ValueError("작업할 악기와 선택한 트랙의 역할을 확인하세요.")
        if t["id"] in mics and not t["eligible"]:
            raise ValueError(
                f"{t['name']}은 모노 또는 스테레오 24비트 PCM 또는 32비트 부동소수점 WAV로 다시 내보내거나 묶음에서 빼세요."
            )
        if (
            t["channels"] not in (1, 2)
            or t["frames"] <= 0
            or t["rate"] != anchor["rate"]
            or (t["id"] in mics and t["frames"] != anchor["frames"])
        ):
            raise ValueError(
                f"{t['name']}의 형식 또는 길이가 달라요. DAW에서 같은 시작·끝과 {anchor['rate']}Hz로 다시 내보내세요."
            )
    embed = bool(req.get("embed"))
    job = req.get("job")
    dest.parent.mkdir(parents=True, exist_ok=True)
    _check_space(dest.parent, sum(t["bytes"] for t in tracks) if embed else 0)
    with _exclusive(dest.parent / ("." + dest.name + ".lock"), job):
        if dest.exists() or dest.is_symlink():
            raise FileExistsError(dest)
        with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".baktune-") as temp:
            root = Path(temp)
            for name in (
                "analysis",
                "versions",
                "history",
                "decisions",
                "sources",
                "exports",
            ):
                _directory(root / name)
            for t in tracks:
                source = Path(t["path"])
                t["sha256"] = _sha(source, job)
                if embed:
                    target = root / "sources" / (t["id"] + ".wav")
                    shutil.copyfile(source, target)
                    if _sha(target, job) != t["sha256"]:
                        raise ValueError("복사한 원본을 검증하지 못했어요.")
                    t["path"] = str(target.relative_to(root))
            _write(root / "sources.json", tracks)
            _commit(
                root,
                {
                    "schema": 1,
                    "id": uuid4().hex,
                    "folderKey": _digest(scan_result["folder"]),
                    "name": dest.stem,
                    "instrument": instrument,
                    **({"style": style} if style else {}),
                    "bpm": bpm,
                    **(grid.fields if grid else {}),
                    "beats": 4,
                    "downbeat_sec": 0,
                    "microphones": mics,
                    "reference": reference,
                    "revision": 1,
                    "sourceHash": _digest(tracks),
                    "locations": {},
                    "versions": [],
                    "versionHashes": [],
                    "current": None,
                    "previous": None,
                },
            )
            cancel_point(job)
            check_tempo_estimate(req.get("estimateId"), scan_result, initial_tempo)
            root.rename(dest)
    return open_project(dest)


def _relink(req):
    root = _root(req["project"])
    source = Path(req["path"])
    if source.is_symlink() or not source.is_file() or source.suffix.lower() != ".wav":
        raise ValueError("원본 WAV를 확인하세요.")
    source = source.resolve()
    with lock(root):
        state = _advance(root, req["revision"])
        tracks = open_project(root, quick=True)["tracks"]
        t = next((t for t in tracks if t["id"] == req["id"]), None)
        if t is None:
            raise ValueError("다시 연결할 트랙을 선택하세요.")
        if _sha(source) != t["sha256"]:
            raise ValueError("내용이 달라요. 같은 원본 파일을 선택하세요.")
        state["locations"][req["id"]] = str(source)
        _commit(root, state)
    return open_project(root, quick=True)


def _analysis_tracks(state):
    instrument = performance(state)
    groups = {}
    signatures = {}
    by_id = {track["id"]: track for track in state["tracks"]}
    if instrument != "drums":
        # The first recording supplies note times. Simultaneous captures
        # are for phase checks. Doubles are only compared by explicit choice.
        keys = {instrument: state["microphones"]}
        if state["reference"]:
            keys["reference"] = [state["reference"]]
        for role, ids in keys.items():
            groups[role] = [by_id[key]["path"] for key in ids]
            signatures[role] = [by_id[key]["sha256"] for key in ids]
        return groups, signatures
    reference_role = next(
        (t["role"] for t in state["tracks"] if t["id"] == state["reference"]), None
    )
    selected = set(state["microphones"])
    for key in dict.fromkeys([*state["microphones"], *by_id]):
        t = by_id[key]
        role = t["role"]
        # Membership is explicit, even when the file has no useful name.
        if key in selected:
            role = role if role in MICS else "drum"
        elif role not in REFERENCES:
            continue
        elif role == reference_role and t["id"] != state["reference"]:
            # A louder double must never replace a chosen reference.
            continue
        elif role in ("backing", "vocal") and t["id"] != state["reference"]:
            continue
        groups.setdefault(role, []).append(t["path"])
        signatures.setdefault(role, []).append(t["sha256"])
    if not MICS.intersection(groups):
        raise ValueError("분석할 마이크를 선택하세요.")
    return groups, signatures


def listening_candidates(events, reference=None):
    """Scan every event. Keep the strongest cue per bar and up to 64 extra hits.

    The ranking orders listening, never an edit. Reference and fallback grid
    observations have separate local baselines for each recorded source.
    """
    history = defaultdict(deque)
    bars = {}

    def scored():
        for position, row in enumerate(events):
            value = row.get("reference_ms")
            if value is None and reference:
                value = row.get(reference)
            matched = value not in (None, "")
            delta = float(value) if matched else row["ms"]
            previous = history[(row["source"], matched)]
            bar = row["bar"]
            while previous and previous[0][0] < bar - 4:
                previous.popleft()
            if len(previous) >= 3:
                row["local_ms"] = round(delta - median(x[1] for x in previous), 1)
            previous.append((bar, delta))
            if len(previous) > 16:
                previous.popleft()
            rank = abs(delta), -position
            if bar not in bars or rank > bars[bar][0]:
                bars[bar] = rank, row
            yield rank, row

    extra = heapq.nlargest(64, scored(), key=lambda pair: pair[0])
    peaks = sorted(bars.values(), key=lambda pair: pair[0], reverse=True)
    candidates = [row for _, row in peaks]
    candidates.extend(row for _, row in extra if row is not bars[row["bar"]][1])
    return candidates, len(peaks)


def _beat_role(groups):
    return next(role for role in groups if role in MICS)


def _run_engine(spec, folder, job):
    cfg = folder / "input.json"
    _write(cfg, spec)
    report = folder / "report"
    pitched = performance(spec) != "drums"
    engine = "performance_analysis.py" if pitched else "analyze.py"
    with subprocess.Popen(
        [
            sys.executable,
            "-EsB",
            str(Path(__file__).with_name(engine)),
            str(cfg),
            str(report),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ) as process:
        try:
            while process.poll() is None:
                cancel_point(job)
                time.sleep(0.05)
        except BaseException:
            process.kill()
            raise
        if process.returncode:
            raise ValueError(
                "분석에 실패했습니다. 트랙 형식과 사용 가능한 디스크 공간을 확인하세요."
            )
    report_data = _read(report / "summary.json")
    if not pitched and registry.active():
        from tempo_estimate import attach_beats

        main = spec["tracks"][_beat_role(spec["tracks"])][0]
        attach_beats(report_data, Path(main), spec["bpm"])
    candidates, bars = ranked_hits(
        report, pitched, report_data, spec.get("referenceRole")
    )
    result = {
        k: report_data[k]
        for k in ("listen_bars", "warnings", "polarity", "sample_rate", "frames")
    }
    if "model_evidence" in report_data:
        result["model_evidence"] = report_data["model_evidence"]
    result.update(
        count=report_data["candidates"],
        bars=bars,
        candidates=candidates,
    )
    return result


def ranked_hits(report, pitched, report_data, reference_role):
    """Give the player and the chat the same whole-song listening order."""

    supported = (
        set(report_data["model_supported"])
        if "model_supported" in report_data
        else None
    )

    def hits(csvfile):
        rows = csv.reader(csvfile)
        fields = next(rows, [])
        if not fields:
            return
        # A new grid can reuse the detections but still needs to rank every
        # hit. Resolve column positions and conversions just once per report.
        index = {field: i for i, field in enumerate(fields)}
        sample = index.get("sample")
        references = []
        extras = []
        if pitched:
            for name in ("reference_ms", "hold_ms", "gap_ms", "attack_db_rel"):
                field = "vs_reference_ms" if name == "reference_ms" else name
                extras.append((name, index[field], float))
        else:
            references = [
                (role, index[f"vs_{role}_ms"])
                for role in REFERENCES
                if f"vs_{role}_ms" in index
            ]
        if "suggested_samples" in index:
            from core.quantize import PROPOSAL_FIELDS

            extras.extend(
                (name, index.get(name), convert)
                for name, convert in PROPOSAL_FIELDS.items()
            )
        for row in rows:
            if not row:
                continue
            if len(row) != len(fields):
                raise ValueError("Incomplete report row")
            event = {
                "bar": int(row[index["bar"]]),
                "beat": int(row[index["beat"]]),
                "sub": row[index["sub"]],
                "source": row[index["source"]],
                "sample": int(row[sample])
                if sample is not None
                else round(float(row[index["seconds"]]) * report_data["sample_rate"]),
                "ms": float(row[index["vs_grid_ms"]]),
                "flags": row[index["flags"]],
            }
            for role, column in references:
                event[role] = row[column]
            for name, column, convert in extras:
                event[name] = (
                    convert(row[column]) if column is not None and row[column] else None
                )
            if supported is not None:
                event["model_supported"] = event["sample"] in supported
            yield event

    with (report / "hits.csv").open(encoding="utf-8-sig", newline="") as csvfile:
        return listening_candidates(hits(csvfile), reference_role)


def cached_analysis(path, job=None):
    from importlib.metadata import version as installed_version

    state = open_project(path, job=job, quick=True)
    if not state["ready"]:
        raise ValueError("원본을 다시 연결하고 분석하세요.")
    groups, signatures = _analysis_tracks(state)
    # Relinks and content-identical projects can share the measurement cache.
    # Resolve source names against the open project on every read.
    labels = {track["path"]: track["name"] for track in state["tracks"]}
    sources = {
        f"{role}{index}": labels[path]
        for role, paths in groups.items()
        for index, path in enumerate(paths, 1)
    }
    inputs = {
        "bpm": state["bpm"],
        "downbeat_sec": 0,
        "beats": 4,
        "instrument": performance(state),
        "referenceRole": next(
            (t["role"] for t in state["tracks"] if t["id"] == state["reference"]), None
        ),
    }
    if style := playing_style(state):
        inputs["style"] = style
    if "tempoChanges" in state:
        inputs.update(
            tempoChanges=state["tempoChanges"], downbeatFrame=state["downbeatFrame"]
        )
    root = _cache()
    engine = Path(__file__).with_name("analyze.py")
    # File identity guards this request across waits and enable/disable cycles.
    # Only the semantic selection belongs in the persistent key.
    settings = registry.snapshot()
    model_signature = settings[0]
    # The digest sorts dictionary keys, but beat analysis follows mic selection
    # order. Within each role, signatures already preserve the recording order.
    beat_role = None
    if inputs["instrument"] == "drums" and any(
        key in registry.BEATS for key, *_ in model_signature
    ):
        beat_role = _beat_role(groups)
    key = _digest(
        [
            6,
            model_signature,
            *(_sha(p) for p in sorted((engine.parent / "models").glob("*.py"))),
            _sha(engine.with_name("model_inference.py")),
            _sha(engine.with_name("tempo_estimate.py")),
            _sha(engine),
            _sha(engine.with_name("adaptive_joins.py")),
            _sha(engine.with_name("group_edits.py")),
            *(_sha(p) for p in sorted((engine.parent / "core").glob("*.py"))),
            _sha(engine.with_name("performance_analysis.py")),
            _sha(engine.with_name("timing_map.py")),
            _sha(engine.parent.parent / "assets/player/audio_io.py"),
            installed_version("numpy"),
            installed_version("scipy"),
            inputs,
            signatures,
            beat_role,
            next(
                (t["sha256"] for t in state["tracks"] if t["id"] == state["reference"]),
                None,
            ),
        ]
    )
    target = root / (key + ".json")
    with _exclusive(root / (key + ".lock"), job):
        if target.is_file() and not target.is_symlink():
            try:
                obj = _read(target)
                if (
                    obj["key"] == key
                    and obj["digest"] == _digest(obj["result"])
                    and registry.models_match(
                        obj["result"],
                        inputs["instrument"],
                        model_signature,
                        cached=True,
                    )
                    and settings == registry.snapshot()
                ):
                    os.utime(target, None)
                    return {**obj["result"], "sources": sources, "cached": True}
            except (ValueError, KeyError, OSError, TypeError):
                pass
        _check_space(root, 2_000_000)
        with tempfile.TemporaryDirectory(dir=root, prefix=".work-") as tmp:
            result = _run_engine({**inputs, "tracks": groups}, Path(tmp), job)
        checked = open_project(path, job=job)
        if (
            not checked["ready"]
            or checked["id"] != state["id"]
            or _analysis_tracks(checked)[1] != signatures
        ):
            raise ValueError("분석 중 원본이 바뀌었어요. 다시 확인해 주세요.")
        cancel_point(job)
        stable = settings == registry.snapshot()
        if (not stable and result.get("model_evidence")) or not registry.models_match(
            result, inputs["instrument"], model_signature, cached=False
        ):
            raise ValueError("분석 중 모델 설정이 바뀌었어요. 다시 분석하세요.")
        if stable and all(
            item["status"] != "dsp_fallback"
            for item in result.get("model_evidence", {}).values()
        ):
            _write(target, {"key": key, "digest": _digest(result), "result": result})
    _storage(None, prune=True)
    return {**result, "sources": sources, "cached": False}


def _storage(path, *, clean=False, prune=False):
    cache = _cache()
    now = time.time()
    items = []
    for p in cache.iterdir():
        if (
            re.fullmatch("[0-9a-f]{64}\\.json", p.name)
            and not p.is_symlink()
            and p.is_file()
            and p.with_suffix(".lock").is_file()
            and not p.with_suffix(".lock").is_symlink()
        ):
            try:
                st = p.stat()
                items.append((st.st_mtime, st.st_size, p))
            except FileNotFoundError:
                pass
    total = sum(size for _, size, _ in items)
    freed = 0
    freeable = 0
    for stamp, size, p in sorted(items):
        try:
            with _exclusive(p.with_suffix(".lock"), wait=False):
                if p.is_symlink() or p.stat().st_mtime != stamp:
                    continue
                if clean or (prune and (total - freed > LIMIT or now - stamp > TTL)):
                    p.unlink()
                    freed += size
                else:
                    freeable += size
        except (BlockingIOError, FileNotFoundError):
            continue
    project_size = references = 0
    if path:
        root = _root(path)
        project_size = sum(
            p.stat().st_size
            for p in root.rglob("*")
            if not p.is_symlink() and p.is_file()
        )
        state = _load(root)
        references = sum(
            t["bytes"]
            for t in _read(root / "sources.json")
            if Path(state["locations"].get(t["id"], t["path"])).is_absolute()
        )
    return {
        "cache_bytes": total - freed,
        "freed_bytes": freed,
        "reclaimable_bytes": freeable,
        "reference_bytes": references,
        "project_bytes": project_size,
        "free_bytes": shutil.disk_usage(cache).free,
        "cache_folder": str(cache.parent),
    }


def dispatch(request):
    action = request["action"]
    if action.startswith("song_"):
        from song_review import dispatch as song_dispatch

        return song_dispatch(request)
    if action == "scan":
        return scan(request["folder"])
    if action == "create":
        return _create(request)
    if action == "open":
        return open_project(request["project"], job=request.get("job"))
    if action == "relink":
        return _relink(request)
    if action == "analyze":
        return cached_analysis(request["project"], request.get("job"))
    if action == "cancel":
        _directory(APP / "Jobs")
        _write(_jobfile(request["job"]), True)
        return {"cancelled": True}
    if action in ("storage", "clean"):
        return _storage(request.get("project"), clean=action == "clean")
    if action == "cache_location":
        folder = request.get("folder")
        file = _directory(APP) / "cache.json"
        if folder is None:
            file.unlink(missing_ok=True)
        else:
            parent = Path(folder).resolve(strict=True)
            if not parent.is_dir() or any(
                p.suffix == ".baktune" for p in (parent, *parent.parents)
            ):
                raise ValueError("프로젝트 밖의 캐시 폴더를 선택하세요.")
            _write(file, {"folder": str(_directory(parent / "BakTune"))})
        return _storage(request.get("project"))
    raise ValueError("지원하지 않는 작업입니다.")


if __name__ == "__main__":
    try:
        with contextlib.redirect_stdout(sys.stderr):
            result = dispatch(json.load(sys.stdin))
    except Exception as exc:
        result = {"error": str(exc) or "프로젝트를 확인하세요."}
    print(json.dumps(result, allow_nan=False, ensure_ascii=False))
