"""Build a local, dependency-free review shell. Never inline session audio."""

import html
import json
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TypedDict

ROOT = Path(__file__).resolve().parent


class _StudioOptions(TypedDict, total=False):
    mode: str
    instrument: str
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


def translations_for(instrument: object, locale: str) -> dict[str, str]:
    translations: dict[str, str] = json.loads(read("ko.json")) if locale == "ko" else {}

    if instrument == "guitar":
        translations.update(
            {
                "Hits": "피킹 분석" if locale == "ko" else "Picks",
                "Zoom to hit": "피킹 확대" if locale == "ko" else "Zoom to pick",
                "No hit markers in this view. Click the waveform to seek.": "이 범위에는 피킹 표식이 없어."
                if locale == "ko"
                else "No pick markers in this view.",
                "Times follow the song grid. Negative offsets are early. Hat and ride markers can include cymbal bleed.": "음수는 눈금보다 앞선 시각이야. 한 번의 스트로크에 여러 표식이 잡힐 수 있어."
                if locale == "ko"
                else "Negative offsets are early. One strum may trigger multiple markers.",
                "Drums": "기타" if locale == "ko" else "Guitar",
                "Drums only": "기타만" if locale == "ko" else "Guitar only",
                "Full kit": "전체" if locale == "ko" else "Full guitar",
                "Drum and backing waveforms": "기타와 반주 파형"
                if locale == "ko"
                else "Guitar and backing waveforms",
                "Pick (est.)": "피킹 추정" if locale == "ko" else "Pick (est.)",
            }
        )

    if instrument == "bass":
        translations.update(
            {
                "Hits": "발음 분석" if locale == "ko" else "Attacks",
                "Zoom to hit": "발음 확대" if locale == "ko" else "Zoom to attack",
                "Drums": "베이스" if locale == "ko" else "Bass",
                "Drums only": "베이스만" if locale == "ko" else "Bass only",
                "Full kit": "전체" if locale == "ko" else "Full bass",
                "Drum and backing waveforms": "베이스와 반주 파형"
                if locale == "ko"
                else "Bass and backing waveforms",
                "Times follow the song grid. Negative offsets are early. Hat and ride markers can include cymbal bleed.": "음수는 눈금보다 빠른 발음이야. 음 종료 표식은 추정값이야."
                if locale == "ko"
                else "Negative offsets are early. Release markers are estimates.",
                "Attack": "발음" if locale == "ko" else "Attack",
            }
        )
    return translations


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
    translations = translations_for(project.get("instrument"), locale)

    def localize(m: re.Match[str]) -> str:
        key = m[1]
        return html.escape(locale if key == "locale" else translations.get(key, key))

    signals = {"rows": [], "cuts": [], "demo": [], **(timing or {})}
    config = (
        "const project="
        + encode(project)
        + ",timing="
        + encode(signals)
        + ",localeStrings="
        + encode(translations)
        + ";\n"
    )
    return assemble(config, localize)


def assemble(
    config: str, localize: Callable[[re.Match[str]], str] | None = None
) -> str:
    """Compile the trusted player. Desktop binds template labels at runtime."""
    waves = (
        read("waves.js")
        .replace("/* PEAKS */", read("peaks.js"))
        .replace("/* PERFORMANCE */", read("performance.js"))
        .replace("/* INTERACTIVE */", read("interact.js"))
    )
    engine = read("engine.js").replace("/* WAVES */", waves)
    shell = read("studio.html").replace("<!-- SCOPE -->", read("waves.html"))
    if localize:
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
