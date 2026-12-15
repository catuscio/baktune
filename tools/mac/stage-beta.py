"""Validate an Apple-notarized local build. Only --draft writes to GitHub."""

import argparse
import hashlib
import json
import os
import plistlib
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
REPO = "catuscio/baktune"
ZIP = "BakTune-arm64.zip"


def output(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def validate(folder, temp, sha, version, team):
    archive = temp / ZIP
    shutil.copyfile(folder / ZIP, archive)
    checksum = hashlib.sha256(archive.read_bytes()).hexdigest() + "  " + ZIP + "\n"
    require((folder / "SHA256SUMS").read_text() == checksum, "Unexpected checksum")
    (temp / "SHA256SUMS").write_text(checksum)
    require(
        json.loads((folder / "submission.json").read_bytes())["status"] == "Accepted",
        "No accepted notarization",
    )
    with ZipFile(archive) as package:
        seen = set()
        for item in package.infolist():
            name = item.filename
            require(
                name not in seen
                and re.fullmatch(
                    r"BakTune/(?:\._BakTune(?: Connect)?\.app|BakTune(?: Connect)?\.app/.*)?",
                    name,
                ),
                "Unexpected ZIP entry",
            )
            seen.add(name)
            require(
                ".." not in Path(name).parts
                and not stat.S_ISLNK(item.external_attr >> 16),
                "Unsafe ZIP path",
            )
            require(
                Path(name).suffix.lower()
                not in {
                    ".wav",
                    ".aif",
                    ".aiff",
                    ".mp3",
                    ".flac",
                    ".m4a",
                    ".env",
                    ".onnx",
                    ".zip",
                },
                "Unexpected media or archive",
            )
    output("ditto", "-x", "-k", archive, temp)
    bundle = temp / "BakTune"
    for suffix, exe, identifier in [
        ("", "BakTune", "com.catuscio.baktune"),
        (" Connect", "Connect", "com.catuscio.baktune.connect"),
    ]:
        app = bundle / f"BakTune{suffix}.app"
        info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
        require(
            info["CFBundleIdentifier"] == identifier
            and info["CFBundleShortVersionString"] == version
            and info["CFBundleExecutable"] == exe,
            "Wrong application or version",
        )
        if not suffix:
            require(
                info.get("BakTuneSourceCommit") == sha, "Missing or stale commit stamp"
            )
        output("lipo", app / "Contents/MacOS" / exe, "-verify_arch", "arm64")
        output(
            "codesign",
            "--verify",
            "--deep",
            "--strict",
            "-R",
            f'anchor apple generic and certificate leaf[subject.OU] = "{team}" and certificate leaf[field.1.2.840.113635.100.6.1.13] exists',
            app,
        )
        output("xcrun", "stapler", "validate", app)
        output("spctl", "--assess", "--type", "execute", app)
    source = bundle / "BakTune Connect.app/Contents/Resources/source"
    for path in source.rglob("*"):
        if path.is_file():
            rel = path.relative_to(source)
            require(
                path.read_bytes()
                == subprocess.check_output(["git", "show", f"{sha}:{rel}"], cwd=ROOT),
                "Source differs from commit",
            )
    for name in ["scripts", "assets"]:
        output(
            "diff",
            "-qr",
            bundle / "BakTune.app/Contents/Resources" / name,
            source / name,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("tag")
    parser.add_argument(
        "--draft",
        action="store_true",
        help="Create a prerelease draft only after validating the remote tag",
    )
    args = parser.parse_args()
    match = re.fullmatch(r"v(\d+\.\d+\.\d+)-beta\.[1-9]\d*", args.tag)
    if not match:
        parser.error("Expected vX.Y.Z-beta.N")
    require(
        (args.folder / ZIP).is_file(),
        "Missing notarized archive. Preview builds cannot be staged.",
    )
    require(
        output("git", "remote", "get-url", "origin").removesuffix(".git")
        in (f"https://github.com/{REPO}", f"git@github.com:{REPO}"),
        "Unexpected origin",
    )
    require(
        output("git", "branch", "--show-current") == "main"
        and not output("git", "status", "--porcelain"),
        "Require clean main",
    )
    sha = output("git", "rev-parse", "HEAD")
    require(sha == output("git", "rev-parse", "origin/main"), "Synchronize main first")
    team = os.environ.get("BAKTUNE_TEAM_ID", "")
    require(
        re.fullmatch("[A-Z0-9]{10}", team), "Set the expected public BAKTUNE_TEAM_ID"
    )
    with tempfile.TemporaryDirectory() as work:
        temp = Path(work)
        validate(args.folder, temp, sha, match[1], team)
        if not args.draft:
            print(f"Local checks passed for {sha}. No remote checks or uploads.")
            return
        ref = f"refs/tags/{args.tag}"
        refs = {
            name: oid
            for oid, name in (
                line.split()
                for line in output(
                    "git", "ls-remote", "origin", "refs/heads/main", ref, ref + "^{}"
                ).splitlines()
            )
        }
        require(
            refs.get("refs/heads/main") == refs.get(ref + "^{}", refs.get(ref)) == sha,
            "Remote main and existing tag must match the verified commit",
        )
        print(
            output(
                "gh",
                "release",
                "create",
                args.tag,
                "--repo",
                f"github.com/{REPO}",
                "--draft",
                "--prerelease",
                "--verify-tag",
                "--title",
                f"BakTune {args.tag}",
                "--notes",
                f"Apple Silicon Mac beta · {sha}",
                temp / ZIP,
                temp / "SHA256SUMS",
            )
        )


if __name__ == "__main__":
    main()
