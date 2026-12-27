"""Small profile-owned JSON lists. Writers serialize the full read/change/replace."""
import json
import math
import os
import tempfile
import time
from contextlib import contextmanager

from .news_lock import locked


@contextmanager
def _exclusive(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for attempt in range(51):
        with locked(path + ".rows") as acquired:
            if acquired:
                yield
                return
        if attempt < 50:
            time.sleep(.02)
    raise OSError("Seznam je zaneprázdněný. Zkus akci znovu.")


def _finite_number(token):
    # Reject both non-standard JSON constants and overflowing exponents.
    number = float(token)
    if not math.isfinite(number):
        raise ValueError("Neplatná číselná hodnota profilu.")
    return number


def _read(path):
    if os.path.islink(path):
        raise OSError("Neplatná cesta seznamu.")
    with open(path, encoding="utf-8") as stream:
        rows = json.load(stream, parse_float=_finite_number, parse_constant=_finite_number)
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("Poškozený seznam.")
    return rows


def _write(path, rows):
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("Neplatný seznam.")
    fd, temp = tempfile.mkstemp(prefix=".hk-list-",dir=os.path.dirname(path))
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as stream:
            json.dump(rows,stream,ensure_ascii=False,allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def _current(path):
    try:
        return _read(path)
    except FileNotFoundError:
        # Never resurrect a deliberately removed list.
        return []
    except (ValueError, RecursionError):
        # Keep the original bytes for manual recovery. A broken or missing
        # mirror must never turn a corrupt primary into an empty list.
        try:
            rows = _read(path+".good")
        except (OSError,ValueError,RecursionError) as exc:
            raise ValueError("Seznam nelze načíst. Původní soubor zůstal zachován.") from exc
        with open(path,"rb") as src:
            damaged = src.read()
        fd, copy = tempfile.mkstemp(prefix=os.path.basename(path)+".damaged-",dir=os.path.dirname(path))
        with os.fdopen(fd,"wb") as stream:
            stream.write(damaged)
            stream.flush()
            os.fsync(stream.fileno())
        _write(path,rows)
        return rows


def read(path):
    path = os.fspath(path)
    try:
        return _read(path)
    except FileNotFoundError:
        return []
    except (ValueError, RecursionError):
        with _exclusive(path):
            return _current(path)


def edit(path, change, limit=None):
    """None from change rejects a stale edit. Never overwrite unrelated rows."""
    path = os.fspath(path)
    with _exclusive(path):
        rows = _current(path)
        updated = change(rows)
        if updated is None:
            return False
        if limit is not None:
            updated = updated[:limit]
        _write(path,updated)
        try:
            _write(path+".good",updated)
        except OSError:
            # Do not restore an outdated copy after a successful deletion.
            try:
                os.unlink(path+".good")
            except FileNotFoundError:
                pass
        return True
