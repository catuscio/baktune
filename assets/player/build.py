"""Build a local, dependency-free review shell. Never inline session audio."""

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(name):
    return (ROOT / name).read_text(encoding="utf8")


def encode(obj):
    return json.dumps(
        obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).replace("<", r"\u003c")


def render(project, timing=None):
    project = {"mode": "review", "locale": "en", **project}
    if not project["ranges"] or not project["bpm"] > 0 or project["beats"] != 4:
        raise ValueError("Expected nonempty ranges, fixed BPM and 4/4")
    if project["mode"] not in ("review", "final") or project["locale"] not in (
        "en",
        "ko",
    ):
        raise ValueError("Unknown mode or locale")
    translations = json.loads(read("ko.json")) if project["locale"] == "ko" else {}

    def localize(m):
        key = m[1]
        return html.escape(
            project["locale"] if key == "locale" else translations.get(key, key)
        )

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
    return shell.replace("/* CSS */", read("studio.css") + read("waves.css")).replace(
        "/* ENGINE */", config + engine
    )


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
