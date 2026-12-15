"""Disposable 16-channel baseline for the existing Python engine on macOS."""

import argparse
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


def project_run(root, tracks, edits):
    from projects import dispatch

    folder = str(root)
    project = root / "Test.baktune"
    names = {name: role for role, files in tracks.items() for name in files}

    def call(action, **kw):
        start = time.monotonic()
        result = dispatch({"action": action, "project": str(project), **kw})
        print(action, round(time.monotonic() - start, 4), result.get("cached", ""))
        return result

    files = call("scan", folder=folder)["tracks"]
    roles = {t["id"]: names[t["name"]] for t in files if t["name"] in names}
    assert len(roles) == 16
    state = call(
        "create",
        folder=folder,
        bpm=120,
        roles={t["id"]: roles.get(t["id"], "skip") for t in files},
        microphones=list(roles),
    )
    assert not call("analyze")["cached"]
    assert call("analyze")["cached"]

    def size():
        return sum(p.stat().st_size for p in project.rglob("*") if p.is_file())

    initial = size()
    start = time.monotonic()
    revision = state["revision"]
    for i in range(edits):
        view = call(
            "song_prepare",
            revision=revision,
            sections=[
                {
                    "first": 1,
                    "last": 1,
                    "bar": 1,
                    "beat": 4,
                    "ms": -(i + 1) * min(1, 25 / edits),
                }
            ],
        )
        revision = view["projectRevision"]
        if (i + 1) % 10 == 0:
            print(
                "edits",
                i + 1,
                "peak RSS",
                resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            )
    print(
        edits,
        "desktop edits",
        round(time.monotonic() - start, 3),
        "s",
        size() - initial,
        "bytes",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "peak RSS",
    )


def run(root, args):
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
    if args.projects:
        project_run(root, tracks, args.edits)
        return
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
    parser = argparse.ArgumentParser()
    parser.add_argument("--projects", action="store_true")
    parser.add_argument("--edits", type=int, default=10)
    args = parser.parse_args()
    if not 1 <= args.edits <= 200:
        parser.error("Choose 1 to 200 edits")
    with tempfile.TemporaryDirectory() as tmp:
        if args.projects:
            import os

            os.environ["HOME"] = tmp
        run(Path(tmp).resolve(), args)
