"""Disposable 16-channel baseline for the existing Python engine on macOS."""

import json
import resource
import sys
import tempfile
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from analyze import analyze
from demo import make_demo
from prepare import prepare


def run(root):
    make_demo(root / "seed")
    inputs = sorted((root / "seed/raw").glob("*.wav"))
    tracks = {}
    sources = []
    for i, role in enumerate(
        ["kick", "snare", "bottom", "hat"] + ["tom"] * 6 + ["oh"] * 6
    ):
        name = f"Mic{i + 1:02}.wav"
        with (
            wave.open(str(inputs[i % 4])) as src,
            wave.open(str(root / name), "wb") as out,
        ):
            out.setparams(src.getparams())
            block = src.readframes(48000 * 4)
            for _ in range(75):
                out.writeframesraw(block)
        tracks.setdefault(role, []).append(name)
        sources.append({"name": name, "file": name})
    config = root / "input.json"
    config.write_text(json.dumps({"bpm": 120, "downbeat_sec": 0, "tracks": tracks}))
    print("WAV bytes", sum(p.stat().st_size for p in root.glob("*.wav")))
    for i in range(2):
        start = time.monotonic()
        analyze(config, root / f"analysis{i}")
        print(
            "analysis",
            i + 1,
            round(time.monotonic() - start, 3),
            "peak RSS",
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        )
    start = time.monotonic()
    for i in range(10):
        edits = [[64000, -48 * (i + 1), 1200, "half"], [78000, 0, 1200, "half"]]
        config.write_text(
            json.dumps(
                {
                    "aligned": True,
                    "song": "Bench",
                    "project": f"trial{i}",
                    "bpm": 120,
                    "sources": sources,
                    "matrix": [[1 / 16]] * 16,
                    "sections": {
                        "1": {
                            "start": 0,
                            "end": 96000,
                            "versions": {"A": [], "B": edits},
                        }
                    },
                }
            )
        )
        prepare(config, root / f"preview{i}", synthetic=True)
    print(
        "ten edits",
        round(time.monotonic() - start, 3),
        "seconds",
        "bytes",
        sum(p.stat().st_size for p in root.glob("preview*/**/*") if p.is_file()),
        "peak RSS",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp))
