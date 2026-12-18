"""Audio contracts for the dependency-free WAV path and optional file formats."""

import io
import struct
import tempfile
import unittest
import wave
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

import numpy as np

import audio_io


def chunk(name: bytes, data: bytes) -> bytes:
    return name + struct.pack("<I", len(data)) + data + bytes(len(data) % 2)


def fixture(
    samples: bytes, tag: int = 1, bits: int = 24, *, extended: bool = False
) -> io.BytesIO:
    width = bits // 8
    fmt = struct.pack(
        "<HHIIHH", 65534 if extended else tag, 1, 48000, 48000 * width, width, bits
    )
    if extended:
        fmt += struct.pack("<HHII", 22, bits, 4, tag) + bytes.fromhex(
            "00001000800000aa00389b71"
        )
    body = (
        b"WAVE" + chunk(b"JUNK", b"pad") + chunk(b"fmt ", fmt) + chunk(b"data", samples)
    )
    return io.BytesIO(chunk(b"RIFF", body))


class WaveIO(unittest.TestCase):
    def test_read_group_preserves_channel_order_and_rejects_short_sources(self):
        rng = np.random.default_rng(518)
        mono, stereo = io.BytesIO(), io.BytesIO()
        audio_io.write(mono, rng.uniform(-0.9, 0.9, 65548), 48000, subtype="PCM_24")
        audio_io.write(stereo, rng.normal(size=(65546, 2)), 48000, subtype="FLOAT")
        sources = [mono, stereo]
        expected = np.column_stack(
            [audio_io.read(source, start=8, stop=65546)[0] for source in sources]
        )
        actual = audio_io.read_group(sources, start=8, stop=65546, channels=3)
        self.assertEqual(actual.dtype, expected.dtype)
        self.assertTrue(actual.flags.c_contiguous)
        self.assertEqual(actual.tobytes(), expected.tobytes())
        for stop, channels in [(65547, 3), (65546, 2), (65546, 4)]:
            with (
                self.subTest(stop=stop, channels=channels),
                self.assertRaises(ValueError),
            ):
                audio_io.read_group(sources, start=8, stop=stop, channels=channels)

    def test_pcm24_all_bytes_and_split_reads_are_exact(self):
        # Hit the sign boundary and every value of every byte in each channel.
        ramp = np.arange(256, dtype=np.int32)
        codes = np.concatenate(
            [ramp - 128, ramp << 8, (ramp - 128) << 16, [8388607, -8388608]]
        ).astype(np.int32)
        samples = np.column_stack([codes, codes[::-1]]) << 8
        buf = io.BytesIO()
        audio_io.write(buf, samples[::-1], 48000, subtype="PCM_24")
        raw = b"".join(
            int(code >> 8).to_bytes(3, "little", signed=True)
            for code in samples[::-1].flat
        )
        self.assertEqual(buf.getvalue()[44:], raw)
        for dtype in ("int32", "float32", "float64"):
            with self.subTest(dtype=dtype), audio_io.reader(buf) as source:
                expected = samples[::-1].astype(dtype)
                if dtype != "int32":
                    expected *= 2.0**-31
                for start, size in [
                    (0, 0),
                    (0, 1),
                    (7, 255),
                    (1, 1024),
                    (len(samples), 1),
                ]:
                    source.seek(start)
                    actual = source.read(size, dtype=dtype)
                    self.assertEqual(actual.dtype, expected.dtype)
                    self.assertEqual(
                        actual.tobytes(), expected[start : start + size].tobytes()
                    )
        self.assertEqual(
            audio_io.read(fixture(b"\0\0\x80"), dtype="int32")[0].tolist(), [-(2**31)]
        )

    def test_pcm_block_requires_matching_format_and_whole_frames(self):
        data = fixture(bytes.fromhex("ffff7f 000080 000000"), extended=True)
        dst = io.BytesIO()
        with audio_io.reader(data) as reader:
            assert isinstance(reader, audio_io.WaveReader)
            with self.assertRaises(ValueError):
                reader.read_pcm(4)
            block = reader.read_pcm(3)
            self.assertEqual(reader.tell(), 3)
            with self.assertRaises(ValueError):
                reader.read_pcm(1)
        with audio_io.writer(dst, 48000, 1, "PCM_24") as append:
            append(block)
            with self.assertRaises(ValueError):
                append(audio_io.PCMBlock(b"\0", 1, "PCM_24"))
        self.assertEqual(dst.getvalue()[44:], block.data + b"\0")
        for width, subtype in [(1, "FLOAT"), (2, "PCM_24"), (1, "PCM_16")]:
            with (
                audio_io.writer(io.BytesIO(), 48000, width, subtype) as append,
                self.assertRaises(ValueError),
            ):
                append(block)

    def test_signed_rails_and_odd_padding(self):
        samples = np.array([-8388608, -1, 0, 1, 8388607], dtype=np.int32) << 8
        raw = bytes.fromhex("000080 ffffff 000000 010000 ffff7f")
        buf = io.BytesIO()
        with audio_io.writer(buf, 48000, 1, "PCM_24") as write:
            write(samples[:2])
            write(samples[2:])
        self.assertEqual(len(buf.getvalue()), 60)
        self.assertEqual(buf.getvalue()[44:], raw + b"\0")
        self.assertEqual(struct.unpack_from("<I", buf.getvalue(), 4)[0], 52)
        buf.seek(0)
        with wave.open(buf) as wav:
            self.assertEqual(wav.getnframes(), 5)
            self.assertEqual(wav.readframes(10), raw)
        actual, rate = audio_io.read(buf, dtype="int32")
        self.assertEqual(rate, 48000)
        np.testing.assert_array_equal(actual, samples)
        np.testing.assert_array_equal(audio_io.read(buf)[0], samples * 2.0**-31)

    def test_stereo_preview_header_and_position(self):
        x = np.array([[-1.0, 0.25], [-0.5, 0.5], [0.75, 0.0]])
        buf = io.BytesIO()
        audio_io.write(buf, x, 44100)
        self.assertEqual(
            buf.getvalue()[44:],
            struct.pack("<6h", -32768, 8192, -16384, 16384, 24576, 0),
        )
        with audio_io.reader(buf) as reader:
            self.assertEqual(reader.channels, 2)
            self.assertEqual(reader.seek(1), 1)
            np.testing.assert_array_equal(reader.read(1), x[1:2])
            self.assertEqual(reader.tell(), 2)
            np.testing.assert_array_equal(reader.read(9), x[2:])
            self.assertEqual(reader.read(1).shape, (0, 2))
            with self.assertRaises(ValueError):
                reader.seek(-1)
        np.testing.assert_array_equal(audio_io.read(buf, start=1, stop=2)[0], x[1:2])

    def test_metadata_wavex_and_float(self):
        for extended in (True, False):
            with self.subTest(extended=extended):
                buf = fixture(bytes.fromhex("000080 000040"), extended=extended)
                self.assertEqual(
                    audio_io.info(buf).format, "WAVEX" if extended else "WAV"
                )
                self.assertEqual(audio_io.info(buf).duration, 2 / 48000)
                actual = audio_io.read(buf, always_2d=True, dtype="float32")[0]
                np.testing.assert_array_equal(actual, [[-1.0], [0.5]])
                self.assertEqual(actual.dtype, np.float32)
                for bits in (32, 64):
                    x = np.array([-1.5, 0.25, 1.0], dtype=f"<f{bits // 8}")
                    buf = fixture(x.tobytes(), tag=3, bits=bits, extended=extended)
                    np.testing.assert_array_equal(audio_io.read(buf)[0], x)

    def test_float_writer_bit_exact(self):
        samples = np.array(
            [[-1.75, 1.25], [-0.0, 2**-125], [0.333333, 1.0]], dtype="<f4"
        )
        buf = io.BytesIO()
        with audio_io.writer(buf, 48000, 2, "FLOAT") as append:
            append(samples[:1])
            append(samples[1:])
        self.assertEqual(audio_io.info(buf).subtype, "FLOAT")
        self.assertEqual(
            struct.unpack_from("<4sII", buf.getvalue(), 38), (b"fact", 4, len(samples))
        )
        self.assertEqual(buf.getvalue()[58:], samples.tobytes())
        self.assertEqual(
            audio_io.read(buf, dtype="float32")[0].tobytes(), samples.tobytes()
        )
        for invalid in (np.inf, np.nan, 1e50):
            with self.assertRaises(ValueError):
                audio_io.write(
                    io.BytesIO(), np.array([invalid]), 48000, subtype="FLOAT"
                )

    def test_pcm_widths(self):
        for bits, raw in [
            (8, b"\x00\x80\xc0"),
            (16, struct.pack("<3h", -32768, 0, 16384)),
            (32, struct.pack("<3i", -(2**31), 0, 2**30)),
        ]:
            with self.subTest(bits=bits):
                np.testing.assert_array_equal(
                    audio_io.read(fixture(raw, bits=bits))[0], [-1, 0, 0.5]
                )

    def test_invalid_input_never_retries_another_decoder(self):
        with patch.object(audio_io, "import_module") as load:
            for buf in [
                io.BytesIO(b"bad"),
                fixture(b"\0"),
                fixture(bytes(6), tag=2),
                io.BytesIO(fixture(bytes(12)).getvalue()[:-1]),
            ]:
                with self.assertRaises(OSError):
                    audio_io.read(buf)
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "bad.wav"
                path.write_bytes(b"invalid")
                with self.assertRaises(OSError):
                    audio_io.info(path)
            load.assert_not_called()

    def test_writer_protects_existing_files_and_invalid_samples(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "keep.wav"
            path.write_bytes(b"keep")
            with (
                self.assertRaises(FileExistsError),
                audio_io.writer(path, 48000, 1, "PCM_24"),
            ):
                self.fail("Reopened existing microphone file")
            self.assertEqual(path.read_bytes(), b"keep")
        with self.assertRaises(ValueError):
            audio_io.write(io.BytesIO(), np.array([np.nan]), 44100)
        with (
            self.assertRaises(ValueError),
            audio_io.writer(io.BytesIO(), 44100, 2, "PCM_16") as write,
        ):
            write(np.zeros(10))

    def test_missing_decoder_explains_opt_in(self):
        with (
            patch.object(audio_io, "import_module", side_effect=ImportError),
            self.assertRaisesRegex(OSError, "--extra formats"),
        ):
            audio_io.info("trusted.flac")


@unittest.skipUnless(
    find_spec("soundfile"), "Install the formats extra to check interop"
)
class Interop(unittest.TestCase):
    def test_generated_wav_matches_soundfile(self):
        sf = import_module("soundfile")
        rng = np.random.default_rng(7)
        for subtype in ("PCM_16", "PCM_24"):
            for dtype in (np.float32, np.float64):
                for channels in (1, 2):
                    with self.subTest(subtype=subtype, dtype=dtype, channels=channels):
                        x = rng.uniform(-1, 1, (65537, channels)).astype(dtype)
                        old, new = io.BytesIO(), io.BytesIO()
                        sf.write(old, x, 48000, format="WAV", subtype=subtype)
                        audio_io.write(new, x, 48000, subtype=subtype)
                        self.assertTrue(old.getvalue() == new.getvalue())
                        old.seek(0)
                        expected = sf.read(old, dtype="int32", always_2d=True)[0]
                        actual = audio_io.read(new, dtype="int32", always_2d=True)[0]
                        np.testing.assert_array_equal(expected, actual)

    def test_float_wav_interop(self):
        sf = import_module("soundfile")
        buf = io.BytesIO()
        samples = np.array([-1.5, 1.0, -0.0, 2**-40], dtype=np.float32)
        audio_io.write(buf, samples, 48000, subtype="FLOAT")
        buf.seek(0)
        actual, rate = sf.read(buf, dtype="float32")
        self.assertEqual(rate, 48000)
        self.assertEqual(samples.tobytes(), actual.tobytes())

    def test_trusted_extra_formats(self):
        sf = import_module("soundfile")
        with tempfile.TemporaryDirectory() as tmp:
            for suffix in ("flac", "aiff"):
                with self.subTest(suffix=suffix):
                    f = Path(tmp) / f"test.{suffix}"
                    sf.write(f, np.array([-1.0, -0.5, 0.25]), 48000)
                    self.assertEqual(audio_io.info(f).frames, 3)
                    np.testing.assert_array_equal(
                        audio_io.read(f, start=1)[0], [-0.5, 0.25]
                    )
