"""Audit local IDMT labels and compare streaming style presets. No model or downloads."""

import argparse
import bz2
import hashlib
import io
import struct
import zipfile
import zlib
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

from evaluate_onsets import metrics
from performance_analysis import _measure
from studio import audio_io

PREFIX = "IDMT-SMT-GUITAR_V2/dataset4/Ibanez 2820/slow/rock_blues/"
STYLE = {"FS": "finger", "MU": "finger", "SP": "slap", "ST": "slap", "PK": "picked"}


def members(root):
    # The local copy has a ZIP central-directory tail and two byte ranges.
    ranges = [
        (1312201875, (root / "guitar.part").read_bytes()),
        (1315948183, (root / "validation/holdout.part").read_bytes()),
    ]
    files = {}
    for entry in (root / "tail").read_bytes().split(b"PK\x01\x02")[1:]:
        fields = struct.unpack("<6H3L5H2L", entry[:42])
        name = entry[42 : 42 + fields[9]].decode()
        if not name.startswith(
            (PREFIX + "audio/rock_", PREFIX + "annotation/onsets/rock_")
        ):
            continue
        offset = fields[-1]
        base, region = next(
            (start, data)
            for start, data in reversed(ranges)
            if start <= offset < start + len(data)
        )
        i = offset - base
        assert region[i : i + 4] == b"PK\x03\x04"
        size, extra = struct.unpack_from("<HH", region, i + 26)
        assert region[i + 30 : i + 30 + size].decode() == name
        j = i + 30 + size + extra
        crc, compressed, expanded = fields[6:9]
        data = region[j : j + compressed]
        assert fields[3] in (0, 8)
        if fields[3]:
            data = zlib.decompress(data, -15)
        assert len(data) == expanded and zlib.crc32(data) == crc
        key = Path(name).name
        assert key not in files
        files[key] = data
    return files


def guitar(root):
    files = members(root)
    for number in range(1, 9):
        (wav,) = [
            n for n in files if n.startswith(f"rock_{number}_") and n.endswith(".wav")
        ]
        (txt,) = [
            n for n in files if n.startswith(f"rock_{number}_") and n.endswith(".txt")
        ]
        local = root if number <= 3 else root / "validation"
        assert (
            files[wav] == (local / wav).read_bytes()
            and files[txt] == (root / txt).read_bytes()
        )
        truth = [
            float(x.split()[0]) for x in files[txt].decode().splitlines() if x.strip()
        ]
        project = ET.fromstring(bz2.decompress(files[Path(wav).stem + ".sv"]))
        layer = ET.fromstring(files[Path(txt).stem + ".svl"])
        model = project.find(".//model[@type='wavefile']")
        with audio_io.reader(io.BytesIO(files[wav])) as stream:
            rate, length = stream.samplerate, len(stream)
        assert model is not None and model.attrib["name"] == wav
        assert int(model.attrib["sampleRate"]) == rate
        assert int(model.attrib["end"]) == length
        for doc in (project, layer):
            assert [int(p.attrib["frame"]) for p in doc.findall(".//point")] == [
                round(t * rate) for t in truth
            ]
        yield (
            "rock",
            "guitar",
            int(Path(wav).stem.split("_")[-1][:-3]),
            files[wav],
            files[txt],
            truth,
        )


def bass(root):
    codes = Counter()
    with zipfile.ZipFile(root / "bass.zip") as archive:
        for i in range(1, 18):
            data = archive.read(f"annotation/{i:03}.xml")
            tree = ET.fromstring(data)
            wav = tree.findtext(".//audioFileName")
            assert wav == f"{i:03}.wav"
            events = tree.findall(".//event")
            keys = [e.findtext("excitationStyle", "") for e in events]
            assert all(keys)
            codes.update(keys)
            group = "+".join(sorted(set(keys)))
            yield (
                group,
                "bass",
                100,
                archive.read("audio/" + wav),
                data,
                [float(e.findtext("onsetSec", "")) for e in events],
            )
    print("excitation", dict(codes))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    groups = defaultdict(list)
    for instrument, generator in (("guitar", guitar), ("bass", bass)):
        checksum = hashlib.sha256()
        for i, (group, voice, bpm, wav, data, truth) in enumerate(
            generator(args.root), 1
        ):
            checksum.update(wav)
            checksum.update(data)
            with audio_io.reader(io.BytesIO(wav)) as stream:
                rate, length = stream.samplerate, len(stream)
            assert (
                voice == instrument
                and truth == sorted(truth)
                and 0 <= min(truth) <= max(truth) < length / rate
            )
            print(
                "audit",
                group,
                i,
                len(truth),
                round(max(truth), 3),
                round(length / rate, 3),
            )
            # Run every preset first. XML technique codes only group completed outputs.
            styles = (
                ("finger", "picked", "slap") if voice == "bass" else ("strum", "picked")
            )
            rows = {}
            for style in styles:
                points, _, _ = _measure(io.BytesIO(wav), bpm, None, voice, style)
                assert points == sorted(set(points)) and all(
                    0 <= t < length for t in points
                )
                rows[style] = (truth, [t / rate for t in points])
            if voice == "bass":
                (selected,) = {STYLE[code] for code in group.split("+")}
                for style in sorted({"finger", selected}):
                    groups[group, style].append(rows[style])
                for policy, style in (("finger", "finger"), ("metadata", selected)):
                    groups["all-bass", policy].append(rows[style])
                    if group != "MU":
                        groups["supported-bass", policy].append(rows[style])
            else:
                for style, row in rows.items():
                    groups[group, style].append(row)
                    groups["rock-1-3" if i <= 3 else "rock-4-8", style].append(row)
        print(instrument, checksum.hexdigest())
    for key, rows in sorted(groups.items()):
        print(
            *key,
            len(rows),
            sum(len(t) for t, _ in rows),
            sum(len(y) for _, y in rows),
            *(round(metrics(rows, tol)["f1"], 5) for tol in (5, 10, 30)),
        )


if __name__ == "__main__":
    main()
