"""Build a local, dependency-free review shell. Never inline session audio."""

import html
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import TypedDict

ROOT = Path(__file__).resolve().parent


class _StudioOptions(TypedDict, total=False):
    mode: str
    locale: str
    roles: dict[str, str]
    pairs: list[dict[str, str]]
    lanes: list[dict[str, str | bool]]
    synthetic: bool


class StudioProject(_StudioOptions):
    """Metadata shared by the microphone, stem and demo builders."""

    song: str
    bpm: float
    beats: int
    storage: str
    titles: dict[str, str]
    ranges: list[str]
    hashes: dict[str, dict[str, str]]


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf8")


def encode(obj: object) -> str:
    return json.dumps(
        obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).replace("<", r"\u003c")


def render(
    project: Mapping[str, object], timing: Mapping[str, object] | None = None
) -> str:
    project = {"mode": "review", "locale": "en", **project}
    bpm = project["bpm"]
    if (
        not project["ranges"]
        or not isinstance(bpm, int | float)
        or isinstance(bpm, bool)
        or not bpm > 0
        or project["beats"] != 4
    ):
        raise ValueError("Expected nonempty ranges, fixed BPM and 4/4")
    locale = project["locale"]
    if (
        project["mode"] not in ("review", "final")
        or not isinstance(locale, str)
        or locale not in ("en", "ko")
    ):
        raise ValueError("Unknown mode or locale")
    translations = json.loads(read("ko.json")) if locale == "ko" else {}

    def localize(m: re.Match[str]) -> str:
        key = m[1]
        return html.escape(locale if key == "locale" else translations.get(key, key))

    signals = {"rows": [], "cuts": [], "demo": [], **(timing or {})}
    waves = read("waves.js").replace("/* INTERACTIVE */", read("interact.js"))
    engine = read("engine.js").replace("/* WAVES */", waves)
    config = (
        "const project="
        + encode(project)
        + ",timing="
        + encode(signals)
        + ",localeStrings="
        + encode(translations)
        + ";\n"
    )
    shell = read("studio.html").replace("<!-- SCOPE -->", read("waves.html"))
    shell = re.sub(r"\{\{([^}]+)\}\}", localize, shell)
    css = "\n".join(read(name) for name in ("theme.css", "studio.css", "waves.css"))
    return shell.replace("/* CSS */", css).replace("/* ENGINE */", config + engine)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or args.config.with_name("index.html")
    page = render(**json.loads(args.config.read_text(encoding="utf8")))
    with output.open("x", encoding="utf8") as f:
        f.write(page)
