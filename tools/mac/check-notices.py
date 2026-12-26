"""Offline integration check using a built app's read-only runtime directory."""

import subprocess
import sys
import tempfile
from pathlib import Path


def check(app):
    script = Path(__file__).with_name("notices.py")
    command = [sys.executable, "-EsB", script]
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / "runtime").symlink_to(app.resolve() / "Contents/Resources/runtime")
        subprocess.run([*command, root], check=True)
        subprocess.run([*command, "--check", root], check=True)
        path = root / "THIRD-PARTY-NOTICES.txt"
        data = path.read_text()
        for marker in (
            "Python · numpy-",
            "Python · scipy-",
            "CPython 3.12",
            "Optional analysis packs",
            (script.parents[2] / "LICENSE").read_text().strip(),
            (root / "runtime/lib/python3.12/LICENSE.txt").read_text().strip(),
            "OpenSSL",
            "Figtree",
            "npm · react ",
            "Rust · tauri ",
            "Lite Orb · https://github.com/catuscio/lite-orb/tree/",
            "numpy-",
            "scipy-",
            "mcp-",
        ):
            if marker not in data:
                raise ValueError(f"Missing notice: {marker}")
        path.write_text(data.replace("OpenSSL", "modified"))
        result = subprocess.run(
            [*command, "--check", root], check=False, stderr=subprocess.PIPE, text=True
        )
        if not result.returncode or "do not match" not in result.stderr:
            raise ValueError("Expected notice mismatch")
        print("PASS: reproducible offline notices and tamper rejection")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
