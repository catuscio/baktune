"""Multi-section drum reviews. The native client receives JSON, never project scripts."""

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
from delivery import build, sha
from final_player import final_player
from prepare import prepare

ENGINE = "pcm24-group-1"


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


def _int(value):
    _require(type(value) is int, "Expected integer")
    return value


def _number(value):
    _require(
        type(value) in (int, float) and math.isfinite(value), "Expected finite number"
    )
    return value


def _variant(option, row, first, start, end, bpm, rate):
    if "edits" in option:
        edits = option["edits"]
        _require(
            isinstance(edits, list) and 2 <= len(edits) <= 512,
            "Supply a closed edit map",
        )
        for entry in edits:
            _require(
                isinstance(entry, list)
                and len(entry) == 4
                and all(type(n) is int for n in entry[:3])
                and abs(entry[1]) < end - start,
                "Invalid sample map or source range",
            )
        _require(edits[-1][1] == 0 and any(e[1] for e in edits), "Return to zero delay")
    else:
        ms = _number(option["ms"])
        _require(abs(ms) < (end - start) * 1000 / rate, "이동량이 구간 길이를 넘어요.")
        delay = round(ms * rate / 1000)
        _require(delay, "최소 한 샘플 이상 이동해 주세요.")
        if "at" in option or "at" in row:
            at = _number(option.get("at", row.get("at")))
        else:
            bar = _int(option.get("bar", row.get("bar", first)))
            beat = _number(option.get("beat", row.get("beat", 1)))
            _require(1 <= beat < 5, "4/4박자의 1~4박을 선택하세요.")
            at = ((bar - first) * 4 + beat - 1) * 60 / bpm
        target = round(((first - 1) * 240 / bpm + at) * rate) - start
        _require(
            at >= 0 and target < end - start, "선택한 구간 안에서 타격을 지정하세요."
        )
        # Keep the complete attack and both of its shifted positions between fades.
        margin = round(rate * 0.065) + abs(delay)
        fade = round(rate * 0.025)
        left = target - margin - fade
        right = target + margin
        _require(
            left >= max(0, delay) and right + fade <= end - start + min(0, delay),
            "이동할 타격 앞뒤에 여유가 필요해요. 구간을 한 마디 늘려 주세요.",
        )
        edits = [[left, delay, fade, "linear_sum"], [right, 0, fade, "linear_sum"]]
    delta = [f"{e[1] * 1000 / rate:+.2f}" for e in edits if e[1]]
    label = ", ".join(dict.fromkeys(delta)) + " ms"
    return edits, (str(option.get("label", ""))[:48] + " " + label).strip()


def _sections(items, bpm, rate, frames, locale):
    _require(
        isinstance(items, list) and 1 <= len(items) <= 100,
        "한 번에 1~100개 구간을 지정하세요.",
    )
    sections: dict[str, dict] = {}
    unit = rate * 240 / bpm
    for ix, row in enumerate(items, 1):
        first, last = _int(row["first"]), _int(row["last"])
        _require(
            1 <= first <= last and (last - first + 1) * unit <= 20 * rate,
            "구간을 20초 이하로 나눠 주세요.",
        )
        base, end = round((first - 1) * unit), round(last * unit)
        _require(end <= frames, f"{last}마디가 녹음 길이를 넘어요.")
        variants = row.get("variants")
        if variants is None:
            ms = _number(row["ms"])
            _require(
                abs(ms) < (end - base) * 1000 / rate, "이동량이 구간 길이를 넘어요."
            )
            variants = [
                {"ms": ms, "label": "지정한 만큼" if locale == "ko" else "Full move"},
                {"ms": ms / 2, "label": "절반만" if locale == "ko" else "Half move"},
            ]
            if round(ms * rate / 2000) in (0, round(ms * rate / 1000)):
                variants.pop()
        _require(
            isinstance(variants, list) and 1 <= len(variants) <= 8,
            "각 구간에 1~8개 보정안을 지정하세요.",
        )
        # A first-beat edit can borrow the preceding bar for playback. Never
        # reinterpret explicit section-local sample maps relative to padding.
        lead = max(
            0.2,
            max(
                (0.091 + 2 * abs(_number(opt.get("ms", 0))) / 1000 for opt in variants),
                default=0,
            ),
        )
        pad = (
            first > 1
            and not any("edits" in opt for opt in variants)
            and any(
                (
                    opt.get("at", row.get("at", 1)) < lead
                    if "at" in opt or "at" in row
                    else opt.get("bar", row.get("bar", first)) == first
                    and opt.get("beat", row.get("beat", 1)) < 1 + lead * bpm / 60
                )
                for opt in variants
            )
        )
        start = round((first - 2) * unit) if pad else base
        _require(
            end - start <= 20 * rate,
            "앞 마디를 포함해 20초 이하가 되도록 구간을 줄여 주세요.",
        )
        take = max(start, base - round(rate * lead)) if pad else base
        if sections:
            previous = sections[str(ix - 1)]
            _require(
                previous["end"] <= base, "시작 순서대로 겹치지 않는 구간을 지정하세요."
            )
            previous["take"][1] = min(previous["end"], take)
        versions = {"A": []}
        labels = {"A": "원본" if locale == "ko" else "Original"}
        for num, opt in enumerate(variants, 1):
            key = chr(65 + num)
            edits, label = _variant(opt, row, first, start, end, bpm, rate)
            _require(edits not in versions.values(), "동일한 보정안이 있어요.")
            versions[key] = edits
            labels[key] = label
        sections[str(ix)] = {
            "start": start,
            "end": end,
            "take": [take, end],
            "bars": [first, last],
            "title": str(row.get("title", ""))[:100],
            "versions": versions,
            "labels": labels,
        }
    for row in sections.values():
        left, right = row["take"]
        for edits in row["versions"].values():
            _require(
                all(
                    left <= row["start"] + e[0] and row["start"] + e[0] + e[2] <= right
                    for e in edits
                ),
                "편집 경계가 겹쳐요. 인접 구간을 하나로 합쳐 주세요.",
            )
    return sections


