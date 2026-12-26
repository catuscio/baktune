"""Stream PCM and float WAVs locally. Only explicitly installed extra formats use SoundFile."""

from __future__ import annotations

import io
import struct
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import TYPE_CHECKING, Literal, Protocol

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Sequence
    from typing import BinaryIO

    import numpy as np

type AudioSource = str | Path | io.BytesIO
type SampleType = Literal["float32", "float64", "int32"]


class AudioReader(Protocol):
    @property
    def samplerate(self) -> int: ...
    @property
    def channels(self) -> int: ...
    @property
    def frames(self) -> int: ...
    @property
    def subtype(self) -> str: ...
    @property
    def format(self) -> str: ...
    def __len__(self) -> int: ...
    def tell(self) -> int: ...
    def seek(self, frame: int, /) -> int: ...
    def read(
        self,
        frames: int = -1,
        *,
        dtype: SampleType = "float64",
        always_2d: bool = False,
    ) -> np.ndarray: ...


# An invalid WAV must never fall through to a different decoder.
_EXTRA_FORMATS = {".aif", ".aiff", ".aifc", ".flac", ".caf", ".m4a", ".mp3", ".ogg"}
_BLOCK_SAMPLES = 1 << 18
_PCM = {8: "PCM_U8", 16: "PCM_16", 24: "PCM_24", 32: "PCM_32"}
_FLOAT = {32: "FLOAT", 64: "DOUBLE"}
_HEADER = struct.Struct("<4sI4s4sIHHIIHH4sI")
_FLOAT_HEADER = struct.Struct("<4sI4s4sIHHIIHHH4sII4sI")


@dataclass(frozen=True)
class AudioInfo:
    samplerate: int
    channels: int
    frames: int
    subtype: str
    format: str

    @property
    def duration(self) -> float:
        return self.frames / self.samplerate


def _read_exact(stream: BinaryIO, size: int) -> bytes:
    data = stream.read(size)
    if len(data) != size:
        raise OSError("Truncated WAV")
    return data


