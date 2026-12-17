"""Check an archived PCM24 map against the current quantizer, without rendering files."""

import argparse
import json
from pathlib import Path

import numpy as np

from check_group import check
from core.audio import envelope
from delivery import codes, pcm24_info
from studio import audio_io


def compare(group: Path):
    spec = json.loads(group.read_text())
    if not check(group)["map_match"]:
        raise ValueError("Shared sample map failed. Stop before comparing quantizers.")

    # check_group already requires bit-exact PCM outside the crossfades. Re-read
    # only the two source arms of each fade and apply today's PCM24 rounding.
    changed = peak = channels = 0
    for src, dst in spec["pairs"]:
        source, output = group.parent / src, group.parent / dst
        pcm24_info(source)
        channels += pcm24_info(output).channels
        previous = 0
        with audio_io.reader(source) as x, audio_io.reader(output) as y:
            for row in spec["edits"]:
                frame, delay, length = row[:3]
                curve = row[3] if len(row) == 4 else "linear_sum"
                u, v = envelope(length, curve)
                x.seek(spec["start"] + frame - previous)
                first = x.read(length, always_2d=True)
                x.seek(spec["start"] + frame - delay)
                second = x.read(length, always_2d=True)
                y.seek(frame)
                archived = codes(y.read(length, always_2d=True))
                diff = np.abs(codes(u * first + v * second) - archived)
                changed += int(np.count_nonzero(diff))
                peak = max(peak, int(diff.max()))
                previous = delay
    return {
        "map_match": True,
        "pcm_identical": changed == 0,
        "channels": channels,
        "fades": len(spec["edits"]),
        "changed_fade_samples": changed,
        "peak_difference_lsb": peak,
        "delays_over_50ms": sum(abs(e[1]) * 20 > spec["rate"] for e in spec["edits"]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", type=Path)
    result = compare(parser.parse_args().group)
    print(json.dumps(result, indent=2))
    raise SystemExit(int(not result["pcm_identical"]))
