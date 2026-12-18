"""Local JSON-lines transport for the bundled, fixed project operations."""

import contextlib
import json
import os
import sys
from pathlib import Path

from connection import progress, reporting
from desktop_errors import message
from project_link import HOME, exchange, read, running, select_project

RUNTIME = Path(os.environ.get("BAKTUNE_AGENT_RUNTIME", ""))


def execute(req):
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
        raise ValueError("곡 정보가 바뀌었어요. 다시 열고 공유하세요.")
    if req["action"] == "unshare" and not req.get("token"):
        raise ValueError("곡 정보가 바뀌었어요. 다시 열고 공유하세요.")
    if req["action"] in ("share", "share_status", "unshare", "inbox", "song_note"):
        result = exchange(req)
        if req["action"] in ("share", "unshare"):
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
    return result


if __name__ == "__main__":
    for line in sys.stdin:
        locale = None
        try:
            with contextlib.redirect_stdout(sys.stderr):
                req = json.loads(line)
                locale = req.get("locale")
                result = execute(req)
                encoded = json.dumps(result, allow_nan=False, separators=(",", ":"))
        except Exception as exc:
            encoded = json.dumps({"error": message(exc, locale) or type(exc).__name__})
        print(encoded, flush=True)
