"""Per-profile SQLite storage during the JSON-compatible rollout.

Call under profile_rows' list lock. The legacy file is the commit boundary
until all supported releases understand SQLite. Do not revive deleted lists.
"""
from contextlib import closing
import hashlib
import json
import os
import re
import stat
import sqlite3
import tempfile

FILES = frozenset(("history.json", "mylist.json", "watched.json",
                   "progress.json", "completed.json"))
DATABASE = "hk-profile-v1.sqlite"
BACKUP = ".before-sqlite-v1"
SCHEMA = 1


def _initial(path, raw, sync):
    target = path + BACKUP
    if os.path.lexists(target):
        if os.path.islink(target) or not os.path.isfile(target):
            raise OSError("Invalid snapshot path")
        return
    name = os.path.basename(path)
    prefix = ".hk-snapshot-" + name + "-" if name in ("history.json", "watched.json") else ".hk-snapshot-"
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=prefix)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        with open(tmp, "rb") as stream:
            if stream.read() != raw:
                raise OSError("Snapshot verification failed")
        os.replace(tmp, target)
        sync(target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


_encoder = json.JSONEncoder(ensure_ascii=False, allow_nan=False)


def _encode(rows):
    return _encoder.encode(rows).encode("utf-8")


def _schema(db):
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version == SCHEMA:
        return
    if version:
        raise ValueError("Unsupported profile database version")
    db.execute("BEGIN IMMEDIATE")
    if db.execute("PRAGMA user_version").fetchone()[0] == 0:
        db.execute("CREATE TABLE lists (name TEXT PRIMARY KEY, digest BLOB NOT NULL)")
        db.execute("""CREATE TABLE entries (
            name TEXT NOT NULL, position INTEGER NOT NULL, payload TEXT NOT NULL,
            PRIMARY KEY(name, position)) WITHOUT ROWID""")
        db.execute("PRAGMA user_version=1")
    db.commit()


def _load(db, name, raw=False):
    value = db.execute("SELECT group_concat(payload, ', ') FROM "
                       "(SELECT payload FROM entries WHERE name=? ORDER BY position)",(name,)).fetchone()[0]
    data = "[" + (value or "") + "]"
    return data.encode("utf-8") if raw else json.loads(data)


def _sync_lists(records, sync):
    """Import validated lists, keeping paired completion updates atomic."""
    folder = os.path.dirname(records[0][0])
    filename = os.path.join(folder, DATABASE)
    if os.path.islink(filename):
        raise OSError("Invalid database path")
    batch = []
    for path, rows in records:
        name = os.path.basename(path)
        if name not in FILES or os.path.dirname(path) != folder or os.path.islink(path):
            raise ValueError("Invalid profile list")
        if rows is None:
            batch.append((name, None, None, None))
            continue
        if not os.path.lexists(path):
            raise OSError("Missing profile list")
        if not os.path.lexists(path + BACKUP):
            with open(path, "rb") as stream:
                raw = stream.read()
            if _encode(json.loads(raw)) != _encode(rows):
                raise ValueError("Profile changed")
            _initial(path, raw, sync)
        texts = list(map(_encoder.encode, rows))
        payload = ("[" + ", ".join(texts) + "]").encode("utf-8")
        batch.append((name, payload, rows, texts))
    if not os.path.exists(filename) and all(r is None for _, _, r, _ in batch):
        return [[] for _ in batch]
    with closing(sqlite3.connect(filename, timeout=.35)) as db, db:
        _schema(db)
        db.execute("PRAGMA secure_delete=ON")
        db.execute("BEGIN IMMEDIATE")
        result = []
        for name, payload, rows, texts in batch:
            digest = hashlib.sha256(payload).digest() if rows is not None else None
            previous = db.execute("SELECT digest FROM lists WHERE name=?", (name,)).fetchone()
            if previous == (digest,) and rows is not None:
                try:
                    current = _load(db, name)
                    if _encode(current) == payload:
                        result.append(current)
                        continue
                except (TypeError, ValueError):
                    pass
            if rows is None:
                db.execute("DELETE FROM entries WHERE name=?", (name,))
                db.execute("DELETE FROM lists WHERE name=?", (name,))
                result.append([])
                continue
            # A playback tick usually changes one row, not the whole list.
            before = dict(db.execute("SELECT position,payload FROM entries WHERE name=?", (name,)))
            db.execute("DELETE FROM entries WHERE name=? AND (position<0 OR position>=?)",(name,len(rows)))
            changed = ((name,i,text) for i,text in enumerate(texts)
                       if before.get(i) != text)
            db.executemany("INSERT OR REPLACE INTO entries VALUES(?,?,?)",changed)
            db.execute("INSERT OR REPLACE INTO lists VALUES(?,?)", (name,digest))
            if _load(db,name,raw=True) != payload:
                raise ValueError("Profile migration mismatch")
            result.append(rows)
        return result


def _read_matching(path, number):
    """Fast path for legacy JSON written by HK. Verify exact bytes before use."""
    name = os.path.basename(path)
    filename = os.path.join(os.path.dirname(path), DATABASE)
    if (name not in FILES or os.path.islink(path) or os.path.islink(filename)
            or not os.path.isfile(filename) or not os.path.isfile(path + BACKUP)):
        return None
    with closing(sqlite3.connect(filename, timeout=.1)) as db:
        if db.execute("PRAGMA user_version").fetchone()[0] != SCHEMA:
            return None
        row = db.execute("""SELECT digest,
            (SELECT group_concat(payload, ', ') FROM
                (SELECT payload FROM entries WHERE name=? ORDER BY position))
            FROM lists WHERE name=?""", (name,name)).fetchone()
    if not row:
        return None
    raw = ("[" + (row[1] or "") + "]").encode("utf-8")
    if hashlib.sha256(raw).digest() != row[0]:
        return None
    with open(path,"rb") as stream:
        if stream.read(len(raw)+1) != raw:
            return None
    return json.loads(raw, parse_float=number, parse_constant=number)
def _owned(filename):
    marker = filename + ".owner"
    if os.path.islink(marker) or not os.path.isfile(marker):
        return False
    with open(marker, "rb") as stream:
        return stream.read(32) == b"HK-profile-v1"


def _repair(filename, sync):
    # All HK database readers and writers hold the same OS lock here.
    from .profile_rows import _read
    folder = os.path.dirname(filename)
    if not _owned(filename) or os.path.islink(filename):
        return False
    if any(os.path.lexists(filename+s) for s in ("-wal","-shm","-journal")):
        return False
    with open(filename,"rb") as stream:
        header = stream.read(100)
    if header.startswith(b"SQLite format 3") and int.from_bytes(header[60:64],"big") != SCHEMA:
        return False
    if os.path.lexists(os.path.join(folder,".hk-completion.json")):
        return False
    with tempfile.TemporaryDirectory(prefix=".hk-profile-rebuild-", dir=folder) as temp:
        target = os.path.join(temp,DATABASE)
        with closing(sqlite3.connect(target)) as db, db:
            _schema(db)
            for name in sorted(FILES):
                path = os.path.join(folder,name)
                try:
                    rows = _read(path)
                except FileNotFoundError:
                    continue
                db.execute("INSERT INTO lists VALUES(?,?)",(name,hashlib.sha256(_encode(rows)).digest()))
                db.executemany("INSERT INTO entries VALUES(?,?,?)",
                    ((name,i,_encode(row).decode()) for i,row in enumerate(rows)))
                if _load(db,name) != rows:
                    raise ValueError("Invalid rebuilt list")
        with closing(sqlite3.connect(target)) as db:
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                return False
        # JSON is authoritative (including absent lists). The corrupt SQL
        # image is only a mirror: keep it in place until the replacement has
        # passed integrity and row checks. A failed atomic replace leaves it
        # untouched; a successful replace needs no raw, private-data backup.
        os.replace(target,filename)
        sync(filename)
        return True


def _remove_rebuild(stage):
    # Pin the directory on POSIX. A path exchanged for a symlink between
    # discovery and cleanup must never redirect unlinks to another profile.
    allowed = {DATABASE+s for s in ("", "-journal", "-wal", "-shm")}
    fd = None
    try:
        info = os.lstat(stage)
        if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            return False
        if os.scandir in os.supports_fd and hasattr(os, "O_NOFOLLOW"):
            fd = os.open(stage, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            if not os.path.samestat(info, os.fstat(fd)):
                return False
        with os.scandir(fd if fd is not None else stage) as entries:
            children = list(entries)
            for entry in children:
                child = entry.stat(follow_symlinks=False)
                if entry.name not in allowed or not stat.S_ISREG(child.st_mode) or child.st_nlink != 1:
                    return False
        for entry in children:
            if fd is not None:
                os.unlink(entry.name, dir_fd=fd)
            elif os.path.samestat(info, os.lstat(stage)):
                os.unlink(entry.path)
        if not os.path.samestat(info, os.lstat(stage)):
            return False
        os.rmdir(stage)
        return True
    except OSError:
        # A busy stage must not block cleanup of other interrupted rebuilds.
        return False
    finally:
        if fd is not None:
            os.close(fd)


def _prune_legacy_quarantines(filename, sync):
    # Old 0.6.0 development builds produced raw mirrors after verified
    # reconstruction. Only discard these app-owned derivatives when the
    # canonical lists can still be validated; never touch arbitrary files,
    # links, unknown DBs, migration snapshots or a pending recovery journal.
    from .profile_rows import _read
    folder = os.path.dirname(filename)
    try:
        if not _owned(filename) or os.path.lexists(os.path.join(folder, ".hk-completion.json")):
            return
        with os.scandir(folder) as entries:
            candidates = []
            staging = []
            for entry in entries:
                if re.fullmatch(r"\.hk-quarantine-[a-z0-9_]{8}", entry.name):
                    candidates.append(entry.path)
                elif (re.fullmatch(r"\.hk-profile-rebuild-[a-z0-9_]{8}", entry.name)
                      and entry.is_dir(follow_symlinks=False)):
                    staging.append(entry.path)
        if not candidates and not staging:
            return
        for name in FILES:
            try:
                _read(os.path.join(folder, name))
            except FileNotFoundError:
                # The JSON contract treats missing lists as deleted.
                continue
        removed = False
        for path in candidates:
            try:
                info = os.lstat(path)
                if stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                    os.unlink(path)
                    removed = True
            except FileNotFoundError:
                pass
        # A forced exit before atomic replacement leaves a staging DB.
        # Only recognizable HK staging directories are considered. Honor
        # unexpected content, symlinks and hardlinks rather than removing
        # recursively. The shared maintenance lock excludes active HK repair.
        for stage in staging:
            if _remove_rebuild(stage):
                removed = True
        if removed:
            sync(filename)
    except (OSError, ValueError, RecursionError):
        # If canonical data is unhealthy or storage unavailable, do not
        # destroy recovery material. Retry on future history access.
        return


def sync_lists(records, sync):
    import time
    from .news_lock import locked
    filename = os.path.join(os.path.dirname(records[0][0]),DATABASE)
    deadline = time.monotonic() + .5
    while True:
        with locked(filename+".maintenance") as acquired:
            if acquired:
                try:
                    result = _sync_lists(records,sync)
                except sqlite3.DatabaseError as exc:
                    code = getattr(exc,"sqlite_errorcode",0) & 255
                    if code not in (11,26) and str(exc) not in (
                            "file is not a database","database disk image is malformed"):
                        raise
                    if not _repair(filename,sync):
                        raise
                    result = _sync_lists(records,sync)
                marker = filename+".owner"
                if os.path.isfile(filename) and not os.path.lexists(marker):
                    with open(marker,"xb") as out:
                        out.write(b"HK-profile-v1")
                if any(os.path.basename(path) in ("history.json", "watched.json")
                       for path, _ in records):
                    _prune_legacy_quarantines(filename, sync)
                return result
        if time.monotonic() >= deadline:
            raise OSError("Profile database busy")
        time.sleep(.005)


def read_matching(path, number):
    from .news_lock import locked
    filename = os.path.join(os.path.dirname(path),DATABASE)
    with locked(filename+".maintenance") as acquired:
        if acquired:
            rows = _read_matching(path,number)
            # A partial deletion needs the same retry as a full clear.
            if rows is not None and os.path.basename(path) in ("history.json", "watched.json"):
                from .profile_rows import _sync_dir
                _prune_legacy_quarantines(filename, _sync_dir)
            return rows
    return None

