"""Multi-section performance reviews. The native client receives JSON, never project scripts."""

import hashlib
import json
import math
import os
import re
import shutil
import tempfile
from pathlib import Path
from uuid import uuid4

import projects
from approvals import section_data
from core.tracks import (
    TARGETS,
    accompaniment,
    channel_groups,
    monitor_matrix,
    performance,
    playing_style,
)
from group_edits import integer as _int
from group_edits import number as _number
from platform_io import relative_path
from timing_map import song_grid

# New comparisons must use the current renderer and protection checks.
# Historical reviews reopen with their exact saved maps and audio.
ENGINE = "performance-3"


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _inside(root, *parts):
    candidate = root.joinpath(*parts)
    _require(
        candidate.resolve() == candidate and candidate.is_relative_to(root),
        "Unsafe review path",
    )
    return candidate


def _encoded(value):
    return json.dumps(
        value, ensure_ascii=False, allow_nan=False, sort_keys=True
    ).encode()


def _write(path, value):
    data = _encoded(value)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as target:
        tmp = Path(target.name)
        try:
            target.write(data)
            target.flush()
            os.fsync(target.fileno())
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def _read(path, expected):
    raw = path.read_bytes()
    _require(
        hashlib.sha256(raw).hexdigest() == expected,
        f"파일이 변경됐어요. 다시 확인하세요 · {path.name}",
    )
    return raw.decode()


def _identifier(value):
    _require(
        isinstance(value, str) and re.fullmatch("[a-f0-9]{32}", value),
        "Invalid review ID",
    )
    return value


def _config(state, req):
    from prepare import planned_sections

    tracks = {t["id"]: t for t in state["tracks"]}
    instrument = performance(state)
    style = playing_style(state)
    mics = state["microphones"]
    _require(
        bool(mics) and len(set(mics)) == len(mics),
        "작업할 연주를 한 트랙 이상 선택하세요.",
    )
    sources = []
    for i, key in enumerate(mics, 1):
        track = tracks[key]
        _require(
            track["eligible"] and track["role"] in TARGETS[instrument],
            f"{track['name']} · 모노 또는 스테레오 24비트 PCM 또는 32비트 부동소수점 WAV로 다시 내보내 주세요.",
        )
        sources.append(
            {
                "file": track["path"],
                "name": f"{i:02} {Path(track['name']).name}",
                "sha256": track["sha256"],
                "track": key,
            }
        )
    parts = []
    for key, track in tracks.items():
        if key not in mics and track["role"] in accompaniment(instrument):
            parts.append(
                {
                    "file": track["path"],
                    "label": track["name"],
                    "track": key,
                    "role": "vocal" if track["role"] == "vocal" else "part",
                    **({"reference": True} if key == state["reference"] else {}),
                    "sha256": track["sha256"],
                }
            )
    first = tracks[mics[0]]
    locale = req.get("locale", "ko")
    grid = song_grid(
        {**state, **{k: req[k] for k in ("tempoChanges", "downbeatFrame") if k in req}},
        first["rate"],
        first["frames"],
    )
    bpm = grid.fields["bpm"] if grid else _number(state["bpm"])
    _require(0 < bpm <= 400 and locale in ("ko", "en"), "Check tempo and language")
    sections = planned_sections(
        req["sections"], bpm, first["rate"], first["frames"], locale, grid
    )
    for item in sources + parts:
        track = tracks[item["track"]]
        _require(
            track["rate"] == first["rate"]
            and (item["track"] not in mics or track["frames"] == first["frames"]),
            f"{track['name']} · 같은 샘플레이트와 시작·끝 지점으로 다시 내보내 주세요.",
        )
    return {
        "aligned": True,
        "instrument": instrument,
        **({"style": style} if style else {}),
        "bpm": bpm,
        **(grid.fields if grid else {}),
        "sources": sources,
        "matrix": monitor_matrix([tracks[key]["channels"] for key in mics]),
        "groups": channel_groups((tracks[key] for key in mics), instrument),
        "parts": parts,
        "sections": sections,
        "song": state["name"],
        "locale": locale,
    }


def _hashes(root, studio, sections):
    from delivery import sha

    return {
        "index": sha(_inside(root, studio, "index.html")),
        "data": {
            str(i): sha(_inside(root, studio, f"{i:02}", "data.js"))
            for i in range(1, sections + 1)
        },
    }


