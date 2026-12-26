"""Independent public genre probes. See pulse_divisions.md for sampling and credit."""

import argparse
import hashlib
import tempfile
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from pulse_next import tally

from tempo_estimate import estimate
from track_index import TrackIndex

LOOPS = {
    101122: 93,
    104109: 140,
    108540: 120,
    11116: 120,
    112810: 85,
    119561: 130,
    123900: 140,
    136983: 109,
    137031: 113,
    144863: 100,
    146688: 110,
    151006: 95,
    151539: 200,
    151815: 120,
    152670: 124,
    154911: 105,
    157406: 113,
    15833: 111,
    160372: 93,
    165855: 110,
    166069: 80,
    174452: 110,
    176321: 110,
    179200: 95,
    179564: 109,
    180657: 140,
    198494: 70,
    200864: 92,
    202784: 110,
    203099: 90,
    204746: 120,
    206123: 100,
    214514: 112,
    216809: 87,
    23042: 80,
    240971: 120,
    244338: 118,
    252624: 110,
    25766: 90,
    261318: 120,
}


def samples(archive, annotations, *, opening=False, later=False):
    with ZipFile(archive) as z:
        if annotations:
            members = [m for m in z.filelist if m.filename.endswith(".wav")]
            if later and len(members) > 24:
                members = members[24:]
            members = members[:24]
            expected = (
                "8120c10ed021cec4b9c509a2e7a21dccba510f80f0550b71562e5791d3e4013d"
            )
            if later:
                expected = (
                    "4edb8167ba84f1dd69f1baffc4ba494cd19e0a676d3f1ca43ea414f54c2ec53a"
                )
        else:
            members = [
                m
                for m in z.filelist
                if m.filename.startswith("audio/wav/")
                and m.filename.endswith(".wav")
                and Path(m.filename).name.split("_")[0] in {str(i) for i in LOOPS}
            ]
            expected = (
                "2b9890d622e1784fb32438228f8b3889768d3a20d001a9331045cce11b786a36"
            )
        manifest = "".join(f"{m.filename} {m.CRC:08x}\n" for m in members)
        if hashlib.sha256(manifest.encode()).hexdigest() != expected:
            raise ValueError("Unexpected public ZIP order or audio selection")
        for member in members:
            name = Path(member.filename).stem
            if annotations:
                intervals = np.diff(
                    [int(s) for s in annotations.read(name + ".txt").split()]
                )
                if opening:
                    beats = np.array(
                        [int(s) for s in annotations.read(name + ".txt").split()]
                    )
                    intervals = np.diff(beats[beats <= 30000])
                    if len(intervals) < 5:
                        continue
                target = 60000 / np.median(intervals)
            else:
                target = LOOPS[int(name.split("_")[0])]
            yield target, z.read(member)


def probe(clips, legacy):
    with (
        tempfile.TemporaryDirectory() as tmp,
        patch("tempo_estimate.runtime.beats", return_value=None),
    ):
        for role in ("mix", "rhythm"):
            folder = Path(tmp).resolve() / role
            folder.mkdir()
            c = Counter()
            for target, raw in clips:
                (folder / (role + ".wav")).write_bytes(raw)
                out = estimate(TrackIndex(folder))
                if legacy:
                    tally(c, target, out.candidates)
                    c["first"] += int(
                        bool(out.candidates)
                        and abs(out.candidates[0] / target - 1) <= 0.03
                    )
                else:
                    from pulse_divisions import assess, energy_first

                    assess(
                        c,
                        target,
                        out.candidates,
                        energy_first(folder / (role + ".wav"), out.candidates),
                    )
                c["cues"] += bool(out.downbeat)
            print(role, dict(c))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("salsa", type=Path)
    parser.add_argument("beats", type=Path)
    parser.add_argument("loops", type=Path)
    parser.add_argument("--later", type=Path, help="Salsa ZIP with members 25–48")
    parser.add_argument(
        "--legacy",
        action="store_true",
        help="Skip exploratory reordering on Preview 12",
    )
    args = parser.parse_args()
    with ZipFile(args.beats) as a:
        for i, archive in enumerate((args.salsa, args.later)):
            if not archive:
                continue
            for opening in (False, True):
                print("Salsa", i, "opening" if opening else "whole")
                probe(
                    list(samples(archive, a, opening=opening, later=bool(i))),
                    args.legacy,
                )
    print("Freesound")
    probe(list(samples(args.loops, None)), args.legacy)
