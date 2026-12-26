"""Cross-interpreter exclusive lock for local news files."""
import os
from contextlib import contextmanager

@contextmanager
def locked(path):
    try:
        os.mkdir(path)
    except OSError:
        yield False
        return
    try:
        yield True
    finally:
        os.rmdir(path)
