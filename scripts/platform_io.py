"""Shared locks and process checks for desktop and CLI workers."""

import errno
import os
import stat
import sys
import time
from pathlib import Path


def lock_file(path, *, create=True):
    """Open an ordinary lock file without following a symlink or changing contents."""
    path = Path(path)
    if path.is_symlink() or path.is_junction():
        raise OSError("Invalid lock path")
    flags = os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    if create:
        flags |= os.O_CREAT
    fd = os.open(path, flags, 0o600)
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or not os.path.samestat(info, os.fstat(fd)):
            raise OSError("Lock file changed")
        return os.fdopen(fd, "r+b")
    except BaseException:
        os.close(fd)
        raise


def acquire(stream, *, wait=True):
    """Hold until close. Byte zero overlaps the native whole-file lock on Windows."""
    if sys.platform == "win32":
        import msvcrt

        stream.seek(0)
        while True:
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                return
            except OSError as exc:
                if exc.errno != errno.EACCES:
                    raise
                if not wait:
                    raise BlockingIOError(errno.EAGAIN, "Lock held") from exc
                time.sleep(0.05)
    else:
        import fcntl

        fcntl.flock(stream, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))


def check_running(pid):
    """Raise OSError for a stale worker. Never send a signal on Windows."""
    if type(pid) is not int or not 0 < pid < 2**31:
        raise ProcessLookupError
    if sys.platform == "win32":
        import _winapi

        handle = _winapi.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        try:
            if _winapi.WaitForSingleObject(handle, 0) != _winapi.WAIT_TIMEOUT:
                raise ProcessLookupError
        finally:
            _winapi.CloseHandle(handle)
    else:
        os.kill(pid, 0)


def relative_path(path, base):
    """Use a full local path when a Windows export lives on another volume."""
    target = Path(path)
    source = Path(base)
    if (
        target.is_absolute()
        and source.is_absolute()
        and target.drive.casefold() != source.drive.casefold()
    ):
        return str(target)
    return os.path.relpath(target, source)
