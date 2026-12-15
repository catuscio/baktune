"""Build only trusted synthetic player assets, never user recordings."""

import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "scripts"))
from demo import make_demo  # noqa: E402
from studio import render  # noqa: E402


def score(demo, dest):
    """Draw the bundled kick and snare transients, one thumbnail per range."""
    from studio import audio_io

    mix = sum(abs(audio_io.read(f)[0]) for f in sorted((demo / "raw").glob("*.wav")))
    for i, chunk in enumerate(np.array_split(mix, 2), 1):
        peaks = np.array([frame.max() for frame in np.array_split(chunk, 160)])
        heights = 1 + 34 * np.sqrt(peaks / peaks.max())
        strokes = " ".join(
            f"M{3 * x + 1} {38 - h:.1f}v{2 * h:.1f}" for x, h in enumerate(heights)
        )
        (dest / f"score-{i}.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 76" preserveAspectRatio="none">'
            f'<path stroke="#a1caff" stroke-width="2" d="{strokes}"/></svg>'
        )


def prepare():
    dest = ROOT / "dist" / "demo"
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for lang in ("ko", "en"):
            demo = Path(tmp) / lang / "paper-v1"
            plan = make_demo(demo, lang)
            if lang == "ko":
                score(demo, dest)
            studio = demo / "studio"
            html = (studio / "index.html").read_text()
            html = html.replace(
                "<head>",
                "<head><script>document.documentElement.dataset.theme=parent.document.documentElement.dataset.theme;window.bakHost=parent.bakHost;</script>",
                1,
            )
            # The audio payload is shared across locales. Localize its demo loop label.
            if lang == "en":
                html = html.replace(
                    'spec.label + " · "',
                    '(spec.label === "타격" ? "Focus" : spec.label) + " · "',
                )
            (dest / f"{lang}.html").write_text(html)
            head, body = html.split("const project=", 1)
            _, engine = body.split(",localeStrings=", 1)
            live = (
                head.replace("parent.bakHost", "parent.songHost")
                + "const project=window.bakHost.player,timing=window.bakHost.timing,localeStrings="
                + engine
            )
            (dest / f"live-{lang}.html").write_text(live)
            for instrument in ("guitar", "bass"):
                template = render(
                    {
                        "instrument": instrument,
                        "bpm": 120,
                        "beats": 4,
                        "locale": lang,
                        "ranges": ["1"],
                    }
                )
                intro, rest = template.split("const project=", 1)
                tail = rest.split(",localeStrings=", 1)[1]
                shell = (
                    intro.replace(
                        "<head>",
                        "<head><script>document.documentElement.dataset.theme=parent.document.documentElement.dataset.theme;window.bakHost=parent.songHost;</script>",
                        1,
                    )
                    + "const project=window.bakHost.player,timing=window.bakHost.timing,localeStrings="
                    + tail
                )
                (dest / f"{instrument}-{lang}.html").write_text(shell)
            manifest = {}
            for section in plan["sections"]:
                part = f"{int(section):02}"
                src = studio / part / "data.js"
                info = json.loads(
                    src.read_text().removeprefix("const info=").split(",audio=", 1)[0]
                )
                manifest[section] = {
                    t["key"]: [t["sha256"], info["dryHashes"][t["key"]]]
                    for t in info["tracks"]
                    if t["version"]
                }
                if lang == "ko":
                    shutil.copytree(studio / part, dest / part)
            ref = ROOT.parent / "scripts/paper_v1.json"
            if "--record" in sys.argv and lang == "ko":
                with ref.open("x") as f:
                    f.write(json.dumps(manifest, indent=2) + "\n")
            if json.loads(ref.read_text()) != manifest:
                raise ValueError(
                    "Demo audio changed. Version the example before shipping."
                )


if __name__ == "__main__":
    prepare()
