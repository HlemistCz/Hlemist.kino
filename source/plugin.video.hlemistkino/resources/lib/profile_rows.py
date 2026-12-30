"""Small profile-owned JSON lists, including crash-recoverable playback moves."""
import json
import math
import os
import re
import stat
import tempfile
import time
from contextlib import contextmanager, ExitStack

from .news_lock import locked, LockBusy

_PAIR = ('progress.json', 'completed.json')
_JOURNAL = '.hk-completion.json'


def _pair_paths(path):
    if os.path.basename(path) not in _PAIR:
        return None
    folder = os.path.dirname(path)
    return tuple(os.path.join(folder, name) for name in _PAIR)


@contextmanager
def _wait_lock(path, deadline):
    while True:
        with locked(path) as acquired:
            if acquired:
                yield
                return
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise LockBusy('Seznam je zaneprázdněný. Zkus akci znovu.')
        time.sleep(min(.003, remaining))


@contextmanager
def _exclusive(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pair = _pair_paths(path)
    primary = (pair[0] + '.completion' if pair else path) + '.rows'
    # Reserve the next turn while waiting for the current writer. Release
    # the turn lock before doing I/O so a burst writer cannot immediately
    # reclaim the primary ahead of the process that reserved it.
    deadline = time.monotonic() + 4.0
    with ExitStack() as held:
        with _wait_lock(primary + '.turn', deadline):
            held.enter_context(_wait_lock(primary, deadline))
        _prune_interrupted_history(path)
        yield


def _finite_number(token):
    number = float(token)
    if not math.isfinite(number):
        raise ValueError('Neplatná číselná hodnota profilu.')
    return number


def _valid(rows):
    return isinstance(rows, list) and all(isinstance(row, dict) for row in rows)


def _read(path):
    if os.path.islink(path):
        raise OSError('Neplatná cesta seznamu.')
    with open(path, encoding='utf-8') as stream:
        rows = json.load(stream, parse_float=_finite_number, parse_constant=_finite_number)
    if not _valid(rows):
        raise ValueError('Poškozený seznam.')
    return rows


def _sync_dir(path):
    # Directory fsync is required for rename persistence on POSIX where supported.
    if os.name == 'nt':
        return
    try:
        fd = os.open(os.path.dirname(path), os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def _history_stage_prefix(path):
    name = os.path.basename(path)
    for private in ('history.json', 'watched.json'):
        if name in (private, private + '.good', private + '.before-sqlite-v1'):
            return '.hk-list-' + name + '-'
    return '.hk-list-'


def _prune_interrupted_history(path):
    # Called only under this list's exclusive lock. Old generic temporary
    # files cannot be safely attributed to a specific list; leave those alone.
    name = os.path.basename(path)
    if name not in ('history.json', 'watched.json'):
        return
    folder = os.path.dirname(path)
    prefixes = (_history_stage_prefix(path), _history_stage_prefix(path + '.good'),
                _history_stage_prefix(path + '.before-sqlite-v1'), '.hk-snapshot-' + name + '-')
    pattern = re.compile('(?:' + '|'.join(map(re.escape, prefixes)) + ')[a-z0-9_]{8}')
    try:
        with os.scandir(folder) as entries:
            candidates = [e.path for e in entries if pattern.fullmatch(e.name)]
        if not candidates:
            return
        # An absent primary means no committed data. A damaged primary may
        # still need manual recovery, so preserve any staging files then.
        try:
            _read(path)
        except FileNotFoundError:
            pass
        removed = False
        for candidate in candidates:
            try:
                info = os.lstat(candidate)
                if stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                    os.unlink(candidate)
                    removed = True
            except FileNotFoundError:
                pass
        if removed:
            _sync_dir(path)
    except (OSError, ValueError, RecursionError):
        return


def _write(path, rows):
    if not _valid(rows):
        raise ValueError('Neplatný seznam.')
    fd, temp = tempfile.mkstemp(prefix=_history_stage_prefix(path), dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(rows, stream, ensure_ascii=False, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
        _sync_dir(path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def _anchored(path):
    # A previous HK may replace the primary without touching .good. A hardlink
    # pins its original inode, preventing inode reuse from validating old data.
    anchor = path + '.anchor'
    try:
        return (not os.path.islink(path) and not os.path.islink(anchor)
                and os.path.samefile(path, anchor))
    except OSError:
        return False


def _mirror(path, rows):
    anchor = path + '.anchor'
    # Remove old provenance before rewriting the independent mirror. Even a
    # crash between these operations must never leave a stale trusted mirror.
    try:
        os.unlink(anchor)
    except FileNotFoundError:
        pass
    except OSError:
        # Primary is already committed and has a fresh inode. The old anchor
        # cannot validate it; leave the untrusted mirror untouched.
        return
    _sync_dir(path)
    try:
        _write(path + '.good', rows)
        os.link(path, anchor)
        _sync_dir(path)
    except OSError:
        # Filesystems without hardlinks are supported for ordinary reads/writes,
        # but cannot safely auto-recover a corrupt primary across downgrades.
        pass


def _prune_history(path, rows):
    # Retain only migration entries still present after a deletion, including
    # changes made by an older release. Never add new searches to the snapshot.
    if os.path.basename(path) not in ("history.json","watched.json"):
        return
    target = path + ".before-sqlite-v1"
    if not os.path.lexists(target):
        return
    # The migration copy is secondary. Its contents cannot be used to
    # reconstruct the current history, nor may it block the primary list.
    try:
        if os.path.islink(target) or not os.path.isfile(target):
            return
        try:
            old = _read(target)
        except (ValueError, RecursionError):
            # A malformed copy cannot be pruned reliably. Keep no private
            # fragments and never copy newer searches into the old snapshot.
            _write(target, [])
            return
        kept = [entry for entry in old if entry in rows]
        if kept != old:
            _write(target, kept)
    except (OSError, ValueError, RecursionError) as exc:
        # Retry pruning on the next access, even on the SQLite fast path.
        import logging
        logging.getLogger(__name__).warning("HK history snapshot unavailable: %s", type(exc).__name__)


def _set(path, rows):
    _prune_history(path, rows)
    _write(path, rows)
    _mirror(path, rows)


def _current(path, refresh=False):
    try:
        rows = _read(path)
    except FileNotFoundError:
        # Never resurrect a deliberately removed list.
        return []
    except (ValueError, RecursionError):
        try:
            if not _anchored(path):
                raise ValueError('Záloha nemá ověřený původ.')
            rows = _read(path + '.good')
        except (OSError, ValueError, RecursionError) as exc:
            raise ValueError('Seznam nelze načíst. Původní soubor zůstal zachován.') from exc
        with open(path, 'rb') as src:
            damaged = src.read()
        fd, copy = tempfile.mkstemp(prefix=os.path.basename(path) + '.damaged-', dir=os.path.dirname(path))
        with os.fdopen(fd, 'wb') as stream:
            stream.write(damaged)
            stream.flush()
            os.fsync(stream.fileno())
        _set(path, rows)
        return rows
    if refresh and not _anchored(path):
        # No hardlinks on some volumes. Avoid re-writing identical data.
        # Equality is never accepted as proof for recovery of damaged lists.
        if not os.path.lexists(path + '.anchor') and os.path.isfile(path + '.good'):
            try:
                if _read(path + '.good') == rows:
                    return rows
            except (OSError, ValueError, RecursionError):
                pass
        # Includes first use after upgrading an old version. Establish a mirror
        # from the valid CURRENT primary, never from unproven .good.
        try:
            _mirror(path, rows)
        except OSError:
            pass
    return rows


def _journal(path):
    pair = _pair_paths(path)
    if not pair:
        return None
    journal = os.path.join(os.path.dirname(path), _JOURNAL)
    try:
        records = _read(journal)
    except FileNotFoundError:
        return None
    if len(records) != 1:
        raise ValueError('Neplatný záznam dokončení.')
    rec = records[0]
    if rec.get('schema') != 1 or any(not _valid(rec.get(k)) for k in ('old_progress', 'old_completed', 'progress', 'completed')):
        raise ValueError('Neplatný záznam dokončení.')
    # The old stable release does not understand journals. Do not overwrite any
    # changes it may have made after a pending beta completion.
    for i, current_path in enumerate(pair):
        key = 'progress' if i == 0 else 'completed'
        try:
            current = _read(current_path)
        except FileNotFoundError:
            current = []
        if current not in (rec['old_' + key], rec[key]):
            raise ValueError('Změněný profil s nedokončeným přenosem. Data zůstala zachována.')
    return journal, pair, rec


def _database(records):
    # A missing SQLite module, full disk or incompatible schema must not
    # invalidate a committed JSON change. Retry on next access.
    try:
        from . import profile_db
        if all(os.path.basename(p) in profile_db.FILES for p, _ in records):
            return profile_db.sync_lists(records, _sync_dir)
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("HK profile SQLite fallback: %s", type(exc).__name__)
    return [rows if rows is not None else [] for _, rows in records]


def _snapshot(path):
    try:
        os.lstat(path)
    except FileNotFoundError:
        _prune_history(path, [])
        return None
    rows = _current(path, refresh=True)
    _prune_history(path, rows)
    return rows


def _profile_list(path):
    if _anchored(path):
        try:
            from .profile_db import read_matching
            rows = read_matching(path, _finite_number)
            if _valid(rows):
                _prune_history(path, rows)
                return rows
        except Exception:
            # Slow path validates JSON and retries the import.
            pass
    return _database([(path, _snapshot(path))])[0]


def _recover(path):
    """Materialize committed transaction, or return its logical state if blocked."""
    pending = _journal(path)
    if not pending:
        return None
    journal, pair, rec = pending
    try:
        # Never publish a duplicate on disk: remove progress before adding to
        # completed. The durable journal is authoritative in the intermediate state.
        for p, k in zip(pair, ('progress', 'completed')):
            _set(p, rec[k])
        _database(list(zip(pair, (rec["progress"], rec["completed"]))))
        os.unlink(journal)
        _sync_dir(journal)
        return None
    except OSError:
        return rec


def read(path):
    path = os.fspath(path)
    with _exclusive(path):
        pending = _recover(path)
        if pending is not None:
            return pending['progress' if os.path.basename(path) == _PAIR[0] else 'completed']
        return _profile_list(path)


def edit(path, change, limit=None):
    """None from change rejects a stale edit. Never overwrite unrelated rows."""
    path = os.fspath(path)
    with _exclusive(path):
        if _recover(path) is not None:
            raise OSError('Dokončení zatím nelze uložit. Zkus akci znovu.')
        rows = _profile_list(path)
        updated = change(rows)
        if updated is None:
            return False
        if limit is not None:
            updated = updated[:limit]
        _set(path, updated)
        _database([(path, updated)])
        return True


def complete(progress_path, original, entry, same_item, limit=150):
    """Commit a playback move as one transaction, then materialize legacy files."""
    progress_path = os.fspath(progress_path)
    pair = _pair_paths(progress_path)
    if not pair or pair[0] != progress_path:
        raise ValueError('Neplatná cesta dokončení.')
    with _exclusive(progress_path):
        if _recover(progress_path) is not None:
            raise OSError('Předchozí dokončení zatím nelze uložit.')
        progress, completed = _database([(p, _snapshot(p)) for p in pair])
        if original not in progress:
            return False
        rec = {'schema': 1, 'old_progress': progress, 'old_completed': completed,
               'progress': [r for r in progress if r != original][:limit],
               'completed': [entry] + [e for e in completed if not same_item(e, entry)]}
        _write(os.path.join(os.path.dirname(progress_path), _JOURNAL), [rec])
        _recover(progress_path)
        return True


def edit_playback(progress_path, change):
    """Apply a manual state change atomically using the existing recovery journal."""
    progress_path = os.fspath(progress_path)
    pair = _pair_paths(progress_path)
    if not pair or pair[0] != progress_path:
        raise ValueError('Neplatná cesta sledování.')
    with _exclusive(progress_path):
        if _recover(progress_path) is not None:
            raise OSError('Předchozí změnu zatím nelze uložit.')
        progress, completed = _database([(p, _snapshot(p)) for p in pair])
        new_progress, new_completed = change(progress, completed)
        if not _valid(new_progress) or not _valid(new_completed):
            raise ValueError('Neplatný stav sledování.')
        if (new_progress, new_completed) == (progress, completed):
            return True
        rec = {'schema': 1, 'old_progress': progress, 'old_completed': completed,
               'progress': new_progress, 'completed': new_completed}
        _write(os.path.join(os.path.dirname(progress_path), _JOURNAL), [rec])
        _recover(progress_path)
        return True


def playback_snapshot(folder, preserve_absence=False):
    """Return both materialized playback lists under their shared lock.

    Raise if a transaction cannot be flushed; a raw snapshot would be incomplete.
    """
    path = os.path.join(os.fspath(folder), _PAIR[0])
    if not os.path.isdir(folder):
        return (None, None) if preserve_absence else ([], [])
    with _exclusive(path):
        if _recover(path) is not None:
            raise OSError('Zálohu nelze vytvořit během nedokončeného přesunu.')
        pair = _pair_paths(path)
        return tuple(None if preserve_absence and not os.path.lexists(p)
                     else _current(p, refresh=True) for p in pair)
