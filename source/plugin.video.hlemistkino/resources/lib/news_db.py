"""Disposable, per-viewer movie search cache. Never store HTTP URLs or credentials."""
import hashlib
import json
import os
import re
import sqlite3
import tempfile
import time
from contextlib import closing
from functools import wraps

from .news_lock import locked

TTL = 86400
LIMIT = 500
PATTERNS = {"WebShare": r"webshare://[a-zA-Z0-9_-]+",
            "HellSpy": r"hellspy://[0-9]+/[a-zA-Z0-9_-]+"}
CACHE = "news-cache-v1.sqlite"
OWNER = b"HK-news-v1"


def _cache_version(db, path):
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version not in (0, 1):
        return None
    # Adopt readable v0/v1 caches, never mark an unrelated database for repair.
    if os.path.basename(path) == CACHE and not os.path.lexists(path + ".owner"):
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not tables.issubset({"hits", "discoveries", "request_clock"}):
            return None
        with open(path + ".owner", "xb") as marker:
            marker.write(OWNER)
    return version


def _repairable(path, exc):
    code = getattr(exc, "sqlite_errorcode", 0) & 255
    if code not in (11, 26) and (code or str(exc) not in (
            "file is not a database", "database disk image is malformed")):
        return False
    marker = path + ".owner"
    if (os.path.islink(marker) or not os.path.isfile(marker)
            or any(os.path.lexists(path + s) for s in ("-wal", "-shm", "-journal"))):
        return False
    with open(marker, "rb") as stream:
        if stream.read(32) != OWNER:
            return False
    with open(path, "rb") as stream:
        header = stream.read(100)
    return (not header.startswith(b"SQLite format 3")
            or int.from_bytes(header[60:64], "big") in (0, 1))


def _rebuild(path, operation, args, kwargs):
    # Replay once on a fresh file. Keep the original on any I/O failure.
    with tempfile.TemporaryDirectory(dir=os.path.dirname(path) or ".") as tmp:
        target = os.path.join(tmp, "replacement.sqlite")
        result = operation(target, *args, **kwargs)
        with closing(sqlite3.connect(target)) as db:
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise OSError("Invalid replacement cache")
        os.replace(target, path)
        return result


def _with_recovery(operation):
    """Serialize all HK cache access, including readers, during atomic replacement."""
    @wraps(operation)
    def run(path, *args, **kwargs):
        path = os.fspath(path)
        # All callers must serialize writes, even a caller using an
        # alternate cache filename. Automatic destructive recovery remains
        # restricted to the canonical, owner-marked cache.
        owned_name = os.path.basename(path) == CACHE
        deadline = time.monotonic() + 1.0
        while True:
            with locked(path + ".maintenance") as acquired:
                if acquired:
                    if owned_name and os.path.lexists(path) and (os.path.islink(path) or not os.path.isfile(path)
                                                                 or os.stat(path).st_nlink != 1):
                        raise OSError("Invalid news cache path")
                    try:
                        return operation(path, *args, **kwargs)
                    except sqlite3.DatabaseError as exc:
                        if not owned_name or not _repairable(path, exc):
                            raise
                        return _rebuild(path, operation, args, kwargs)
            if time.monotonic() >= deadline:
                raise OSError("News cache busy")
            time.sleep(.005)
    return run


def valid_cache_text(value):
    """Only Unicode scalar text that can reach SQLite and Kodi URLs."""
    return isinstance(value, str) and not re.search(r"[\x00\ud800-\udfff]", value)


def clean(row):
    if not isinstance(row, dict) or row.get("protected") or row.get("uncertain_movie"):
        return None
    source = row.get("source")
    url = row.get("url")
    if not isinstance(source, str) or source not in PATTERNS or not isinstance(url, str):
        return None
    if not re.fullmatch(PATTERNS[source], url) or len(url)>250:
        return None
    name = row.get("name")
    if not valid_cache_text(name) or not name.strip() or len(name)>512:
        return None
    out = dict(name=name, source=source, url=url)
    for k in ("size","duration","resolution","quality"):
        v = row.get(k)
        if (valid_cache_text(v) or type(v) is int) and len(str(v))<64:
            out[k] = v
    tags = row.get("tags")
    out["tags"] = [t for t in tags[:20] if valid_cache_text(t) and len(t)<64] if isinstance(tags,list) else []
    return out


