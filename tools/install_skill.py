"""Install client guidance or, for the manual CLI, one self-contained skill."""

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("baktune", "baktune-bass", "baktune-drums", "baktune-guitar")


def _guidance(dest):
    # Setup already maintains the audio runtime behind the scoped MCP server.
    for name in (
        "SKILL.md",
        "agents/openai.yaml",
        "assets/brand/symbol-black.svg",
        "assets/brand/app-dark.png",
        "references/session.md",
        "references/listening.md",
        "references/controls.md",
        "references/controls.ko.md",
    ):
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    return dest


def _materialize(name, dest):
    entry = ROOT if name == "baktune" else ROOT / "skills" / name
    for file in (
        "pyproject.toml",
        "uv.lock",
        ".python-version",
        "README.md",
        "README.ko.md",
        "requirements.txt",
    ):
        shutil.copy2(ROOT / file, dest / file)
    for folder in ("scripts", "assets", "references", "docs"):
        shutil.copytree(
            ROOT / folder,
            dest / folder,
            ignore=shutil.ignore_patterns(
                "__pycache__", "*.pyc", "*.wav", "data.js", ".DS_Store"
            ),
        )
    text = (entry / "SKILL.md").read_text(encoding="utf8")
    (dest / "SKILL.md").write_text(text.replace("](../../", "]("), encoding="utf8")
    shutil.copytree(entry / "agents", dest / "agents")
    (dest / "tools").mkdir()
    shutil.copy2(ROOT / "tools/check_player.js", dest / "tools/check_player.js")
    return dest


def install(name, location, *, managed=False):
    if name not in NAMES or (managed and name != "baktune"):
        raise ValueError("Unknown instrument skill")
    dest = location.expanduser().resolve() / name
    if ROOT in dest.parents:
        raise ValueError("Select a location outside this checkout")
    dest.mkdir(parents=True, exist_ok=False)
    try:
        return _guidance(dest) if managed else _materialize(name, dest)
    except BaseException:
        # Never leave an incomplete skill that later looks like a user override.
        shutil.rmtree(dest)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "name",
        choices=NAMES,
    )
    parser.add_argument(
        "--location", type=Path, default=Path.home() / ".agents" / "skills"
    )
    args = parser.parse_args()
    print(install(args.name, args.location))
