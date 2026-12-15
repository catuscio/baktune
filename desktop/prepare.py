"""Build only trusted synthetic player assets, never user recordings."""

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "scripts"))
from demo import make_demo  # noqa: E402


def prepare():
    dest = ROOT / "dist" / "demo"
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for lang in ("ko", "en"):
            demo = Path(tmp) / lang / "paper-v1"
            plan = make_demo(demo, lang)
            studio = demo / "studio"
            html = (studio / "index.html").read_text()
            html = html.replace(
                "<head>", "<head><script>window.bakHost=parent.bakHost;</script>", 1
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
