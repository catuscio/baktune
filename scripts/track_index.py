"""Compact, read-only track references shared by the agent and CLI."""

import argparse
import hashlib
import json
import os
from pathlib import Path

_PACKAGES = (".baktune", ".logicx", ".app")


def song_folder(folder):
    path = Path(folder)
    root = path.resolve(strict=True)
    if (
        path.is_symlink()
        or not root.is_dir()
        or root in (Path.home().resolve(), Path(root.anchor))
        or root.name.lower().endswith(_PACKAGES)
    ):
        raise ValueError("Choose one song folder")
    return root


def _visible(name):
    return not name.startswith(".") and not name.lower().endswith(_PACKAGES)


def wav_files(root):
    """One discovery boundary for the picker, agent and project importer."""
    for parent, folders, files in os.walk(root):
        folders[:] = [name for name in folders if _visible(name)]
        for name in files:
            if name.startswith(".") or not name.lower().endswith(".wav"):
                continue
            path = Path(parent) / name
            if (
                path.suffix.lower() == ".wav"
                and path.is_file()
                and path.resolve() == path
            ):
                yield path


def identity(path):
    st = path.stat()
    stamp = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    return (
        "@"
        + hashlib.blake2s(
            os.fsencode(path) + repr(stamp).encode(), digest_size=6
        ).hexdigest()
    )


class TrackIndex:
    def __init__(self, root):
        self.root = song_folder(root)
        self.known = {}

    def files(self):
        yield from sorted(wav_files(self.root))

    def resolve(self, name):
        if name.startswith("@") and not name.lower().endswith(".wav"):
            if name not in self.known:
                matches = [p for p in self.files() if identity(p) == name]
                if len(matches) != 1:
                    raise ValueError(
                        "Unknown or stale track ID. Refresh compact inventory."
                    )
                self.known[name] = matches[0]
            path = self.known[name]
            if not path.is_file() or path.resolve() != path or identity(path) != name:
                raise ValueError("Track changed. Refresh compact inventory.")
            return path
        rel = Path(name)
        path = self.root / rel
        if (
            rel.is_absolute()
            or not all(map(_visible, rel.parts))
            or path.suffix.lower() != ".wav"
            or not path.is_file()
            or path.resolve() != path
        ):
            raise ValueError("Expected a relative WAV inside the connected folder")
        return path

    def compact(self, offset=0, limit=32):
        from studio import audio_io

        if offset < 0 or not 1 <= limit <= 128:
            raise ValueError("Use offset >= 0 and limit 1–128")
        paths = list(self.files())
        rows = []
        formats = []
        for path in paths[offset : offset + limit]:
            key = identity(path)
            if self.known.setdefault(key, path) != path:
                raise ValueError("Ambiguous ID. Use relative filenames.")
            try:
                info = audio_io.info(path)
                fmt = [info.samplerate, info.frames, info.channels, info.subtype]
                if fmt not in formats:
                    formats.append(fmt)
                group = formats.index(fmt)
            except (ValueError, OSError, RuntimeError):
                group = None
            rows.append([key, str(path.relative_to(self.root)), group])
        end = offset + len(rows)
        return {
            "tracks": rows,
            "formats": formats,
            "total": len(paths),
            "next": end if end < len(paths) else None,
        }

    def check(self, names):
        if not names:
            raise ValueError("Choose at least one WAV")
        paths = [self.resolve(n) for n in names]
        if len({(p.stat().st_dev, p.stat().st_ino) for p in paths}) != len(paths):
            raise ValueError("Duplicate track")
        return [str(p.relative_to(self.root)) for p in paths]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="List [ID, file, format index]. Formats are [Hz, frames, channels, encoding]."
    )
    parser.add_argument("folder", type=Path)
    parser.add_argument("--limit", type=int, default=32)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--check", nargs="+", metavar="ID")
    args = parser.parse_args()
    try:
        index = TrackIndex(args.folder)
        result = (
            {"files": index.check(args.check)}
            if args.check
            else index.compact(args.offset, args.limit)
        )
        print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
