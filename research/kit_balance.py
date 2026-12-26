"""Additional same-clock drum recordings. Local fixtures only. See kit_balance.md."""

import argparse
import hashlib
import json
import tempfile
from collections import Counter, defaultdict
from importlib import import_module
from pathlib import Path

import numpy as np
from kit_articulations import HATS, library, markers, match, render, schedules
from kit_external import verify

sf = import_module("soundfile")

# File channels from each instrument XML, not the order of the mixer outputs.
# The second kit has no hat mic. Use an overhead to place the cymbals,
# then give the engine only the two genuine close captures.
ROLES = ("kick", "snare", "closed", "pedal", "open", "tom", "crash", "ride", "bell")
BANKS = {
    "aasi": (
        "7250e20769d286a7e1afa69df31f6c8f3290ebaa8fddca312292fae52491d944",
        "kick_r snare_on_center hihat_closed1 hihat_closed3 hihat_open tom_1 crash1 ride ride_bell1",
        (5, 10, 3, 3, 3, 12, 6, 8, 8),
    ),
    "shkit": (
        "98f5fb406f0806f64546144187482ddaa85fa30343c54ce092671490e763e98b",
        "Kick Sn-R HH-CR HH-PED HH-OR Tom-R CR16 Ride Bell",
        (0, 1, 4, 4, 4, 2, 4, 4, 4),
    ),
}


def bank(args):
    if args.kit not in BANKS:
        return library(args)
    digest, stems, channels = BANKS[args.kit]
    verify(args.samples.glob("*.wav"), digest)
    result = {}
    for r, stem, mic in zip(ROLES, stems.split(), channels, strict=True):
        pattern = f"*-{stem}.wav" if args.kit == "aasi" else f"{stem}-*.wav"
        rows = []
        for p in sorted(args.samples.glob(pattern)):
            y, sr = sf.read(p, dtype="float32")
            if sr != 44100 or y.shape[1] != (16 if args.kit == "aasi" else 8):
                raise ValueError("Unexpected channel layout")
            level = abs(y[:, mic])
            lead = int(np.argmax(level >= 0.1 * level.max()))
            rows.append((level.max(), lead, y[:, channels[:3]].T.copy()))
        result[r] = sorted(rows, key=lambda t: t[0])
    return 44100, result


def run(args):
    rate, samples = bank(args)
    roles = ("kick", "snare") if args.kit == "shkit" else ("kick", "snare", "hat")
    if args.isolated:
        # Negative control. Keep each stem only on the mic it belongs to.
        # Retain the performance, velocities, timing and overlapping tails.
        for name, rows in samples.items():
            role = "hat" if name in HATS else name
            for _, _, wave in rows:
                for i, source in enumerate(("kick", "snare", "hat")):
                    if source != role:
                        wave[i].fill(0)
    rng = np.random.default_rng(803341)
    scores = defaultdict(Counter)
    ids = defaultdict(list)
    digest = hashlib.sha256()
    takes = 0
    with tempfile.TemporaryDirectory() as tmp:
        for notes, bpm in schedules(args.midi, args.split):
            x, truth = render(notes, samples, rate, rng)
            x = x[: len(roles)]
            digest.update(x.tobytes() + json.dumps(truth).encode())
            digest.update(str(bpm).encode())
            rows = markers(x, rate, Path(tmp), bpm, takes, roles)
            for r in roles:
                for ms in (5, 20, 50):
                    c = match(
                        truth,
                        rows[r + "1"],
                        rate,
                        ms,
                        ids,
                        (takes, r),
                        wanted=HATS if r == "hat" else {r},
                    )
                    scores[f"{r}_{ms}"].update(c)
                    scores[f"all_{ms}"].update(c)
            takes += 1
    if not takes:
        raise ValueError("No eligible takes")
    if (
        args.against
        and json.loads(args.against.read_text())["sha256"] != digest.hexdigest()
    ):
        raise ValueError("Input mismatch")
    for c in scores.values():
        c["f1"] = 2 * c["tp"] / (2 * c["tp"] + c["fp"] + c["fn"])
    return {
        "kit": args.kit,
        "isolated": args.isolated,
        "split": args.split,
        "takes": takes,
        "sha256": digest.hexdigest(),
        "scores": scores,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kit", required=True, choices=("drs", "mul", "cro", *BANKS))
    p.add_argument("--samples", type=Path, required=True)
    p.add_argument("--midi", type=Path, required=True)
    p.add_argument("--more", type=Path)
    p.add_argument(
        "--split", choices=("validation", "challenge", "later", "fills"), required=True
    )
    p.add_argument("--against", type=Path)
    p.add_argument("--isolated", action="store_true")
    args = p.parse_args()
    if args.kit in ("drs", "mul") and not args.more:
        p.error("Need --more for DRS and Muldjord.")
    print(json.dumps(run(args), indent=2, sort_keys=True))
