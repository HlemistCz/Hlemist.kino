"""Nonblocking OS locks shared by Kodi interpreters and released on exit."""
import os
import stat
import time
from contextlib import contextmanager, ExitStack


@contextmanager
def locked(path):
    # Legacy releases left directories behind on crashes. Never delete those
    # directories or unlink an active lock file (which would split ownership).
    filename = os.fspath(path) + ".oslock"
    fd = None
    try:
        try:
            # A pre-upgrade interpreter may still be writing. Honor its
            # directory for a bounded handover window, even after a crash.
            if os.path.isdir(path) and 0 <= time.time() - os.stat(path).st_mtime < 300:
                raise OSError()
            if os.path.islink(filename):
                raise OSError()
            fd = os.open(filename, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
                         | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0), 0o600)
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
                raise OSError()
            if os.name == "nt":
                import msvcrt
                if not st.st_size:
                    os.write(fd, b"\0")
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (OSError, ImportError):
            yield False
            return
        yield True
    finally:
        if fd is not None:
            os.close(fd)


class LockBusy(OSError):
    """The operation did not start because its bounded lock wait expired."""


@contextmanager
def wait_for_lock(path, deadline, message, interval=.005):
    while True:
        with locked(path) as acquired:
            if acquired:
                yield
                return
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise LockBusy(message)
        time.sleep(min(interval, remaining))


@contextmanager
def queued_lock(path, timeout, message):
    """Reserve next turn so a burst writer cannot leapfrog a reserved waiter.

    Keep original primary lock for cross-version safety. Never hold the turn
    lock during I/O. Both acquisitions share the same bounded deadline.
    """
    deadline = time.monotonic() + timeout
    with ExitStack() as held:
        with wait_for_lock(path + '.turn', deadline, message):
            held.enter_context(wait_for_lock(path, deadline, message))
        yield
