"""Build a single-file synthetic listening fixture for hosted-client trials."""

import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from demo import make_demo


def build(target: Path, locale="ko"):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "portable-synthetic-v1"
        plan = make_demo(root, locale)
        studio = root / "studio"
        html = (studio / "index.html").read_text()
        sections = []
        for n in plan["sections"]:
            js = (studio / f"{int(n):02}" / "data.js").read_text()
            metadata, audio = js.removeprefix("const info=").split(",audio=", 1)
            sections.append([json.loads(metadata), json.loads(audio)])
        embedded = json.dumps(
            sections, ensure_ascii=True, separators=(",", ":")
        ).replace("<", r"\u003c")
        replace = {
            'script.src = pad(n) + "/data.js";': "const [info,audio]="
            + embedded
            + "[n-1];",
            "document.head.append(script);": "queueMicrotask(script.onload);",
            "<head>": """<head><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'">""",
        }
        for before, after in replace.items():
            if html.count(before) != 1:
                raise ValueError(
                    "Unexpected template, review the portable fixture builder."
                )
            html = html.replace(before, after)
        with target.open("x", encoding="utf-8") as output:
            output.write(html)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--locale", choices=["en", "ko"], default="ko")
    args = cli.parse_args()
    build(args.output, args.locale)
    print(args.output, args.output.stat().st_size)