def _metadata(root, studio, checks):
    html = _read(_inside(root, studio, "index.html"), checks["index"])
    player, end = json.JSONDecoder().raw_decode(html.split("const project=", 1)[1])
    timing, _ = json.JSONDecoder().raw_decode(
        html.split("const project=", 1)[1][end:].removeprefix(",timing=")
    )
    return player, timing


def _layer(root, studio, checks, key):
    folder = f"{int(key):02}"
    text = _read(_inside(root, studio, folder, "data.js"), checks["data"][key])
    return section_data(text)


def _space(path, size):
    available = shutil.disk_usage(path).free
    _require(
        available >= size,
        f"공간이 {math.ceil((size - available) / 1_000_000)} MB 더 필요해요. 다른 저장 위치를 선택하세요.",
    )


def _prepare(req, root, state):
    # Reopening a saved comparison needs only its verified metadata and audio.
    # Load the rendering stack only when preparing or exporting new material.
    from delivery import sha
    from live_review import validate_reply
    from performance_quality import compact
    from prepare import prepare

    validate_reply(req)
    projects.cancel_point(req.get("job"))
    _require(state["ready"], "원본 위치와 파일을 다시 확인해 주세요.")
    cfg = _config(state, req)
    # Relinking identical files does not invalidate the review.
    identity = dict(cfg)
    for part in ("sources", "parts"):
        identity[part] = [
            {k: v for k, v in row.items() if k != "file"} for row in cfg[part]
        ]
    key = hashlib.sha256(_encoded([ENGINE, state["id"], identity])).hexdigest()[:32]
    # A crash after staging but before the project manifest commit can leave
    # an orphan. Never adopt or overwrite it, even on an identical retry.
    while key not in state["versions"] and (
        _inside(root, "versions", key).exists()
        or _inside(root, "versions", key + ".json").exists()
    ):
        key = hashlib.sha256(key.encode()).hexdigest()[:32]
    if key in state["versions"]:
        return key, state
    _require(
        _int(req["revision"]) == state["revision"],
        "프로젝트가 변경됐어요. 다시 열어 주세요.",
    )
    cfg["project"] = f"baktune:{state['id']}:{key}"
    versions = _inside(root, "versions")
    versions.mkdir(exist_ok=True)
    out = _inside(root, "versions", key)
    _require(
        not out.exists(),
        "중단된 작업이 있어요. 보정안을 변경하거나 이전 작업을 복구하세요.",
    )
    size = sum(
        (r["end"] - r["start"]) * (len(r["versions"]) + 2 * len(cfg["parts"])) * 3
        for r in cfg["sections"].values()
    )
    _space(root, size + 2_000_000)
    with tempfile.TemporaryDirectory(dir=versions) as tmp:
        request = Path(tmp) / "request.json"
        _write(request, cfg)
        staged = versions / (".prepare-" + uuid4().hex)
        try:
            expected = {Path(t["path"]): t["sha256"] for t in state["tracks"]}

            def verify(path):
                digest = expected.get(path)
                _require(
                    digest and projects._matches(path, digest, req.get("job"), True),
                    "원본 파일이 변경됐어요.",
                )
                return digest

            prepare(request, staged, source_digest=verify)
            checks = _hashes(root, staged / "studio", len(cfg["sections"]))
            proof = {}
            quality = {}
            for section in checks["data"]:
                info = _layer(root, staged / "studio", checks, section)[0]
                quality[section] = {
                    code: compact(result) for code, result in info["quality"].items()
                }
                proof[section] = {
                    t["key"]: [t["sha256"], info["dryHashes"][t["key"]]]
                    for t in info["tracks"]
                    if t["version"]
                }
            metadata = {
                "proof": proof,
                "quality": quality,
                "kind": performance(cfg),
                "id": key,
                "review": key,
                "engine": ENGINE,
                "sha256": sha(staged / "plan.json"),
                **checks,
            }
            projects.cancel_point(req.get("job"))
            validate_reply(req)
            staged.rename(out)
            state = projects.record_version(root, state["revision"], metadata)
        finally:
            if staged.exists():
                shutil.rmtree(staged)
    return key, state


