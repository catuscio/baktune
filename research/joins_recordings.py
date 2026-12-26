"""Use public annotations to place fixed test movements, independent of detection.

Supply the same local AG-PT-set, MDB Drums and FiloBass folders as the
instrument probes. No export or listening decision. No downloads.
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from bass_next import recorded
from joins_transfer import run
from precise_guitar import TEST, sample

from core.audio import working_divisor
from group_edits import sections
from studio import audio_io


def sources(ag, mdb, filo):
    for pid, _, name, _, digest, truth in sample(ag):
        if pid in TEST:
            path = ag / "stems" / name
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError("Unexpected AG-PT-set audio")
            yield "guitar", path, truth
    tracks = sorted(mdb.glob("*_Drum.wav"))
    if len(tracks) != 23:
        raise ValueError("Expected 23 MDB Drums stems")
    for path in tracks:
        annotations = mdb / (path.stem.removesuffix("_Drum") + "_subclass.txt")
        times = sorted(
            float(line.split()[0]) for line in annotations.read_text().splitlines()
        )
        yield "drums", path, times
    names = ("Fried-Bananas", "I-ll-Remember-April", "Montmartre", "Namely-You", "Soon")
    for _, path, truth in recorded(None, filo, names):
        yield "bass", path, truth


def cases(ag, mdb, filo):
    # Exclude ambiguous dense passages and the first and last half second.
    # Select at most eight equally spaced eligible indices per recording.
    for inst, path, truth in sources(ag, mdb, filo):
        with audio_io.reader(path) as stream:
            rate = stream.samplerate
            half = rate // 2
            marks = np.unique(np.rint(np.array(truth) * rate).astype(int))
            gap = np.diff(marks) >= 0.080 * rate
            keep = (marks >= half) & (marks + rate - half <= len(stream))
            eligible = marks[keep & np.r_[True, gap] & np.r_[gap, True]]
            indices = np.linspace(
                0, len(eligible) - 1, min(8, len(eligible)), dtype=int
            )
            shifts = (-6, 6, -11, 11, -15, 15, -19, 19)
            for idx, shift in zip(indices, shifts, strict=False):
                start = int(eligible[idx]) - half
                stream.seek(start)
                audio = stream.read(rate, dtype="float32", always_2d=True)
                audio /= working_divisor(audio)
                times = marks[(marks >= start) & (marks < start + rate)] - start
                # 240 BPM defines a one-second test region, independent of
                # the song's meter. The movement uses an exact source frame.
                row = {"first": 1, "last": 1, "beat": 3, "sample": half, "ms": shift}
                edits = sections([row], 240, rate, rate, "en")["1"]["versions"]["B"]
                yield inst, rate, times, audio, edits


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("ag", "mdb", "filo"):
        cli.add_argument(name, type=Path)
    args = cli.parse_args()
    print(json.dumps(run("recordings", cases(args.ag, args.mdb, args.filo)), indent=2))
