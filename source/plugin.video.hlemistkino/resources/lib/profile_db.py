"""Per-profile SQLite storage during the JSON-compatible rollout.

Call under profile_rows' list lock. The legacy file is the commit boundary
until all supported releases understand SQLite. Do not revive deleted lists.
"""
from contextlib import closing
import hashlib
import json
import os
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
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".hk-snapshot-")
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


def _encode(rows):
    return json.dumps(rows, ensure_ascii=False, allow_nan=False).encode("utf-8")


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


def _load(db, name):
    return [json.loads(row[0]) for row in db.execute(
        "SELECT payload FROM entries WHERE name=? ORDER BY position", (name,))]


def sync_lists(records, sync):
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
            batch.append((name, None, None))
            continue
        if not os.path.lexists(path):
            raise OSError("Missing profile list")
        if not os.path.lexists(path + BACKUP):
            with open(path, "rb") as stream:
                raw = stream.read()
            if _encode(json.loads(raw)) != _encode(rows):
                raise ValueError("Profile changed")
            _initial(path, raw, sync)
        payload = _encode(rows)
        batch.append((name, payload, rows))
    if not os.path.exists(filename) and all(r is None for _, _, r in batch):
        return [[] for _ in batch]
    with closing(sqlite3.connect(filename, timeout=.35)) as db, db:
        _schema(db)
        db.execute("BEGIN IMMEDIATE")
        result = []
        for name, payload, rows in batch:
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
            db.execute("DELETE FROM entries WHERE name=?", (name,))
            db.execute("DELETE FROM lists WHERE name=?", (name,))
            if rows is None:
                result.append([])
                continue
            db.executemany("INSERT INTO entries VALUES(?,?,?)",
                           ((name, i, _encode(row).decode("utf-8")) for i,row in enumerate(rows)))
            db.execute("INSERT INTO lists VALUES(?,?)", (name,digest))
            current = _load(db,name)
            if _encode(current) != payload:
                raise ValueError("Profile migration mismatch")
            result.append(current)
        return result


def read_matching(path, number):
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
