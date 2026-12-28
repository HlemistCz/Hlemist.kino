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


def reconcile(path, movie, settings, rows, errors, now=None):
    """Only restore failed providers. Successful empty searches invalidate old results."""
    now = int(time.time() if now is None else now)
    if not str(movie).isdigit():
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
            account = settings.get(prefix+"_user") or ""
            key = hashlib.sha256(json.dumps([source, account, str(movie)]).encode()).hexdigest()
            current = [r for r in rows if r.get("source")==source]
            if any(str(e).startswith(source+":") for e in errors):
                if current:
                    continue
                hit = db.execute("SELECT stamp,payload FROM hits WHERE k=? AND stamp<=?",(key,now)).fetchone()
                if hit:
                    for raw in json.loads(hit[1]):
                        item = clean(raw)
                        if item and item["source"] == source:
                            result.append(dict(item, cached_at=hit[0]))
                continue
            usable = [x for x in map(clean,current) if x][:20]
            if usable:
                db.execute("INSERT OR REPLACE INTO hits VALUES(?,?,?)",
                           (key,now,json.dumps(usable,ensure_ascii=False)))
            else:
                db.execute("DELETE FROM hits WHERE k=?", (key,))
        db.execute("DELETE FROM hits WHERE k IN (SELECT k FROM hits ORDER BY stamp DESC,rowid DESC LIMIT -1 OFFSET ?)",(LIMIT,))
        return result