def _ready(root, plan, player, review):
    path = _inside(root, "decisions", review, "snapshot.json")
    if not path.exists():
        return {
            "schema": 2,
            "mode": "review",
            "project": plan["project"],
            "revision": 0,
            "saved": dict.fromkeys(plan["sections"]),
            "last": 1,
        }
    _require(path.stat().st_size <= 16 * 1024**2, "선택 파일 크기를 확인하세요.")
    state = json.loads(path.read_bytes())
    _require(
        state["schema"] == 2
        and state["mode"] == "review"
        and state["project"] == player["storage"] == plan["project"]
        and set(state["saved"]) == set(plan["sections"])
        and _int(state["revision"]) >= 0
        and str(_int(state["last"])) in state["saved"],
        "다른 곡 또는 버전의 선택 기록이에요.",
    )
    count = 0
    for row in state["saved"].values():
        if row is None:
            continue
        history = row["history"]
        _require(isinstance(history, list) and history, "선택 이력을 확인하세요.")
        previous = {}
        for event in history:
            _require(
                event.get("before") == previous.get("approved")
                and event.get("beforeSha256") == previous.get("sha256"),
                "이전 선택 이력을 확인하세요.",
            )
            previous = event
        _require(
            all(
                row.get(k) == previous.get(k)
                for k in ("approved", "sha256", "drySha256", "flag")
            ),
            "선택과 이력이 달라요.",
        )
        count += len(history)
    _require(count == state["revision"], "선택 기록 개수가 달라요.")
    return state


def _check_row(key, row, entry):
    _require(
        isinstance(row, dict)
        and type(row.get("flag")) is bool
        and not row.get("unknown")
        and not row.get("invalid"),
        f"{key}번 구간의 승인 기록을 확인하세요.",
    )
    v = row.get("approved")
    if v is None:
        _require(
            row.get("sha256") is None and row.get("drySha256") is None,
            "승인 취소 기록을 확인하세요.",
        )
    else:
        _require(
            isinstance(v, str)
            and entry.get(v) == [row.get("sha256"), row.get("drySha256")],
            f"{key}번 구간의 음원이 달라졌어요. 다시 들어 주세요.",
        )


def _save(req, root, review, snap, checks):
    key = str(_int(req["section"]))
    _require(key in snap["saved"], "Unknown section")
    row = req["row"]
    _check_row(key, row, checks["proof"][key])
    _read(
        _inside(root, "versions", review, "studio", f"{int(key):02}", "data.js"),
        checks["data"][key],
    )
    prev = snap["saved"][key] or {}
    history = row["history"]
    _require(
        isinstance(history, list)
        and history
        and history[:-1] == prev.get("history", []),
        "기존 선택 이력이 바뀌었어요.",
    )
    tail = history[-1]
    _require(
        tail.get("before") == prev.get("approved")
        and tail.get("beforeSha256") == prev.get("sha256")
        and all(
            row.get(k) == tail.get(k)
            for k in ("approved", "sha256", "drySha256", "flag")
        ),
        "선택과 이력이 달라요.",
    )
    snap["saved"][key] = row
    snap["revision"] += 1
    snap["last"] = int(key)
    _require(len(_encoded(snap)) <= 16 * 1024**2, "선택 기록 크기를 확인하세요.")
    _write(_inside(root, "decisions", review, "snapshot.json"), snap)


def _view(state, snap, review, plan, player, timing, checks):
    pending = []
    for key, row in snap["saved"].items():
        if row is not None:
            _check_row(key, row, checks["proof"][key])
        if not row or not row["approved"] or row["flag"]:
            pending.append(int(key))
    tracks = {t["id"]: t for t in state["tracks"]}
    channels = len(plan["sources"])
    length = tracks[state["microphones"][0]]["frames"]
    payload = sum(
        tracks[key]["channels"]
        * (4 if tracks[key]["format"] == "FLOAT" else 3)
        * length
        + 60
        for key in state["microphones"]
    )
    return {
        **snap,
        "review": review,
        **{k: plan[k] for k in ("tempoChanges", "downbeatFrame", "bpm") if k in plan},
        "versions": state["versions"],
        "project": state["project"],
        "projectRevision": state["revision"],
        "player": player,
        "timing": timing,
        "complete": not pending and state["ready"],
        "pending": sorted(pending),
        "quality": checks.get("quality", {}),
        "ready": state["ready"],
        "channels": channels,
        "instrument": performance(state),
        "estimatedBytes": math.ceil(payload * 2.02) + 262144,
        "directory": str(Path(state["project"]) / "exports"),
        "labels": {k: s["labels"] for k, s in plan["sections"].items()},
    }


def _validated_layers(root, studio, checks):
    from delivery import sha

    for key, h in checks["data"].items():
        _require(
            sha(_inside(root, studio, f"{int(key):02}", "data.js")) == h,
            f"{key}번 구간의 비교 음원이 변경됐어요. 다시 생성하세요.",
        )


