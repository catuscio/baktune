"""Read-only retention planning and template drift checks. Never delete files."""

import argparse
import json
import os
from pathlib import Path

from delivery import sha

ROOT = Path(__file__).resolve().parents[1]
SKIP = {".git", ".venv", "__pycache__", ".ruff_cache", ".pytest_cache", ".DS_Store"}


def files(root):
    for folder, dirs, names in os.walk(root, followlinks=False):
        here = Path(folder)
        dirs[:] = sorted(d for d in dirs if d not in SKIP)
        for d in list(dirs):
            if (here / d).is_symlink():
                dirs.remove(d)
                yield here / d
        for name in sorted(names):
            if name not in SKIP:
                yield here / name


def drift(reference, target):
    reference, target = map(Path, (reference, target))
    if not reference.is_dir() or not target.is_dir():
        raise ValueError("Expected directories")

    def snapshot(path):
        result = {}
        for f in files(path):
            if f.is_symlink() or not f.is_file():
                raise ValueError("Check links or special files separately")
            result[str(f.relative_to(path))] = sha(f)
        return result

    a, b = snapshot(reference), snapshot(target)
    return {
        "missing": sorted(a.keys() - b.keys()),
        "changed": sorted(k for k in a.keys() & b.keys() if a[k] != b[k]),
        "extra": sorted(b.keys() - a.keys()),
    }


def retention(root, policy):
    """Only explicitly listed scratch exports can become candidates."""
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Expected a project directory")

    def local(name):
        p = Path(name)
        if p.is_absolute() or ".." in p.parts or not p.parts:
            raise ValueError("Use project-relative paths")
        return root / p

    keeps = [local(name) for name in policy["keep"]]
    if not keeps or not all(p.exists() for p in keeps):
        raise ValueError("Identify existing keepers")
    candidates = {
        local(name): digest for name, digest in policy.get("retired", {}).items()
    }
    if any(not p.is_file() for p in candidates):
        raise ValueError("Missing candidate")
    # Protect raw sources, active exports and dependencies named in known manifests.
    paths = list(files(root))
    protected = set()
    for path in paths:
        if path.is_symlink():
            protected.add(path.resolve())
            continue
        if path.name not in ("group.json", "plan.json") or not path.is_file():
            continue
        data = json.loads(path.read_text())
        refs = [v for pair in data.get("pairs", []) for v in pair]
        refs.extend(
            row["file"] for field in ("sources", "parts") for row in data.get(field, [])
        )
        if "studio" in data:
            refs.append(data["studio"])
        protected.update((path.parent / v).resolve() for v in refs)

    def retained(p):
        return any(q == p or q in p.parents for q in keeps) or any(
            q in protected for q in [p, *p.parents]
        )

    hashes = {}
    for p in paths:
        if (
            p.is_file()
            and not p.is_symlink()
            and retained(p)
            and p.suffix.lower() in (".wav", ".aif", ".aiff", ".zip")
        ):
            hashes.setdefault(sha(p), str(p.relative_to(root)))
    rows = []
    for p in paths:
        reason = "unclassified"
        row = {"path": str(p.relative_to(root)), "action": "keep"}
        if p.is_symlink() or not p.is_file():
            reason = "link_or_special"
        elif any(parent.suffix.lower() == ".logicx" for parent in p.parents):
            reason = "DAW_package"
        elif retained(p):
            reason = "protected"
        elif p in candidates and p.suffix.lower() in (".wav", ".aif", ".aiff", ".zip"):
            h = sha(p)
            if h != candidates[p]:
                reason = "digest_changed"
            elif p.stat().st_nlink > 1:
                reason = "linked_media"
            else:
                row.update(action="review", sha256=h, bytes=p.stat().st_size)
                reason = "explicit_retired_export"
                if h in hashes:
                    reason = "duplicate_of_keeper"
                    row["keeper"] = hashes[h]
        row["reason"] = reason
        rows.append(row)
    return rows


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    compare = commands.add_parser("compare")
    compare.add_argument("target", type=Path)
    compare.add_argument("--reference", type=Path, default=ROOT / "assets/player")
    compare.add_argument(
        "--strict", action="store_true", help="Treat target-only files as drift"
    )
    plan = commands.add_parser("plan")
    plan.add_argument("root", type=Path)
    plan.add_argument("policy", type=Path)
    args = cli.parse_args()
    if args.action == "compare":
        result = drift(args.reference, args.target)
        print(json.dumps(result, indent=2))
        raise SystemExit(
            int(
                bool(
                    result["missing"]
                    or result["changed"]
                    or (args.strict and result["extra"])
                )
            )
        )
    print(
        json.dumps(
            retention(args.root, json.loads(args.policy.read_text())),
            indent=2,
            ensure_ascii=False,
        )
    )
