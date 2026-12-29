"""Disposable, per-viewer movie search cache. Never store HTTP URLs or credentials."""
import hashlib
import json
import re
import sqlite3
import time
from contextlib import closing

TTL = 86400
LIMIT = 500
PATTERNS = {"WebShare": r"webshare://[a-zA-Z0-9_-]+",
            "HellSpy": r"hellspy://[0-9]+/[a-zA-Z0-9_-]+"}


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
    if not isinstance(name, str) or not name.strip() or len(name)>512:
        return None
    out = dict(name=name, source=source, url=url)
    for k in ("size","duration","resolution","quality"):
        v = row.get(k)
        if isinstance(v,(str,int)) and len(str(v))<64:
            out[k] = v
    tags = row.get("tags")
    out["tags"] = [t for t in tags[:20] if isinstance(t,str) and len(t)<64] if isinstance(tags,list) else []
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
    if (old and old[0] > started) or (previous and previous[0] > started):
        return False
    db.execute("INSERT OR REPLACE INTO request_clock VALUES(?,?)",(key,started))
    return True


def _decode(raw):
    try:
        data = json.loads(raw)
        return data[:20] if isinstance(data,list) else []
    except (ValueError,TypeError,RecursionError):
        return []


def reconcile(path, movie, settings, rows, errors, now=None):
    """Only restore failed providers. Successful empty searches invalidate old results."""
    now = time.time() if now is None else now
    if not re.fullmatch(r"[0-9]+(?::[0-9]+:[0-9]+)?", str(movie)):
        return rows
    with closing(sqlite3.connect(path, timeout=0.25)) as db, db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0,1):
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
                hit = db.execute("SELECT stamp,payload FROM hits WHERE k=? AND stamp<=?",(key,now)).fetchone()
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


def availability(path, settings, section, params=None, rows=(), errors=(), now=None):
    """Update a single scan or read a profile's recent discoveries. No playback URLs."""
    now = time.time() if now is None else now
    enabled = dict(scopes(settings))
    if not enabled or section not in ("movies","series"):
        return []
    with closing(sqlite3.connect(path,timeout=.25)) as db, db:
        if db.execute("PRAGMA user_version").fetchone()[0] not in (0,1):
            return []
        db.execute("""CREATE TABLE IF NOT EXISTS discoveries (
            section TEXT, title_id TEXT, scope TEXT, first INTEGER, stamp INTEGER,
            payload TEXT, PRIMARY KEY(section,title_id,scope))""")
        db.execute("CREATE INDEX IF NOT EXISTS discovery_age ON discoveries(stamp)")
        if params is not None:
            key = identity(params)
            if not key or params.get("section") != section or not params.get("q"):
                return []
            payload = json.dumps({k:params[k] for k in FIELDS if k in params
                                  and isinstance(params[k],(int,str))},ensure_ascii=False)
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
                    db.execute("UPDATE discoveries SET stamp=?,payload=? WHERE section=? AND title_id=? AND scope=?",
                               (now,payload)+args)
                else:
                    db.execute("DELETE FROM discoveries WHERE section=? AND title_id=? AND scope=?",args)
            db.execute("DELETE FROM discoveries WHERE rowid IN (SELECT rowid FROM discoveries ORDER BY stamp DESC,rowid DESC LIMIT -1 OFFSET ?)",(LIMIT,))
            return []
        names = {scope:src for src,scope in enabled.items()}
        result = {}
        for key,scope,first,stamp,raw in db.execute(
                "SELECT title_id,scope,first,stamp,payload FROM discoveries WHERE section=? AND stamp>? AND stamp<=? ORDER BY stamp DESC",
                (section,now-TTL,now)):
            if scope not in names:
                continue
            try:
                p = json.loads(raw)
                if not isinstance(p,dict) or identity(p)!=key or p.get("section")!=section or not p.get("q"):
                    continue
            except (TypeError,ValueError):
                continue
            item = result.setdefault(key,dict(params={k:p[k] for k in FIELDS if k in p},
                                              first=first,stamp=stamp,sources=[]))
            item["first"] = min(first,item["first"])
            item["sources"].append(names[scope])
        return sorted(result.values(),key=lambda x:x["first"],reverse=True)