def _output_stats(directory, receipt):
    name_group = performance(receipt).title()
    files = [
        directory / (name_group + ".zip"),
        directory / name_group / "group.json",
        directory / "receipt.json",
    ]
    files.extend(directory / name_group / name for name in receipt["files"])
    result = {}
    for path in files:
        _require(
            path.resolve() == path
            and path.is_relative_to(directory)
            and path.is_file(),
            "출력 파일을 확인하세요.",
        )
        st = path.stat()
        result[str(path.relative_to(directory))] = [
            st.st_dev,
            st.st_ino,
            st.st_size,
            st.st_mtime_ns,
            st.st_ctime_ns,
        ]
    return result


def _resume(root, view, snap):
    # Resume only a release published for this exact approval snapshot. This
    # is a cache lookup, not another full-song WAV/ZIP verification.
    history = _inside(root, "history", "releases")
    if not history.exists() or not view["complete"]:
        return
    for evidence in sorted(
        history.iterdir(), key=lambda p: p.lstat().st_mtime_ns, reverse=True
    ):
        if not re.fullmatch("[a-f0-9]{32}", evidence.name):
            continue
        try:
            meta = json.loads(_inside(root, evidence, "release.json").read_text())
            if (
                meta["review"] != view["review"]
                or meta["snapshot"] != hashlib.sha256(_encoded(snap)).hexdigest()
            ):
                continue
            dest = Path(meta["destination"])
            if (
                not dest.is_absolute()
                or dest.name != "BakTune-" + evidence.name
                or dest.resolve() != dest
            ):
                continue
            receipt = json.loads(_read(_inside(dest, "receipt.json"), meta["receipt"]))
            if _output_stats(dest, receipt) != meta["files"]:
                continue
            player, timing = _metadata(root, evidence / "listen", meta)
            view["delivery"] = {
                **view,
                "player": player,
                "timing": timing,
                "release": evidence.name,
                "export": str(dest),
                "verified": receipt["map_verified"],
            }
            return
        except (OSError, KeyError, ValueError, TypeError, IndexError):
            # A disconnected output drive must not prevent opening a review.
            continue


