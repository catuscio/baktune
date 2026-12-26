"""Verify the plugin preview and its tracked sources. Never start a bundled executable."""

import hashlib
import plistlib
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

if __package__:
    from .embedded_runtime import verify_runtime
    from .pack_policy import contains_pack, is_stdlib
else:
    from embedded_runtime import verify_runtime
    from pack_policy import contains_pack, is_stdlib

ROOT = Path(__file__).resolve().parents[2]
ZIP = "BakTune-preview-arm64.zip"
# UI files are embedded in the Tauri binary. Check all other files against Git.
APP_FILES = {
    "Info.plist",
    "MacOS/BakTune",
    "MacOS/BakTuneUpdate",
    "Resources/setup.sh",
    "Resources/THIRD-PARTY-NOTICES.txt",
    "Resources/AppIcon.icns",
    "Resources/runtime/bin/python3",
    "Resources/runtime/lib/libpython3.12.dylib",
    "_CodeSignature/CodeResources",
}
DENIED = {
    ".wav",
    ".wave",
    ".aif",
    ".aiff",
    ".caf",
    ".mp3",
    ".m4a",
    ".flac",
    ".ogg",
    ".opus",
    ".mp4",
    ".mov",
    ".zip",
    ".whl",
    ".p12",
    ".p8",
    ".key",
    ".pem",
    ".npy",
    ".npz",
    ".sqlite",
    ".sqlite3",
    ".jsonl",
    ".log",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_entries(package):
    seen = set()
    for entry in package.infolist():
        name = entry.filename
        parts = name.rstrip("/").split("/")
        require(
            parts[0] == "BakTune"
            and (name == "BakTune/" or (len(parts) >= 2 and parts[1] == "BakTune.app"))
            and not {"..", ".", ""}.intersection(parts)
            and "\\" not in name
            and name.casefold() not in seen
            and not stat.S_ISLNK(entry.external_attr >> 16),
            "Unexpected preview path",
        )
        seen.add(name.casefold())
        require(not contains_pack(name), "Unexpected optional analysis pack")
        if not entry.is_dir():
            base = "BakTune/BakTune.app/Contents/"
            require(
                name.startswith(base)
                and (
                    name[len(base) :] in APP_FILES
                    or name.startswith(
                        (base + "Resources/source/", base + "Resources/runtime/")
                    )
                ),
                "Unexpected file outside the tracked source tree",
            )
        if is_stdlib(package, entry):
            continue
        # The pinned wheel tree includes one public CA bundle.
        site = "BakTune/BakTune.app/Contents/Resources/runtime/lib/python3.12/site-packages/"
        if name == site + "certifi/cacert.pem":
            continue
        require(
            not any(
                part.lower().startswith((".env", "._"))
                or part.lower().endswith((".logicx", ".baktune"))
                or part.lower()
                in {"group.json", "snapshot.json", "data.js", ".git", ".venv"}
                or Path(part).suffix.lower() in DENIED
                for part in parts
            ),
            "Unexpected media, project or private file",
        )
    require(package.testzip() is None, "Invalid ZIP data")


def output(*args):
    return subprocess.check_output(args, cwd=ROOT, stderr=subprocess.STDOUT, text=True)


def verify(folder):
    archive = folder.resolve() / ZIP

    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    require(
        (folder / "SHA256SUMS").read_text() == f"{digest}  {ZIP}\n",
        "Unexpected SHA256SUMS",
    )
    sha = output("git", "rev-parse", "HEAD").strip()
    with ZipFile(archive) as package:
        check_entries(package)
    with tempfile.TemporaryDirectory() as temp:
        output("ditto", "-x", "-k", archive, temp)
        root = Path(temp) / "BakTune"
        app = root / "BakTune.app"
        exe = "BakTune"
        identity = "com.catuscio.baktune"
        contents = app / "Contents"
        require(
            all((contents / path).is_file() for path in APP_FILES),
            "Missing app resource",
        )
        require(
            (contents / "Resources/setup.sh").read_bytes()
            == (ROOT / "tools/mac/setup.sh").read_bytes(),
            "Packaged setup script differs from source",
        )
        info = plistlib.loads((contents / "Info.plist").read_bytes())
        require(
            info["CFBundleIdentifier"] == identity
            and info["CFBundleExecutable"] == exe
            and info["CFBundleVersion"] == "13"
            and info["BakTunePreview"] is True,
            "Wrong preview application",
        )
        require(info.get("BakTuneSourceCommit") == sha, "Stale preview")
        output("lipo", contents / "MacOS" / exe, "-verify_arch", "arm64")
        output("codesign", "--verify", "--deep", "--strict", app)
        require(
            "Signature=adhoc" in output("codesign", "-dv", app),
            "Expected ad hoc preview",
        )
        require(
            (contents / "Resources/AppIcon.icns").read_bytes()
            == (ROOT / "assets/brand/yuja.icns").read_bytes(),
            "Wrong app icon",
        )
        helper = root / "BakTune.app/Contents/Resources"
        verify_runtime(helper / "runtime")
        output(".venv/bin/python", "-EsB", "tools/mac/notices.py", "--check", helper)
        output("lipo", helper / "runtime/bin/python3", "-verify_arch", "arm64")
        source = helper / "source"
        paths = set(
            output(
                "git",
                "ls-files",
                "-z",
                "--",
                ".python-version",
                "LICENSE",
                "README.md",
                "README.ko.md",
                "SKILL.md",
                "pyproject.toml",
                "requirements.txt",
                "uv.lock",
                "scripts",
                "assets",
                "references",
                "docs",
                "agents",
                "skills",
                "tools",
                ":(exclude)assets/brand/yuja.icns",
            ).split("\0")[:-1]
        )
        files = {
            str(item.relative_to(source))
            for item in source.rglob("*")
            if item.is_file()
        }
        require(files == paths, "Missing or untracked source files")
        for rel in files:
            require(
                (source / rel).read_bytes() == (ROOT / rel).read_bytes(),
                "Packaged source mismatch",
            )
    print(f"PASS {ZIP} {digest} · ad hoc preview only · {sha}")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
