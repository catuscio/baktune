"""Local JSON-lines transport for the bundled, fixed project operations."""

import contextlib
import json
import os
import sys
import time
from pathlib import Path

from connection import progress, reporting
from desktop_errors import message
from project_link import HOME, exchange, folder, read, running, select_project

RUNTIME = Path(os.environ.get("BAKTUNE_AGENT_RUNTIME", ""))


def _watch_host():
    """Stop this private group if the GUI is killed during a blocking request."""
    if sys.platform != "darwin":
        return
    owner = os.environ.pop("BAKTUNE_HOST_PID", None)
    if owner is None:
        return

    import select
    import signal
    import threading

    parent, group = os.getppid(), os.getpid()
    if owner != str(parent) or parent <= 1 or os.getpgrp() != group:
        raise SystemExit(1)

    def watch():
        try:
            with contextlib.closing(select.kqueue()) as queue:
                event = select.kevent(
                    parent,
                    filter=select.KQ_FILTER_PROC,
                    flags=select.KQ_EV_ADD | select.KQ_EV_ONESHOT,
                    fflags=select.KQ_NOTE_EXIT,
                )
                queue.control([event], 0, 0)
                # Close the race between validating the parent and registering.
                if os.getppid() == parent:
                    queue.control(None, 1)
        except OSError:
            # A restricted host may deny process notifications.
            while os.getppid() == parent:
                time.sleep(1)
        # The group ID belongs to this still-live process, never to the host.
        if os.getpgrp() == group:
            os.killpg(group, signal.SIGKILL)

    threading.Thread(target=watch, name="host-exit", daemon=True).start()


def _connected_song(state, home):
    """Only auto-analyze a ready song from the current recordings folder.

    This fast preflight cannot publish anything. The share transaction still
    verifies the active connection, actual audio hashes and saved revisions.
    """
    from projects import _digest

    if not state.get("ready") or not state.get("tracks"):
        return False
    try:
        scope = folder(home)
        if not scope:
            return False
        sources = Path(state["project"]) / "sources"
        for track in state["tracks"]:
            path = Path(track["path"])
            if path.parent == sources:
                if state.get("folderKey") != _digest(scope):
                    return False
            elif not path.is_relative_to(scope) or ".." in path.parts:
                return False
        return True
    except (OSError, ValueError):
        return False


def execute(req):
    if req["action"] in ("inspect_manifest", "restore_manifest"):
        from projects import recover_manifest

        expected = req["proof"] if req["action"] == "restore_manifest" else None
        return recover_manifest(req["project"], expected)
    if req["action"] == "comparison_draft":
        from projects import comparison_draft

        return comparison_draft(req)
    if req["action"] == "passage":
        from live_review import envelope

        return envelope(req)
    if req["action"] in ("scan", "setup_hint"):
        from session_setup import fingerprint, matching_hint

        if req["action"] == "setup_hint":
            return {"hint": matching_hint(HOME, req["folder"], req["snapshot"])}
        from projects import scan

        scanned = scan(req["folder"])
        snapshot = fingerprint(scanned)
        return {
            **scanned,
            "snapshot": snapshot,
            "hint": matching_hint(HOME, scanned["folder"], snapshot),
        }
    if req["action"] in ("archive_inspect", "archive_create"):
        from legacy_import import study

        write = req["action"] == "archive_create"
        if write and not req.get("fingerprint"):
            raise ValueError("Check the archive first")
        return study(
            req["group"],
            req["folder"],
            req["changes"],
            seconds=req["seconds"],
            estimate_id=req.get("estimateId"),
            locale=req["locale"],
            dest=req["destination"] if write else None,
            expected=req["fingerprint"] if write else None,
        )

    if req["action"] in ("web_local_prompt", "web_local_propose"):
        from web_handoff import handoff

        return handoff(req)
    if req["action"] in (
        "take_analyze",
        "take_prepare",
        "take_list",
        "take_open",
        "take_data",
        "take_save",
        "take_export",
    ):
        from string_sessions import session

        return session(req)

    if req["action"] in ("strings_inspect", "strings_export"):
        from strings_desktop import desktop_strings

        return desktop_strings(req)
    if req["action"] == "share" and not req.get("project"):
        raise ValueError("곡 정보가 바뀌었어요. 최신 작업을 다시 열어 주세요.")
    if req["action"] == "unshare" and not req.get("token"):
        raise ValueError("곡 정보가 바뀌었어요. 최신 작업을 다시 열어 주세요.")
    if req["action"] in ("share", "share_status", "unshare", "inbox", "song_note"):
        result = exchange(req)
        if req["action"] == "unshare" or (
            req["action"] == "share" and not req.get("refresh")
        ):
            progress(HOME, "shared" if req["action"] == "share" else "player", RUNTIME)
        return result
    if req["action"] not in {
        "cache_location",
        "create",
        "open",
        "relink",
        "storage",
        "clean",
        "cancel",
        "analyze",
        "song_prepare",
        "song_open",
        "song_data",
        "song_save",
        "song_export",
    }:
        raise ValueError("Unknown desktop action")
    from projects import dispatch

    previous = None
    if req["action"] in (
        "open",
        "create",
        "song_open",
        "song_save",
        "song_prepare",
        "relink",
    ):
        previous = read(HOME / "DesktopLink/shared.json").get("data", {}).get("token")
    with running(req), reporting(HOME, RUNTIME, req["action"]):
        result = dispatch(req)
    select_project(result, previous)
    if req["action"] in {"create", "open", "relink"}:
        result["connected"] = _connected_song(result, HOME)
    return result


if __name__ == "__main__":
    # The CLI and existing handoff tools still use bare JSON lines.
    diagnostics = sys.argv[1:] == ["--ipc-v1", "--diagnostics"]
    framed = diagnostics or sys.argv[1:] == ["--ipc-v1"]
    if framed:
        _watch_host()
        print('{"ready":1}', flush=True)
    for line in sys.stdin:
        started = time.monotonic_ns()
        sequence = None
        action = None
        success = False
        locale = None
        try:
            with contextlib.redirect_stdout(sys.stderr):
                req = json.loads(line)
                if framed:
                    sequence, req = req
                action = req.get("action")
                locale = req.get("locale")
                result = execute(req)
                encoded = json.dumps(result, allow_nan=False, separators=(",", ":"))
                success = not (isinstance(result, dict) and "error" in result)
        except Exception as exc:
            encoded = json.dumps({"error": message(exc, locale) or type(exc).__name__})
        if framed:
            encoded = f"[{json.dumps(sequence)},{encoded}]"
        print(encoded, flush=True)
        if diagnostics:
            with contextlib.suppress(ImportError):
                from engine_diagnostics import record

                record(action, success, time.monotonic_ns() - started)