def _export(req, root, view, plan, snap, state, checks):
    from delivery import ArchiveAudit, build, sha
    from final_player import final_player

    job = req.get("job")
    _require(
        view["complete"],
        f"아직 확인할 구간이 있어요 · {view['pending']}. 원본 위치도 확인하세요.",
    )
    review = view["review"]
    tracks = {t["id"]: t for t in state["tracks"]}
    _require(
        [t["track"] for t in plan["sources"]] == state["microphones"],
        "트랙 순서가 달라졌어요.",
    )
    # Use current verified links in a new plan. Never rewrite historic edit maps.
    for t in plan["sources"] + plan["parts"]:
        source = tracks[t["track"]]
        _require(
            source["sha256"] == t["sha256"] and source["status"] == "ok",
            f"원본이 변경됐어요 · {source['name']}",
        )
    output = Path(req.get("output") or view["directory"])
    _require(
        output.is_absolute() and not output.is_symlink() and output.is_dir(),
        "저장할 폴더를 선택해 주세요.",
    )
    output = output.resolve()
    _require(
        not output.is_relative_to(root) or output == root / "exports",
        "프로젝트 내 exports 폴더를 사용하세요.",
    )
    _space(output, view["estimatedBytes"])
    studio = _inside(root, "versions", review, "studio")
    _validated_layers(root, studio, checks)
    history = _inside(root, "history", "releases")
    history.mkdir(parents=True, exist_ok=True)
    # The staging and destination directories have the same depth. Relative
    # paths in group.json remain valid after atomic publication, even externally.
    release = uuid4().hex
    dest = output / ("BakTune-" + release)
    evidence = _inside(root, "history", "releases", release)
    stage = output / (".baktune-" + release)
    projects.cancel_point(job)
    try:
        with tempfile.TemporaryDirectory(dir=history, prefix=".audit-") as temp:
            work = Path(temp)
            plan["studio"] = relative_path(studio, work)
            for t in plan["sources"] + plan["parts"]:
                t["file"] = relative_path(tracks[t["track"]]["path"], work)
            _write(work / "plan.json", plan)
            _write(work / "snapshot.json", snap)
            receipt = build(work / "plan.json", work / "snapshot.json", stage)
            projects.cancel_point(job)
            audit = ArchiveAudit(receipt["zip_sha256"], receipt["files"].copy())
            final_player(work / "plan.json", stage, work / "listen", audit)
            final_checks = _hashes(root, work / "listen", len(plan["sections"]))
            final_player_data, timing = _metadata(root, work / "listen", final_checks)
            _write(
                work / "release.json",
                {
                    "review": review,
                    "destination": str(dest),
                    "snapshot": sha(work / "snapshot.json"),
                    "receipt": sha(stage / "receipt.json"),
                    "files": _output_stats(stage, receipt),
                    **final_checks,
                },
            )
            with projects.lock(root):
                current = projects.open_project(root, job=job)
                _require(
                    current["ready"] and current["revision"] == state["revision"],
                    "렌더 도중 원본이나 프로젝트가 변경됐어요.",
                )
                _require(projects.version(root, review) == checks, "버전이 변경됐어요.")
                _require(
                    _ready(root, plan, view["player"], review) == snap,
                    "선택이 바뀌었어요. 다시 내보내 주세요.",
                )
                _validated_layers(root, studio, checks)
                projects.cancel_point(job)
                _require(
                    not dest.exists() and not dest.is_symlink(),
                    "이미 존재하는 결과물이에요.",
                )
                work.rename(evidence)
                try:
                    stage.rename(dest)
                except OSError:
                    evidence.rename(work)
                    raise
        return {
            **view,
            "player": final_player_data,
            "timing": timing,
            "release": release,
            "export": str(dest),
            "verified": receipt["map_verified"],
        }
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def dispatch(req):
    action = req["action"]
    projects.cancel_point(req.get("job"))
    root = Path(req["project"]).resolve(strict=True)
    with projects.lock(root):
        state = projects.open_project(
            root,
            job=req.get("job"),
            quick=action in {"song_data", "song_save", "song_prepare"},
        )
        if action == "song_prepare":
            review, state = _prepare(req, root, state)
        else:
            review = _identifier(req.get("review") or state["current"])
        checks = projects.version(root, review)
        _require(
            checks["review"] == review
            and checks["engine"] in (ENGINE, "performance-2", "pcm24-group-1"),
            "이 보정안의 엔진 버전을 확인하세요.",
        )
        folder = _inside(root, "versions", review)
        plan = json.loads(_read(_inside(folder, "plan.json"), checks["sha256"]))
        studio = folder / "studio"
        player, timing = _metadata(root, studio, checks)
        _require(
            player["storage"] == plan["project"] == f"baktune:{state['id']}:{review}"
            and performance(player)
            == performance(plan)
            == performance(state)
            == checks.get("kind", "drums"),
            "잘못된 프로젝트 버전이에요.",
        )
        snap = _ready(root, plan, player, review)
        if action in ("song_save", "song_export"):
            _require(
                req.get("review") == review
                and _int(req["revision"]) == snap["revision"],
                "다른 창에서 선택을 바꿨어요. 다시 열어 주세요.",
            )
        if action == "song_save":
            _require(not req.get("release"), "완성본은 읽기 전용입니다.")
            _require(state["ready"], "원본 파일을 다시 연결해 주세요.")
            _save(req, root, review, snap, checks)
        view = _view(state, snap, review, plan, player, timing, checks)
        if (
            action == "song_prepare"
            and req.get("draftToken")
            and not req.get("proposal")
        ):
            try:
                view["draftConsumed"] = projects.consume_draft(root, state, req)
            except (OSError, ValueError):
                # The comparison already exists. Keep the draft and warn the editor.
                view["draftConsumed"] = False
        if action == "song_open":
            _resume(root, view, snap)
        if action == "song_data":
            key = str(_int(req["section"]))
            _require(key in snap["saved"], "Unknown section")
            if req.get("release"):
                evidence = _inside(
                    root, "history", "releases", _identifier(req["release"])
                )
                checks = json.loads(_inside(evidence, "release.json").read_text())
                _require(checks["review"] == review, "다른 버전의 완성본이에요.")
                studio = evidence / "listen"
                player, timing = _metadata(root, studio, checks)
            info, audio = _layer(root, studio, checks, key)
            return {
                **view,
                "info": info,
                "audio": audio,
                "project": player,
                "player": player,
                "timing": timing,
            }
        if action != "song_export":
            _require(
                action in ("song_prepare", "song_save", "song_open"),
                "Unknown song operation",
            )
            return view
    return _export(req, root, view, plan, snap, state, checks)
