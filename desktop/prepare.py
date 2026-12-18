"""Build only trusted synthetic player assets, never user recordings."""

import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT.parent / "scripts"), str(ROOT.parent / "assets/player")]
from build import assemble, encode, translations_for  # noqa: E402
from demo import make_demo  # noqa: E402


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
    labels = {}
    with tempfile.TemporaryDirectory() as tmp:
        for lang in ("ko", "en"):
            demo = Path(tmp) / lang / "paper-v1"
            plan = make_demo(demo, lang)
            if lang == "ko":
                score(demo, dest)
            studio = demo / "studio"
            labels[lang] = {}
            manifest = {}
            for section in plan["sections"]:
                part = f"{int(section):02}"
                src = studio / part / "data.js"
                info = json.loads(
                    src.read_text().removeprefix("const info=").split(",audio=", 1)[0]
                )
                labels[lang][section] = {
                    "title": info["title"],
                    "description": info["desc"],
                    "loop": info["loopWindow"]["label"],
                }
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

        # Reuse the verified demo timing and storage identity. Each locale
        # shares this audio, with its own built-in section names and loop label.
        html = (Path(tmp) / "ko/paper-v1/studio/index.html").read_text()
        payload = html.split("const project=", 1)[1]
        project, end = json.JSONDecoder().raw_decode(payload)
        timing, _ = json.JSONDecoder().raw_decode(
            payload[end:].removeprefix(",timing=")
        )

    # One stable document per instrument, so changing language keeps the audio graph.
    display = (ROOT / "player-display.js").read_text()
    for instrument in ("drums", "guitar", "bass", "example"):
        example = instrument == "example"
        strings = {lang: translations_for(instrument, lang) for lang in ("en", "ko")}
        config = (
            f"window.bakHost=parent.{'bakHost' if example else 'songHost'};\n"
            f"const project={encode(project) if example else 'window.bakHost.player'},"
            f"timing={encode(timing) if example else 'window.bakHost.timing'};\n"
            f"const languages={encode(strings)},"
            f"exampleLabels={encode(labels if example else {})};\n"
        )
        (dest / f"{instrument}.html").write_text(assemble(config + display + "\n"))


if __name__ == "__main__":
    prepare()
