"""Verify the two-app preview and its tracked sources. Never start a bundled executable."""

import hashlib
import plistlib
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
ZIP = "BakTune-preview-arm64.zip"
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
    ".p12",
    ".p8",
    ".key",
    ".pem",
    ".onnx",
    ".npy",
    ".npz",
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
            and (
                name == "BakTune/"
                or (
                    len(parts) >= 2
                    and parts[1] in {"BakTune.app", "BakTune Connect.app"}
                )
            )
            and not {"..", ".", ""}.intersection(parts)
            and "\\" not in name
            and name.casefold() not in seen
            and not stat.S_ISLNK(entry.external_attr >> 16),
            "Unexpected preview path",
        )
        seen.add(name.casefold())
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
        for suffix, exe, identity in [
            ("", "BakTune", "com.catuscio.baktune"),
            (" Connect", "Connect", "com.catuscio.baktune.connect"),
        ]:
            app = root / f"BakTune{suffix}.app"
            contents = app / "Contents"
            info = plistlib.loads((contents / "Info.plist").read_bytes())
            require(
                info["CFBundleIdentifier"] == identity
                and info["CFBundleExecutable"] == exe,
                "Wrong preview application",
            )
            if not suffix:
                require(info.get("BakTuneSourceCommit") == sha, "Stale preview")
            output("lipo", contents / "MacOS" / exe, "-verify_arch", "arm64")
            output("codesign", "--verify", "--deep", "--strict", app)
            require(
                "Signature=adhoc" in output("codesign", "-dv", app),
                "Expected ad hoc preview",
            )
            require(
                (contents / "Resources/AppIcon.icns").read_bytes()
                == (ROOT / "assets/brand/app-light.icns").read_bytes(),
                "Wrong app icon",
            )
        helper = root / "BakTune Connect.app/Contents/Resources"
        output("lipo", helper / "uv", "-verify_arch", "arm64")
        source = helper / "source"
        paths = set(
            output(
                "git",
                "ls-files",
                "-z",
                "--",
                ".python-version",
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
        for name in ["scripts", "assets"]:
            output(
                "diff",
                "-qr",
                root / "BakTune.app/Contents/Resources" / name,
                source / name,
            )
    print(f"PASS {ZIP} {digest} · ad hoc preview only · {sha}")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
