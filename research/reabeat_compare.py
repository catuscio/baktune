"""Paired 22.05 kHz mono comparison. All audio stays on the local machine."""

import argparse
import io
import json
import tempfile
from collections import defaultdict
from pathlib import Path

from reabeat import RATE, markers, mono
from strings_styles import bass, guitar

from analyze import events
from evaluate_onsets import metrics, synthetic
from performance_analysis import _measure
from studio import audio_io


def takes(root, tmp):
    data = json.loads(synthetic(tmp).read_text())
    for case in data["tracks"]:
        if case["kind"] == "snare":
            yield "snare", (tmp / case["wav"]).read_bytes(), 100, case["onsets"]
    if root:
        for fn in (bass, guitar):
            for _, voice, bpm, wav, _, truth in fn(root):
                yield voice, wav, bpm, truth


def run(lua_source, root, tmp):
    results = defaultdict(list)
    path = tmp / "matched.wav"
    for voice, wav, bpm, truth in takes(root, tmp):
        x, rate = audio_io.read(io.BytesIO(wav), always_2d=True)
        assert x.shape[1] == 1
        audio_io.write(path, mono(x[:, 0], rate), RATE, subtype="PCM_24")
        samples, sr = audio_io.read(path, always_2d=True)
        observed = markers(lua_source, samples[:, 0], sr)
        predictions = {
            "lua-onset": sorted(t for t, _, active in observed if active),
            "lua-cut": sorted(t for _, t, active in observed if active),
            "lua-all": sorted(t for t, _, _ in observed),
        }
        if voice == "snare":
            predictions["normal"] = [t for t, _ in events(path, voice)]
            native = tmp / "native.wav"
            native.write_bytes(wav)
            predictions["native"] = [t for t, _ in events(native, voice)]
        else:
            for style in ("finger",) if voice == "bass" else ("strum", "picked"):
                for key, source, hz in (
                    (style, path, sr),
                    (style + "-native", io.BytesIO(wav), rate),
                ):
                    points, _, _ = _measure(source, bpm, None, voice, style)
                    predictions[key] = [p / hz for p in points]
        for key, found in predictions.items():
            results[voice, key].append((truth, found))
    print("voice method takes labels predictions f1@2 f1@5 f1@10 f1@30 p@5 r@5")
    for key, rows in sorted(results.items()):
        five = metrics(rows, 5)
        print(
            *key,
            len(rows),
            sum(len(t) for t, _ in rows),
            sum(len(y) for _, y in rows),
            *(
                round(m, 5)
                for m in [
                    *(metrics(rows, k)["f1"] for k in (2, 5, 10, 30)),
                    five["precision"],
                    five["recall"],
                ]
            ),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lua_source", type=Path)
    parser.add_argument("--idmt", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        run(args.lua_source, args.idmt, Path(directory))
