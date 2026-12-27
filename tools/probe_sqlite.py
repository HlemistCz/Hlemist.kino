"""Development only. Build a disposable SQLite snapshot from a closed probe.json.
Run python tests/test_probe_sqlite.py from repository root. No Kodi startup hook.
The original remains authoritative. Never promote the snapshot to a live store.
"""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source/plugin.video.hlemistkino"))
from resources.lib.cache_io import prune

TTL = 30 * 86400
LIMIT = 2000


def lookup(db, key, now):
    row = db.execute("SELECT payload FROM probe WHERE k=? AND stamp>? AND stamp<=?",
                     (key, now - TTL, now)).fetchone()
    return json.loads(row[0]) if row else None


def snapshot(source, destination, now=None):
    """Use a new private directory. On failure retain backup for inspection."""
    now = time.time() if now is None else now
    raw = Path(source).read_bytes()
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Invalid probe cache")
    expected = prune(data, TTL, LIMIT, now)
    folder = Path(destination)
    folder.mkdir(mode=0o700)
    backup = folder / "probe.json.bak"
    backup.write_bytes(raw)
    if backup.read_bytes() != raw:
        raise IOError("Backup mismatch")
    temp = folder / "building.db"
    with closing(sqlite3.connect(str(temp))) as db, db:
        db.execute("BEGIN")
        db.execute("CREATE TABLE probe(k TEXT PRIMARY KEY, stamp REAL NOT NULL, payload TEXT NOT NULL)")
        db.executemany("INSERT INTO probe VALUES(?,?,?)",
                       ((k, v["t"], json.dumps(v, ensure_ascii=False, allow_nan=False))
                        for k, v in expected.items()))
        db.execute("PRAGMA user_version=1")
    with closing(sqlite3.connect(str(temp))) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise IOError("Integrity check failed")
        if db.execute("SELECT count(*) FROM probe").fetchone()[0] != len(expected):
            raise IOError("Count mismatch")
        if any(lookup(db, k, now) != v for k, v in expected.items()):
            raise IOError("Record mismatch")
    if Path(source).read_bytes() != raw:
        raise IOError("Source changed during snapshot")
    return temp.rename(folder / "probe.db")
