"""Check exported PCM against an independent integer oracle and legacy CLI."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

from delivery import build
from legacy_pcm import compare
from prepare import prepare
from projects import dispatch, scan
from song_review import _config
from test_delivery import decisions

CLI = Path(__file__).resolve().parents[1] / "baktune"


def write_wav(path, rate, data, channels=1, width=3):
    with wave.open(str(path), "wb") as stream:
        stream.setparams((channels, width, rate, 0, "NONE", "not compressed"))
        stream.writeframes(data)


def pulse_pair(frames, first, second, mic, shift=0):
    # Opposite polarities and distinct arrival offsets must survive a group move.
    # A nonzero constant survives a complementary crossfade, unlike a silent gap.
    data = bytearray((1025 + mic).to_bytes(3, "little")) * frames
    value = (1_000_001 + mic) * (-1 if mic % 2 else 1)
    for index, code in [
        (0, -1),
        (first + mic + shift, value),
        (second + mic, -value),
        (frames - 1, 1),
    ]:
        data[index * 3 : index * 3 + 3] = code.to_bytes(3, "little", signed=True)
    return data


class AudioCompatibility(unittest.TestCase):
    def folder(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (root / "raw").mkdir()
        return root

    def request(self, root, bpm):
        tracks = scan(root / "raw")["tracks"]
        return {
            "action": "create",
            "folder": str(root / "raw"),
            "project": str(root / "곡.baktune"),
            "bpm": bpm,
            "microphones": [t["id"] for t in tracks],
        }

    def cli(self, root, *args):
        return subprocess.run(
            [sys.executable, str(CLI), *args],
            cwd=root,
            env={**os.environ, "UV_OFFLINE": "1", "UV_CACHE_DIR": str(root / "cache")},
            check=True,
            stdout=subprocess.PIPE,
            timeout=45,
        ).stdout

    def test_desktop_map_to_dry_pcm(self):
        for rate, bpm, count, ms, version in [
            (48000, 120, 1, -15, "B"),
            (44100, 72, 2, -13, "B"),
            (48000, 177, 8, 19, "C"),
            (96000, 123.5, 4, -17, "C"),
            (22050, 300, 32, 11, "B"),
            (22050, 240, 37, -9, "B"),
        ]:
            with self.subTest(rate=rate, bpm=bpm, microphones=count):
                root = self.folder()
                frames = round(rate * 480 / bpm)
                first = round(rate * 60 / bpm)
                second = round(rate * 300 / bpm)
                for mic in range(count):
                    write_wav(
                        root / "raw" / f"mic{mic:02}.wav",
                        rate,
                        pulse_pair(frames, first, second, mic),
                    )
                state = dispatch(self.request(root, bpm))
                sections = [
                    {"first": i, "last": i, "beat": 2, "ms": ms} for i in (1, 2)
                ]
                cfg = _config(state, {"sections": sections})
                cfg["project"] = state["id"]
                config, review, out = (
                    root / "config.json",
                    root / "review",
                    root / "out",
                )
                config.write_text(json.dumps(cfg))
                legacy = count == 8
                if legacy:
                    self.cli(root, "prepare", config, review)
                else:
                    prepare(config, review)
                decisions(review, (version, "A"))
                args = (review / "plan.json", review / "snapshot.json", out)
                if legacy:
                    self.cli(root, "delivery", "build", *args)
                    result = json.loads(
                        self.cli(
                            root,
                            "delivery",
                            "verify",
                            out / "Drums/group.json",
                            out / "Drums.zip",
                            "--receipt",
                            out / "receipt.json",
                        )
                    )
                    self.assertEqual(result["channels"], count)
                else:
                    build(*args)
                shift = round(rate * ms / (2000 if version == "C" else 1000))
                for mic, row in enumerate(cfg["sources"]):
                    with wave.open(str(out / "Drums" / row["name"]), "rb") as stream:
                        self.assertEqual(stream.getparams()[:4], (1, 3, rate, frames))
                        expected = pulse_pair(frames, first, second, mic, shift)
                        self.assertTrue(
                            stream.readframes(frames) == expected,
                            f"PCM mismatch on microphone {mic}",
                        )

    def test_stereo_and_mixed_files_preserve_channel_order(self):
        rate = 48000
        frames = rate * 4

        def samples(start, width, shift=0):
            planes = [
                pulse_pair(frames, rate // 2, rate * 5 // 2, c, shift)
                for c in range(start, start + width)
            ]
            return np.stack(
                [np.frombuffer(p, dtype="u1").reshape(-1, 3) for p in planes], axis=1
            ).tobytes()

        for names, widths, groups in (
            (["01 oh.wav"], [2], {"oh": [0, 1]}),
            (
                ["1 录音.wav", "2 room.wav", "3 kick.wav", "4 room.wav"],
                [1, 2, 1, 2],
                {"drum": [0], "room": [1, 2, 4, 5], "kick": [3]},
            ),
        ):
            with self.subTest(names=names):
                root = self.folder()
                for i, (name, width) in enumerate(zip(names, widths, strict=True)):
                    write_wav(
                        root / "raw" / name,
                        rate,
                        samples(sum(widths[:i]), width),
                        width,
                    )
                state = dispatch(self.request(root, 120))
                cfg = _config(
                    state,
                    {
                        "sections": [
                            {"first": i, "last": i, "beat": 2, "ms": 15} for i in (1, 2)
                        ]
                    },
                )
                cfg["project"] = state["id"]
                self.assertEqual(cfg["groups"], groups)
                matrix = np.array(cfg["matrix"])
                self.assertEqual(matrix.shape, (sum(widths), 2))
                np.testing.assert_allclose(matrix.sum(axis=0), [1, 1])
                np.testing.assert_array_equal(matrix[-2:], np.eye(2) / len(widths))
                config, review, out = root / "cfg.json", root / "review", root / "out"
                config.write_text(json.dumps(cfg))
                prepare(config, review)
                decisions(review, ("B", "A"))
                receipt = build(review / "plan.json", review / "snapshot.json", out)
                self.assertEqual(receipt["channels"], sum(widths))
                self.assertEqual(len(receipt["files"]), len(names))
                group = out / "Drums" / "group.json"
                self.assertEqual(json.loads(group.read_text())["groups"], groups)
                self.assertTrue(compare(group)["pcm_identical"])
                for i, source in enumerate(cfg["sources"]):
                    with wave.open(str(group.parent / source["name"]), "rb") as stream:
                        self.assertEqual(
                            stream.getparams()[:4], (widths[i], 3, rate, frames)
                        )
                        expected = samples(
                            sum(widths[:i]), widths[i], rate * 15 // 1000
                        )
                        self.assertTrue(stream.readframes(frames) == expected)

    def test_project_rejects_unsupported_timing(self):
        root = self.folder()
        for mic in (1, 2):
            write_wav(root / "raw" / f"{mic}.wav", 48000, bytes(3000))
        request = self.request(root, 120)
        for invalid in (
            {"beats": 3},
            {"beats": 6},
            {"bpm": 29.9},
            {"bpm": 301},
            {"downbeat_sec": 0.1},
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaisesRegex(ValueError, "4/4"):
                    dispatch({**request, **invalid})
                self.assertFalse(Path(request["project"]).exists())

    def test_reject_incompatible_drum_mics(self):
        root = self.folder()
        write_wav(root / "raw/01.wav", 48000, bytes(3000))
        for rate, channels, width in [
            (48000, 1, 2),
            (48000, 3, 3),
            (48000, 2, 2),
            (16000, 1, 3),
            (44100, 1, 3),
            (48000, 1, 4),
        ]:
            with self.subTest(rate=rate, channels=channels, width=width):
                write_wav(
                    root / "raw/02.wav",
                    rate,
                    bytes(1000 * channels * width),
                    channels,
                    width,
                )
                request = self.request(root, 120)
                with self.assertRaisesRegex(ValueError, "24비트|DAW"):
                    dispatch(request)
                self.assertFalse(Path(request["project"]).exists())
