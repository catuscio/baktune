"""Inspect a development host and optionally run isolated synthetic engine checks."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def webview2(roots):
    """Recognize installed Evergreen binaries in normal machine and user locations."""
    return any(
        executable.is_file()
        for root in roots
        if root
        for executable in (Path(root) / "Microsoft/EdgeWebView/Application").glob(
            "*/msedgewebview2.exe"
        )
    )


def check():
    result = {
        "os": platform.system(),
        "architecture": platform.machine(),
        "python": platform.python_version(),
        "tools": {
            name: bool(shutil.which(name)) for name in ("cargo", "npm", "uv", "git")
        },
    }
    if sys.platform == "win32":
        result["webview2TypicalPath"] = webview2(
            os.getenv(key)
            for key in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA")
        )
    return result


def smoke():
    """Run only deterministic tests with an isolated home, no accounts or real songs."""
    with tempfile.TemporaryDirectory() as temp:
        home = Path(temp).resolve()
        env = {
            **os.environ,
            "HOME": str(home),
            "USERPROFILE": str(home),
            "CFFIXED_USER_HOME": str(home),
            "APPDATA": str(home / "Roaming"),
            "LOCALAPPDATA": str(home / "Local"),
        }
        subprocess.run(
            [
                sys.executable,
                "-EsB",
                "-X",
                "utf8",
                "-m",
                "unittest",
                "test_platform_io",
                "test_song_review.SongReview.test_unclamped_moves_roundtrip",
                "test_strings_export.IsolatedTests.test_mixed_precision_linked_guitar",
                "test_strings_export.IsolatedTests.test_float_bass_desktop",
            ],
            cwd=ROOT / "scripts",
            env=env,
            check=True,
            timeout=180,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--smoke", action="store_true", help="Run synthetic engine checks"
    )
    args = parser.parse_args()
    result = check()
    print(json.dumps(result, indent=2), flush=True)
    if args.smoke:
        smoke()
    if sys.platform == "win32" and not result["webview2TypicalPath"]:
        print(
            "Confirm the WebView2 runtime manually. It was not found in the usual locations."
        )


if __name__ == "__main__":
    main()
