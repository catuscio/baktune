"""Local JSON-lines transport for the bundled, fixed project operations."""

import contextlib
import json
import sys

from project_link import exchange, running


def execute(req):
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
    if req["action"] in ("share", "unshare", "inbox"):
        return exchange(req)
    if req["action"] not in {
        "cache_location",
        "scan",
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

    with running(req):
        return dispatch(req)


if __name__ == "__main__":
    for line in sys.stdin:
        try:
            with contextlib.redirect_stdout(sys.stderr):
                result = execute(json.loads(line))
                encoded = json.dumps(result, allow_nan=False, separators=(",", ":"))
        except Exception as exc:
            encoded = json.dumps({"error": str(exc) or type(exc).__name__})
        print(encoded, flush=True)