def _account(settings, prefix):
    user = settings.get(prefix+"_user") or ""
    if user:
        return ["user",user]
    token = settings.get(prefix+"_token") or ""
    return ["session",token] if token else ["anonymous"]


def _accept(db, key, started, previous):
    # Keep a bounded high-water mark even after a successful empty response.
    db.execute("CREATE TABLE IF NOT EXISTS request_clock (k TEXT PRIMARY KEY, started REAL NOT NULL)")
    db.execute("DELETE FROM request_clock WHERE started<=?",(started-TTL,))
    old = db.execute("SELECT started FROM request_clock WHERE k=?",(key,)).fetchone()
    if any(row and isinstance(row[0], (int, float)) and row[0] > started
           for row in (old, previous)):
        return False
    db.execute("INSERT OR REPLACE INTO request_clock VALUES(?,?)",(key,started))
    return True


def _decode(raw):
    try:
        data = json.loads(raw)
        return data[:20] if isinstance(data,list) else []
    except (ValueError,TypeError,RecursionError):
        return []


@_with_recovery
def reconcile(path, movie, settings, rows, errors, now=None):
    """Only restore failed providers. Successful empty searches invalidate old results."""
    now = time.time() if now is None else now
    if not re.fullmatch(r"[0-9]+(?::[0-9]+:[0-9]+)?", str(movie)):
        return rows
    with closing(sqlite3.connect(path, timeout=0.25)) as db, db:
        version = _cache_version(db, path)
        if version is None:
            return rows
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS hits (k TEXT PRIMARY KEY, stamp INTEGER NOT NULL, payload TEXT NOT NULL)")
        if not version:
            db.execute("CREATE INDEX IF NOT EXISTS expiry ON hits(stamp)")
            db.execute("PRAGMA user_version=1")
        db.execute("DELETE FROM hits WHERE stamp<=?", (now-TTL,))
        result = list(rows)
        for source in PATTERNS:
            prefix = source.lower()
            if settings.get(prefix+"_enabled") != "true":
                continue
            account = _account(settings, prefix)
            key = hashlib.sha256(json.dumps([source, account, str(movie)]).encode()).hexdigest()
            current = [r for r in rows if r.get("source")==source]
            if any(str(e).startswith(source+":") for e in errors):
                if current:
                    continue
                hit = db.execute("SELECT stamp,CAST(payload AS BLOB) FROM hits WHERE k=? AND stamp<=?",(key,now)).fetchone()
                if hit:
                    for raw in _decode(hit[1]):
                        item = clean(raw)
                        if item and item["source"] == source:
                            result.append(dict(item, cached_at=hit[0]))
                continue
            previous = db.execute("SELECT stamp FROM hits WHERE k=?",(key,)).fetchone()
            if not _accept(db,"hit:"+key,now,previous):
                continue
            usable = [x for x in map(clean,current) if x][:20]
            if usable:
                db.execute("INSERT OR REPLACE INTO hits VALUES(?,?,?)",
                           (key,now,json.dumps(usable,ensure_ascii=False)))
            else:
                db.execute("DELETE FROM hits WHERE k=?", (key,))
        db.execute("DELETE FROM hits WHERE k IN (SELECT k FROM hits ORDER BY stamp DESC,rowid DESC LIMIT -1 OFFSET ?)",(LIMIT,))
        return result

SOURCES = ("FastShare", "WebShare", "HellSpy")
FIELDS = ("section","q","name","title","original_title","year","strict","tmdb_id",
          "show_tmdb_id","show_name","search_name","show_year","season","episode",
          "episode_title","absolute_episode","region")


def identity(p):
    if p.get("section") == "movies" and p.get("strict") == "1":
        parts = [p.get("tmdb_id")]
    elif p.get("section") == "series":
        parts = [p.get(k) for k in ("show_tmdb_id","season","episode")]
    else:
        return ""
    if not all(re.fullmatch(r"[1-9][0-9]{0,11}", str(v)) for v in parts):
        return ""
    return ":".join(map(str,parts))


def scopes(settings):
    for src in SOURCES:
        key = src.lower()
        if settings.get(key+"_enabled") == "true":
            account = _account(settings, key)
            yield src, hashlib.sha256(json.dumps([src,account]).encode()).hexdigest()