def _layout(stream: BinaryIO) -> tuple[AudioInfo, int]:
    """Read bounded RIFF headers and skip metadata without loading the recording."""
    end = stream.seek(0, io.SEEK_END)
    stream.seek(0)
    riff, size, wave = struct.unpack("<4sI4s", _read_exact(stream, 12))
    if riff != b"RIFF" or wave != b"WAVE" or size + 8 > end:
        raise OSError("Expected a complete RIFF WAV")
    end = size + 8
    fmt = None
    while stream.tell() + 8 <= end:
        chunk, size = struct.unpack("<4sI", _read_exact(stream, 8))
        start = stream.tell()
        if size > end - start:
            raise OSError("WAV chunk extends beyond the recording")
        if chunk == b"fmt ":
            if fmt is not None or size < 16:
                raise OSError("Invalid WAV format header")
            fmt = _read_exact(stream, min(size, 40))
        elif chunk == b"data":
            if not fmt:
                raise OSError("Missing WAV format header")
            tag, channels, rate, _, stride, bits = struct.unpack_from("<HHIIHH", fmt)
            extended = tag == 0xFFFE
            if extended:
                if len(fmt) < 40 or fmt[28:40] != bytes.fromhex(
                    "00001000800000aa00389b71"
                ):
                    raise OSError("Unsupported WAVEX subformat")
                extra, valid = struct.unpack_from("<HH", fmt, 16)
                if extra < 22 or valid > bits:
                    raise OSError("Invalid WAVEX sample width")
                tag = struct.unpack_from("<I", fmt, 24)[0]
            subtype = {1: _PCM, 3: _FLOAT}.get(tag, {}).get(bits)
            if (
                not subtype
                or not rate
                or not channels
                or stride != channels * (bits // 8)
                or size % stride
            ):
                raise OSError("Expected interleaved PCM or IEEE float WAV")
            return AudioInfo(
                rate, channels, size // stride, subtype, "WAVEX" if extended else "WAV"
            ), stride
        stream.seek(start + size + (size & 1))
    raise OSError("Missing WAV data")


@dataclass(frozen=True)
class PCMBlock:
    """Whole, interleaved integer WAV frames in their original byte order."""

    data: bytes
    channels: int
    subtype: str


def _pcm24(raw: bytes, codes: np.ndarray) -> None:
    """Store signed 24-bit codes, left aligned, directly in the target dtype."""
    import numpy as np

    n = len(raw) // 3
    if n:
        codes[0] = int.from_bytes(raw[:3], "little", signed=True) << 8
        # Start one byte before each subsequent sample and mask off that
        # byte. The last four-byte view ends exactly at the end of the block.
        words = np.ndarray(n - 1, dtype="<i4", buffer=raw, offset=2, strides=(3,))
        np.bitwise_and(words, -256, out=codes[1:])


class WaveReader:
    def __init__(self, stream: BinaryIO):
        self.stream = stream
        self.info, self.stride = _layout(stream)
        self.offset = stream.tell()
        self.samplerate = self.info.samplerate
        self.channels = self.info.channels
        self.frames = self.info.frames
        self.subtype = self.info.subtype
        self.format = self.info.format

    def __len__(self) -> int:
        return self.frames

    def tell(self) -> int:
        return (self.stream.tell() - self.offset) // self.stride

    def seek(self, frame: int) -> int:
        if not 0 <= frame <= self.frames:
            raise ValueError("Seek outside WAV")
        self.stream.seek(self.offset + frame * self.stride)
        return frame

    def read_pcm(self, frames: int) -> PCMBlock:
        """Read an exact interval for lossless copying or comparison."""
        if (
            self.subtype not in ("PCM_16", "PCM_24")
            or not 0 <= frames <= self.frames - self.tell()
        ):
            raise ValueError("Expected a complete integer PCM interval")
        return PCMBlock(
            _read_exact(self.stream, frames * self.stride), self.channels, self.subtype
        )

    def read(
        self,
        frames: int = -1,
        *,
        dtype: SampleType = "float64",
        always_2d: bool = False,
    ) -> np.ndarray:
        # Inventory and metadata polling only read the header. Defer the
        # numerical library until the first real sample read.
        import numpy as np

        if dtype not in {"float32", "float64", "int32"}:
            raise ValueError("Unsupported sample type")
        left = self.frames - self.tell()
        count = left if frames < 0 else min(frames, left)
        width = self.stride // self.channels
        floating = self.subtype in _FLOAT.values()
        samples = np.empty(count * self.channels, dtype=dtype)
        # Matching IEEE floats and PCM32 need no conversion on little-endian
        # hosts. A short read must never expose the uninitialized output tail.
        direct = (
            samples.dtype.str == f"<f{width}"
            if floating
            else width == 4 and samples.dtype.str == "<i4"
        )
        if direct and isinstance(self.stream, io.BufferedIOBase):
            if self.stream.readinto(memoryview(samples).cast("B")) != samples.nbytes:
                raise OSError("Truncated WAV")
        else:
            # Bound scratch space independently of song length. Blocks count
            # interleaved samples, so they can split a frame but never a code.
            for start in range(0, samples.size, _BLOCK_SAMPLES):
                dst = samples[start : start + _BLOCK_SAMPLES]
                raw = _read_exact(self.stream, len(dst) * width)
                if floating:
                    dst[:] = np.frombuffer(raw, dtype=f"<f{width}")
                else:
                    if width == 3:
                        _pcm24(raw, dst)
                    elif width == 1:
                        dst[:] = np.frombuffer(raw, dtype=np.uint8)
                        dst -= 128
                    else:
                        dst[:] = np.frombuffer(raw, dtype=f"<i{width}")
                    # Only packed PCM24 is already left-aligned here.
                    bits = 32 if width == 3 else 8 * width
                    if dtype != "int32":
                        dst *= 2.0 ** (1 - bits)
                    elif bits != 32:
                        dst <<= 32 - bits
                del raw
        if always_2d or self.channels > 1:
            return samples.reshape(-1, self.channels)
        return samples


@contextmanager
def reader(source: AudioSource) -> Generator[AudioReader]:
    if isinstance(source, io.BytesIO):
        yield WaveReader(source)
        return
    path = Path(source)
    if path.suffix.lower() in _EXTRA_FORMATS:
        try:
            decoder = import_module("soundfile")
        except ImportError as exc:
            raise OSError(
                "Re-export as WAV or use --extra formats for trusted recordings"
            ) from exc
        with decoder.SoundFile(path) as audio:
            yield audio
        return
    with path.open("rb") as stream:
        yield WaveReader(stream)


def info(source: AudioSource) -> AudioInfo:
    with reader(source) as audio:
        return AudioInfo(
            audio.samplerate, audio.channels, audio.frames, audio.subtype, audio.format
        )


def read(
    source: AudioSource,
    *,
    start: int = 0,
    stop: int | None = None,
    frames: int = -1,
    dtype: SampleType = "float64",
    always_2d: bool = False,
) -> tuple[np.ndarray, int]:
    with reader(source) as audio:
        if stop is not None:
            if frames != -1 or stop < start:
                raise ValueError("Check the requested audio range")
            frames = stop - start
        audio.seek(start)
        return audio.read(frames, dtype=dtype, always_2d=always_2d), audio.samplerate


def read_group(
    sources: Sequence[AudioSource], *, start: int, stop: int, channels: int
) -> np.ndarray:
    """Fill one frame-major mix input without retaining a copy of each stem."""
    import numpy as np

    if not sources or channels < len(sources) or not 0 <= start < stop:
        raise ValueError("Invalid linked audio range or channel count")
    samples = np.empty((stop - start, channels), dtype=np.float64)
    column = 0
    for source in sources:
        with reader(source) as audio:
            end = column + audio.channels
            if end > channels or stop > audio.frames:
                raise ValueError("Unaligned linked audio")
            audio.seek(start)
            for offset in range(0, len(samples), 65536):
                target = samples[offset : offset + 65536, column:end]
                block = audio.read(len(target), always_2d=True)
                if block.shape != target.shape:
                    raise ValueError("Incomplete linked audio")
                target[:] = block
            column = end
    if column != channels:
        raise ValueError("Incorrect linked audio channel count")
    return samples


@contextmanager
def writer(
    target: AudioSource,
    samplerate: int,
    channels: int,
    subtype: str,
    *,
    exclusive: bool = True,
) -> Generator[Callable[[np.ndarray | PCMBlock], None]]:
    """Stream integer PCM or IEEE float WAVs, padding odd data chunks."""
    import numpy as np

    floating = subtype == "FLOAT"
    header = _FLOAT_HEADER if floating else _HEADER
    width = {"PCM_16": 2, "PCM_24": 3, "FLOAT": 4}[subtype]
    stride = width * channels
    if not 0 < samplerate <= 0xFFFFFFFF // max(1, stride) or not 0 < stride <= 65535:
        raise ValueError("Invalid WAV rate or channels")
    with (
        nullcontext(target)
        if isinstance(target, io.BytesIO)
        else Path(target).open("xb" if exclusive else "wb")
    ) as stream:
        stream.seek(0)
        stream.write(bytes(header.size))

        def check_size(size: int) -> None:
            if stream.tell() + size - 8 >= 2**32 - 1:
                raise ValueError("Output exceeds the RIFF WAV size limit")

        def append(block: np.ndarray | PCMBlock) -> None:
            if isinstance(block, PCMBlock):
                if (
                    floating
                    or block.subtype != subtype
                    or block.channels != channels
                    or len(block.data) % stride
                ):
                    raise ValueError("Incompatible integer PCM block")
                check_size(len(block.data))
                stream.write(block.data)
                return
            data = np.asarray(block)
            if (
                data.ndim not in (1, 2)
                or (data.shape[1] if data.ndim == 2 else 1) != channels
            ):
                raise ValueError("Unexpected output channels")
            check_size(len(data) * stride)
            if floating:
                if data.dtype.kind != "f":
                    raise ValueError("Expected IEEE float samples")
                with np.errstate(over="ignore"):
                    samples = data.astype("<f4", copy=False)
                if not np.isfinite(samples).all():
                    raise ValueError("Expected finite float32 samples")
                stream.write(samples.tobytes())
                return
            if data.dtype.kind == "f" and np.isfinite(data).all():
                # Match the original conversion through signed, full-scale int32.
                data = np.clip(
                    np.rint(data.astype(np.float64) * 2**31), -(2**31), 2**31 - 1
                )
            elif data.dtype != np.int32:
                raise ValueError("Expected finite float samples or left-aligned int32")
            packed = (
                np.ascontiguousarray(data, dtype="<i4").view(np.uint8).reshape(-1, 4)
            )
            # Copy entire byte lanes instead of packing a tiny slice per sample.
            encoded = np.empty((len(packed), width), dtype=np.uint8)
            for i in range(width):
                encoded[:, i] = packed[:, 4 - width + i]
            stream.write(encoded)

        yield append
        size = stream.tell() - header.size
        if size & 1:
            stream.write(b"\x00")
        end = stream.tell()
        stream.seek(0)
        stream.write(
            header.pack(
                b"RIFF",
                end - 8,
                b"WAVE",
                b"fmt ",
                18 if floating else 16,
                3 if floating else 1,
                channels,
                samplerate,
                samplerate * stride,
                stride,
                width * 8,
                # Float WAV needs WAVEFORMATEX cbSize and fact frame count.
                *((0, b"fact", 4, size // stride) if floating else ()),
                b"data",
                size,
            )
        )
        stream.truncate(end)
        stream.seek(end)


def write(
    target: AudioSource,
    samples: np.ndarray,
    samplerate: int,
    *,
    subtype: str = "PCM_16",
) -> None:
    channels = samples.shape[1] if samples.ndim == 2 else 1
    with writer(target, samplerate, channels, subtype, exclusive=False) as append:
        append(samples)
