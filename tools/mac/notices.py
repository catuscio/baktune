"""Collect redistributable notice text locally, without embedding host paths."""

import argparse
import json
import os
import re
import shutil
import subprocess
import tomllib
from collections import defaultdict
from pathlib import Path

DESKTOP = Path(__file__).resolve().parents[2] / "desktop"
CARGO_HOME = Path(os.environ.get("CARGO_HOME", Path.home() / ".cargo"))
NOTICE = re.compile(
    r"^(?:licen[cs]e|copying|notice|copyright|unlicense)(?:[._-]|$)", re.IGNORECASE
)
OBJC = "https://github.com/madsmtm/objc2"


def files(directory):
    return [
        path
        for path in sorted(directory.iterdir())
        if path.is_file() and NOTICE.match(path.name)
    ]


def read(path):
    if path.is_symlink() or path.stat().st_size > 256 * 1024:
        raise ValueError(f"Unexpected notice file: {path.name}")
    return path.read_text(encoding="utf-8-sig").strip()


def rust_dependencies():
    cargo = shutil.which("cargo") or CARGO_HOME / "bin/cargo"
    crates = set()
    for name in ("src-tauri", "updater"):
        tree = subprocess.check_output(
            [
                cargo,
                "tree",
                "--offline",
                "--locked",
                "--target",
                "aarch64-apple-darwin",
                "--edges",
                "normal,no-proc-macro",
                "--prefix",
                "none",
                "--format",
                "{p}",
            ],
            text=True,
            cwd=DESKTOP / name,
        )
        for line in tree.splitlines()[1:]:
            crate, version, *_ = line.split()
            crates.add((crate, version.removeprefix("v")))
    registry = CARGO_HOME / "registry/src"
    result = {}
    for name, version in sorted(crates):
        matches = sorted(registry.glob(f"index.crates.io-*/{name}-{version}"))
        if len(matches) != 1:
            raise ValueError(f"Missing or ambiguous local crate: {name} {version}")
        result[name, version] = matches[0]
    return result


def collect(resources):
    texts = defaultdict(set)
    meta = read(DESKTOP / "node_modules/react/LICENSE")
    packages = json.loads((DESKTOP / "package-lock.json").read_text())["packages"]
    for rel, package in packages.items():
        if not rel or package.get("dev"):
            continue
        folder = DESKTOP / rel
        installed = json.loads((folder / "package.json").read_text())
        if installed["version"] != package["version"]:
            raise ValueError(f"Unexpected npm version: {rel}")
        name = installed["name"]
        label = f"npm · {name} {installed['version']}"
        sources = files(folder)
        if not sources and name in {
            "@astryxdesign/core",
            "@astryxdesign/theme-neutral",
            "@stylexjs/stylex",
        }:
            # These Meta packages include the copyright in source headers.
            copyright_line = "Copyright (c) Meta Platforms, Inc. and affiliates."
            if (
                installed["license"] != "MIT"
                or copyright_line not in meta
                or not any(
                    copyright_line in f.read_text() for f in folder.rglob("*.ts")
                )
            ):
                raise ValueError(f"Review {name} attribution")
            texts[meta].add(label)
        elif not sources:
            raise ValueError(f"Missing notice: {name}")
        for source in sources:
            texts[read(source)].add(label)
    theme = DESKTOP / "node_modules/@astryxdesign/theme-neutral/fonts"
    texts[read(theme / "figtree.LICENSE.txt")].add("Figtree · SIL Open Font License")
    crates = rust_dependencies()
    for (name, version), folder in crates.items():
        package = tomllib.loads((folder / "Cargo.toml").read_text())["package"]
        sources = files(folder)
        label = f"Rust · {name} {version}"
        if not sources and name == "alloc-stdlib":
            # Sibling packages in the same Dropbox workspace.
            (sibling,) = [p for (n, _), p in crates.items() if n == "alloc-no-stdlib"]
            peer = tomllib.loads((sibling / "Cargo.toml").read_text())["package"]
            if (
                package["repository"] == peer["repository"]
                and package["license"] == peer["license"]
            ):
                sources = files(sibling)
        if (
            not sources
            and package.get("repository") == OBJC
            and "MIT" in package["license"].split()
        ):
            # The published crates omit the workspace license. Cite its exact
            # revision, and supply MIT terms without attributing Meta's header.
            rev = json.loads((folder / ".cargo_vcs_info.json").read_text())["git"][
                "sha1"
            ]
            terms = meta[meta.index("Permission is hereby granted") :]
            texts[
                "objc2 · Mads Marquart and contributors\nMIT License\n\n" + terms
            ].add(f"{label} · {OBJC}/blob/{rev}/LICENSE.md")
        elif not sources:
            raise ValueError(f"Missing notice: {name}")
        for source in sources:
            texts[read(source)].add(label)
    stdlib = resources / "runtime/lib/python3.12"
    site = stdlib / "site-packages"
    # The wheel includes the Apache 2.0 text, independent of host OpenSSL.
    (apache,) = site.glob("cryptography-*.dist-info/licenses/LICENSE.APACHE")
    terms = read(apache)
    text, end, _ = terms.partition("END OF TERMS AND CONDITIONS")
    if not end:
        raise ValueError("Missing Apache 2.0 text")
    texts[text + end].add("OpenSSL · https://www.openssl.org/ · Apache-2.0")
    texts[read(stdlib / "LICENSE.txt")].add("CPython 3.12")
    orb = DESKTOP / "src/lite-orb"
    revision = read(orb / "REVISION").strip()
    texts[read(orb / "LICENSE")].add(
        f"Lite Orb · https://github.com/catuscio/lite-orb/tree/{revision}"
    )
    lines = [
        "BakTune · Third-party notices",
        "",
        read(DESKTOP.parent / "LICENSE"),
        "",
        "CPython · runtime/lib/python3.12/LICENSE.txt",
        "Python package notices under runtime/lib/python3.12/site-packages/",
    ]
    for directory in sorted(site.glob("*.dist-info")):
        paths = files(directory) + sorted((directory / "licenses").rglob("*"))
        if not any(p.is_file() for p in paths):
            raise ValueError(f"Missing notices: {directory.name}")
        lines.extend(str(p.relative_to(site)) for p in paths if p.is_file())
        for path in paths:
            if path.is_file():
                texts[read(path)].add(
                    f"Python · {directory.name.removesuffix('.dist-info')}"
                )
    for text, labels in sorted(texts.items(), key=lambda item: min(item[1])):
        lines.extend(["", "=" * 64, *sorted(labels), "", text])
    packs = DESKTOP.parent / "docs" / "Analysis-Packs-NOTICES.txt"
    lines.extend(["", "=" * 64, packs.read_text(encoding="utf-8").rstrip()])
    result = "\n".join(lines) + "\n"
    if any(
        s in result
        for s in (
            "/Users/",
            "/private/tmp/",
            "/private/var/",
            str(Path.home()),
            str(DESKTOP),
        )
    ):
        raise ValueError("Local path in notices")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("resources", type=Path)
    args = parser.parse_args()
    output = args.resources / "THIRD-PARTY-NOTICES.txt"
    data = collect(args.resources).encode()
    if args.check:
        if output.read_bytes() != data:
            raise SystemExit(
                "Packaged dependency notices do not match the build inputs"
            )
    else:
        with output.open("xb") as stream:
            stream.write(data)
