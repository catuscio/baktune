"""Decision-only groove probes. No audio rendering or model downloads."""

import argparse
import io
from collections import Counter
from pathlib import Path

import numpy as np
from groove_transfer import schedules
from strings_transfer import tracks

from core import groove
from core.quantize import plan
from evaluate_onsets import pair
from performance_analysis import _measure
from studio import audio_io
from tempo_estimate import Estimate


def patterns():
    # The older source only reads sub. Encode the location there for the
    # original experiment. The candidate must honor the real beat column.
    legacy = not hasattr(groove, "groupings")
    print("pattern error_ms reference by_beat moves ninth_shift_ms")
    for offsets in ((12, 12, 12, 12), (0, 20, 0, 20), (15, -15, 15, -15)):
        refs = [24000 * i for i in range(1, 17)]
        for error in (0, 30):
            for reference in (False, True):
                for by_beat in (False, True):
                    rows = []
                    for i, t in enumerate(refs):
                        offset = offsets[i % 4] + (error if i == 8 else 0)
                        beat = i % 4 + 1
                        rows.append(
                            {
                                "sample": t + offset * 48,
                                "source": "snare",
                                **({"beat": beat} if by_beat else {}),
                                "sub": (beat, "1") if by_beat and legacy else "1",
                                "vs_grid_ms": offset,
                                "editable": 1,
                                "flags": "",
                            }
                        )
                    shifts = [
                        s
                        for _, _, s in plan(
                            rows, refs if reference else [], 48000, 432000
                        )
                    ]
                    if by_beat:
                        moved = [i for i, shift in enumerate(shifts) if shift]
                        if moved != ([8] if error else []) or (
                            error and not -2 * error * 48 < shifts[8] < 0
                        ):
                            raise AssertionError((offsets, error, reference, shifts))
                    print(
                        offsets,
                        error,
                        reference,
                        by_beat,
                        sum(s != 0 for s in shifts),
                        shifts[8] / 48,
                    )
    for status in ("agree", "half_double", "different"):
        estimate = Estimate((120,), evidence={"status": status})
        print(status, estimate.summary()["status"], estimate.bpm)


def midi(path):
    # Compare leave-one-out prediction on identical events, including sparse groups.
    residuals = {"sub": [], "beat": [], "count_fallback": []}
    vetoes = 0
    count = 0
    for _, bpm, notes in schedules(path):
        count += 1
        step = 15 / bpm
        coarse, fine, offsets, bars = [], [], [], []
        for time, role, _ in notes:
            slot = round(time / step)
            coarse.append((role, slot % 4))
            fine.append((role, slot % 16))
            bars.append(slot // 16 + 1)
            offsets.append(1000 * (time - slot * step))
        broad = groove.pockets(coarse, offsets)
        exact = groove.pockets(fine, offsets)
        counts = Counter(fine)
        fallback = [
            v if counts[key] >= 4 else b
            for key, v, b in zip(fine, exact, broad, strict=True)
        ]
        modes = {"sub": broad, "beat": exact, "count_fallback": fallback}
        if hasattr(groove, "groupings"):
            rows = [
                {"source": role, "beat": slot // 4 + 1, "sub": slot % 4}
                for role, slot in fine
            ]
            modes["planner"], uncertain = groove.tendencies(
                groove.groupings(rows), offsets, bars=bars, grid_only=True
            )
            vetoes += sum(uncertain)
        for name, bias in modes.items():
            residuals.setdefault(name, []).extend(np.abs(np.subtract(offsets, bias)))
    print("mode takes notes mean_abs_ms median_abs_ms")
    for mode, values in residuals.items():
        print(mode, count, len(values), np.mean(values), np.median(values))
    if "planner" in residuals:
        print("planner uncertain", vetoes)


def bass(root):
    errors = []
    for label, _, bpm, wav, truth in tracks(root, None):
        if label != "bass":
            continue
        rate = audio_io.info(io.BytesIO(wav)).samplerate
        points, _, _ = _measure(io.BytesIO(wav), bpm, None, "bass", "finger")
        errors.extend(pair(truth, [t / rate for t in points], 30))
    print(
        "bass matched, signed ms p10/p50/p90",
        len(errors),
        np.percentile(errors, [10, 50, 90]),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--midi", type=Path)
    parser.add_argument("--idmt", type=Path)
    args = parser.parse_args()
    patterns()
    if args.midi:
        midi(args.midi)
    if args.idmt:
        bass(args.idmt)