def _params(p, section):
    if not isinstance(p, dict) or p.get("section") != section:
        return {}
    numeric = ("tmdb_id", "show_tmdb_id", "season", "episode", "absolute_episode",
               "year", "show_year")
    values = {k: p[k] for k in FIELDS if k in p and
              (isinstance(p[k], str) or (k in numeric and type(p[k]) is int))}
    if not values.get("q", "").strip():
        return {}
    # JSON escape sequences may decode to lone surrogates, invalid in Kodi URLs.
    if any(re.search(r"[\x00\ud800-\udfff]", v) for v in values.values() if isinstance(v, str)):
        return {}
    return values


@_with_recovery
def availability(path, settings, section, params=None, rows=(), errors=(), now=None):
    """Update a single scan or read a profile's recent discoveries. No playback URLs."""
    now = time.time() if now is None else now
    enabled = dict(scopes(settings))
    if not enabled or section not in ("movies","series"):
        return []
    with closing(sqlite3.connect(path,timeout=.25)) as db, db:
        if _cache_version(db, path) is None:
            return []
        db.execute("""CREATE TABLE IF NOT EXISTS discoveries (
            section TEXT, title_id TEXT, scope TEXT, first INTEGER, stamp INTEGER,
            payload TEXT, PRIMARY KEY(section,title_id,scope))""")
        db.execute("CREATE INDEX IF NOT EXISTS discovery_age ON discoveries(stamp)")
        if params is not None:
            params = _params(params, section)
            key = identity(params)
            if not key:
                return []
            payload = json.dumps(params,ensure_ascii=False)
            if len(payload)>4096:
                return []
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM discoveries WHERE stamp<=?",(now-TTL,))
            for source, scope in enabled.items():
                found = any(r.get("source")==source and not r.get("cached_at")
                            and not r.get("uncertain_movie") and not r.get("protected")
                            and r.get("url") and "/free/" not in r["url"] for r in rows)
                args = (section,key,scope)
                if not found and any(str(e).startswith(source+":") for e in errors):
                    continue
                previous = db.execute("SELECT stamp FROM discoveries WHERE section=? AND title_id=? AND scope=?",args).fetchone()
                if not _accept(db,":".join(args),now,previous):
                    continue
                if found:
                    db.execute("INSERT OR IGNORE INTO discoveries VALUES(?,?,?,?,?,?)",
                               args+(now,now,payload))
                    db.execute("UPDATE discoveries SET stamp=?,payload=?,"
                               "first=CASE WHEN first BETWEEN 0 AND ? THEN first ELSE ? END "
                               "WHERE section=? AND title_id=? AND scope=?",
                               (now,payload,now,now)+args)
                else:
                    db.execute("DELETE FROM discoveries WHERE section=? AND title_id=? AND scope=?",args)
            db.execute("DELETE FROM discoveries WHERE rowid IN (SELECT rowid FROM discoveries ORDER BY stamp DESC,rowid DESC LIMIT -1 OFFSET ?)",(LIMIT,))
            return []
        names = {scope:src for src,scope in enabled.items()}
        result = {}
        # A bad text cell must not abort SQLite's iteration over unrelated titles.
        db.text_factory = lambda raw: raw.decode("utf-8", errors="replace")
        for key,scope,first,stamp,raw in db.execute(
                "SELECT title_id,scope,first,stamp,CAST(payload AS BLOB) FROM discoveries "
                "WHERE section=? AND stamp>? AND stamp<=? ORDER BY stamp DESC",
                (section,now-TTL,now)):
            if (scope not in names or not isinstance(first, (int, float))
                    or not isinstance(stamp, (int, float)) or not 0 <= first <= stamp):
                continue
            try:
                p = _params(json.loads(raw), section)
                if not p or identity(p) != key:
                    continue
            except (TypeError,ValueError,RecursionError):
                continue
            item = result.setdefault(key,dict(params=p,first=first,stamp=stamp,sources=[],stamps={}))
            item["first"] = min(first,item["first"])
            # Use newest metadata but the oldest successful check for scheduling.
            item["stamp"] = min(stamp,item["stamp"])
            item["stamps"][names[scope]] = stamp
            item["sources"].append(names[scope])
        return sorted(result.values(),key=lambda x:x["first"],reverse=True)