def _config(state, req):
    tracks = {t["id"]: t for t in state["tracks"]}
    mics = state["microphones"]
    _require(
        2 <= len(mics) <= 32 and len(set(mics)) == len(mics),
        "동시에 녹음한 드럼 마이크 2~32개를 선택해 주세요.",
    )
    sources = []
    for i, key in enumerate(mics, 1):
        track = tracks[key]
        _require(
            track["eligible"], f"{track['name']} · 모노 PCM24 WAV로 다시 내보내 주세요."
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
        if key not in mics and (
            track["role"] in ("rhythm", "lead", "bass", "vocal")
            or key == state["reference"]
        ):
            parts.append(
                {
                    "file": track["path"],
                    "label": track["name"],
                    "track": key,
                    "role": "vocal" if track["role"] == "vocal" else "part",
                    "sha256": track["sha256"],
                }
            )
    first = tracks[mics[0]]
    locale = req.get("locale", "ko")
    bpm = _number(state["bpm"])
    _require(0 < bpm < 400 and locale in ("ko", "en"), "Check tempo and language")
    sections = _sections(req["sections"], bpm, first["rate"], first["frames"], locale)
    for item in sources + parts:
        track = tracks[item["track"]]
        _require(
            (track["rate"], track["frames"]) == (first["rate"], first["frames"]),
            f"{track['name']} · 같은 샘플레이트와 시작·끝 지점으로 다시 내보내 주세요.",
        )
    return {
        "aligned": True,
        "bpm": bpm,
        "sources": sources,
        "matrix": [[1 / len(mics)]] * len(mics),
        "parts": parts,
        "sections": sections,
        "song": state["name"],
        "locale": locale,
    }


def _hashes(root, studio, sections):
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
    # Parse JSON by offset so delimiters in an instrument label cannot split it.
    body = text.removeprefix("const info=")
    info, end = json.JSONDecoder().raw_decode(body)
    audio = json.loads(body[end:].removeprefix(",audio="))
    return info, audio


def _space(path, size):
    available = shutil.disk_usage(path).free
    _require(
        available >= size,
        f"공간이 {math.ceil((size - available) / 1_000_000)} MB 더 필요해요. 다른 저장 위치를 선택하세요.",
    )


def _prepare(req, root, state):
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
            for section in checks["data"]:
                info, _ = _layer(root, staged / "studio", checks, section)
                proof[section] = {
                    t["key"]: [t["sha256"], info["dryHashes"][t["key"]]]
                    for t in info["tracks"]
                    if t["version"]
                }
            metadata = {
                "proof": proof,
                "kind": "drums",
                "id": key,
                "review": key,
                "engine": ENGINE,
                "sha256": sha(staged / "plan.json"),
                **checks,
            }
            projects.cancel_point(req.get("job"))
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
    return {
        **snap,
        "review": review,
        "versions": state["versions"],
        "project": state["project"],
        "projectRevision": state["revision"],
        "player": player,
        "timing": timing,
        "complete": not pending and state["ready"],
        "pending": sorted(pending),
        "ready": state["ready"],
        "channels": channels,
        "estimatedBytes": math.ceil(channels * (length * 3 + 44) * 2.02) + 262144,
        "directory": str(Path(state["project"]) / "exports"),
        "labels": {k: s["labels"] for k, s in plan["sections"].items()},
    }


def _validated_layers(root, studio, checks):
    for key, h in checks["data"].items():
        _require(
            sha(_inside(root, studio, f"{int(key):02}", "data.js")) == h,
            f"{key}번 구간의 비교 음원이 변경됐어요. 다시 생성하세요.",
        )


def _output_stats(directory, receipt):
    files = [
        directory / "Drums.zip",
        directory / "Drums/group.json",
        directory / "receipt.json",
    ]
    files.extend(directory / "Drums" / name for name in receipt["files"])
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
    job = req.get("job")
    _require(
        view["complete"],
        f"아직 확인할 구간이 있어요 · {view['pending']}. 원본 위치도 확인하세요.",
    )
    review = view["review"]
    tracks = {t["id"]: t for t in state["tracks"]}
    _require(
        [t["track"] for t in plan["sources"]] == state["microphones"],
        "마이크 순서가 달라졌어요.",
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
            plan["studio"] = os.path.relpath(studio, work)
            for t in plan["sources"] + plan["parts"]:
                t["file"] = os.path.relpath(tracks[t["track"]]["path"], work)
            _write(work / "plan.json", plan)
            _write(work / "snapshot.json", snap)
            receipt = build(work / "plan.json", work / "snapshot.json", stage)
            projects.cancel_point(job)
            final_player(work / "plan.json", stage, work / "listen")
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
            checks["review"] == review and checks["engine"] == ENGINE,
            "이 보정안의 엔진 버전을 확인하세요.",
        )
        folder = _inside(root, "versions", review)
        plan = json.loads(_read(_inside(folder, "plan.json"), checks["sha256"]))
        studio = folder / "studio"
        player, timing = _metadata(root, studio, checks)
        _require(
            player["storage"] == plan["project"] == f"baktune:{state['id']}:{review}",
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
