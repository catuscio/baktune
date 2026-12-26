"""Count editable markers and their correct voice-slots in the six-mic kit."""

import argparse
import json
from collections import Counter

from kit_transfer import run, simulate, voice_of


def evaluate(split, soft):
    rates = (24000, 44100, 48000)
    if soft:
        seed = 403051 if split == "dev" else 903051
        stride = 938
    else:
        seed = 45310 if split == "dev" else 95310
        stride = 1
        rates *= 2
    totals = Counter()
    for i, rate in enumerate(rates):
        channels, labels, width = simulate(rate, seed + stride * i, soft=soft)
        matched = set()
        for row in run(rate, channels):
            if row["editable"] != "1":
                continue
            t = int(row["sample"])
            slot = t // width
            voice = voice_of(row["source"])
            expected = labels[slot].get(voice)
            if expected is None:
                totals["absent"] += 1
            elif abs(t - expected) > round(rate * 0.005):
                totals["outside"] += 1
            elif (slot, voice) in matched:
                totals["duplicate"] += 1
            else:
                matched.add((slot, voice))
        totals["correct"] += len(matched)
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            {key: evaluate(args.split, key == "soft") for key in ("standard", "soft")}
        )
    )
