"""Compare the second kick with pre-roll, a tempo map and a hard cut."""

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from analyze import analyze
from hit_window import hit_window


def kicks(rate, early_ms):
    x = np.zeros(rate * 2, dtype=np.float32)
    t = np.arange(round(rate * 0.06)) / rate
    pulse = np.exp(-80 * t) * (0.8 * np.cos(2 * np.pi * 80 * t) + 0.15)
    for ms in (-250, early_ms, 420, 1380):
        pos = round((500 + ms) * rate / 1000)
        x[pos : pos + len(t)] = pulse
    return x


def measure(folder, label, bpm, *, lead, rate, mapped=False):
    file = "full.wav" if lead else "cut.wav"
    config = {
        "bpm": bpm,
        "tracks": {"kick": [file]},
        "downbeat_sec": 0 if mapped else lead,
    }
    if mapped:
        config.update(tempoChanges=[f"1:{bpm}:4/4"], downbeatFrame=round(rate * lead))
    spec = folder / "analysis.json"
    spec.write_text(json.dumps(config), encoding="utf-8")
    report = folder / label
    with contextlib.redirect_stdout(io.StringIO()):
        analyze(spec, report)
    data = hit_window(report, 1, 1)
    column = data["columns"].index("seconds")
    return [round(1000 * (float(row[column]) - lead), 1) for row in data["rows"]]


def compare(rate=48000, bpm=72, early_ms=-20):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        audio = kicks(rate, early_ms)
        wavfile.write(folder / "full.wav", rate, audio)
        wavfile.write(folder / "cut.wav", rate, audio[rate // 2 :])
        return {
            "cut": measure(folder, "cut", bpm, lead=0, rate=rate),
            "fixed": measure(folder, "fixed", bpm, lead=0.5, rate=rate),
            "mapped": measure(folder, "mapped", bpm, lead=0.5, rate=rate, mapped=True),
        }


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
