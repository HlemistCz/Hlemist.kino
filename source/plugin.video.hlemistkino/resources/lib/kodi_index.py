"""Opt-in local Kodi metadata. No file paths or account credentials requested."""
import hashlib
import json
import os
import re
import shutil
import sqlite3
from contextlib import closing

from . import profiles
from .catalog_index import CatalogIndex, CatalogIndexError, _row, _text
from .news_lock import locked


def active(root, viewer):
    state = profiles.load(root)
    return state["active"] == viewer and not profiles.is_child(state, viewer)


def index_for(root, viewer, kind):
    CatalogIndex._scope(viewer, kind)
    if not active(root, viewer):
        raise CatalogIndexError("Profil se změnil.")
    return CatalogIndex(os.path.join(profiles.directory(root, viewer), "kodi-az-v2-" + kind + ".db"))


def page(rpc, kind, start, size, saved=None):
    movie = kind == "movies"
    name, key = ("Movies", "movieid") if movie else ("TVShows", "tvshowid")
    fields = ["title", "originaltitle", "year", "genre", "tag"]
    if movie:
        fields.append("streamdetails")
    request = dict(jsonrpc="2.0", id=1, method="VideoLibrary.Get" + name,
                   params=dict(properties=fields, limits=dict(start=start, end=start+size),
                               sort=dict(method="title", order="ascending")))
    result = json.loads(rpc(json.dumps(request)))["result"]
    limits = result["limits"]
    total = limits["total"]
    batch = result.get(name.lower(), [])
    if (type(total) is not int or not 0 < total <= 100000 or not isinstance(batch, list)
            or limits["start"] != start or limits["end"] != min(total, start+size)
            or not batch or len(batch) != limits["end"] - start):
        raise CatalogIndexError("Prázdná, neúplná nebo příliš velká knihovna Kodi.")
    fingerprint = hashlib.sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest()
    if saved and saved[0] == fingerprint and saved[2] == hashlib.sha256(saved[1].encode()).hexdigest():
        return total, None
    rows = []
    for item in batch:
        if type(item[key]) is not int or item[key] <= 0:
            raise CatalogIndexError("Neplatné ID.")
        langs = [a.get("language", "") for a in (item.get("streamdetails") or {}).get("audio", [])]
        tags = item.get("tag") or []
        langs.extend(t[5:] for t in tags if t.startswith("lang:"))
        codes = {"ces":"cs", "cze":"cs", "slk":"sk", "slo":"sk", "eng":"en"}
        languages = sorted({codes.get(v.lower(), v.lower()) for v in langs
                            if isinstance(v, str) and re.fullmatch("[a-zA-Z]{2,3}", v)})
        row = dict(source="kodi", id=str(item[key]), title=item["title"],
                   original_title=item.get("originaltitle"), year=item.get("year") or None,
                   genres=item.get("genre") or [], languages=languages,
                   aliases=[t[6:] for t in tags if t.startswith("alias:")])
        _row(row)
        values = [row["title"], row["original_title"]] + row["genres"] + row["aliases"]
        if any("://" in _text(v) for v in values):
            raise CatalogIndexError("Odkaz místo metadat.")
        rows.append(row)
    payload = json.dumps(rows, sort_keys=True)
    return total, (fingerprint, payload, hashlib.sha256(payload.encode()).hexdigest())


def refresh(root, viewer, kind, rpc, stop, progress, size=200):
    index = index_for(root, viewer, kind)
    def check():
        if stop() or not active(root, viewer):
            raise CatalogIndexError("Obnova pozastavena.")
    with locked(index.path + ".import") as acquired:
        if not acquired:
            raise CatalogIndexError("Obnova už běží.")
        revision = (index.status(viewer, kind) or {}).get("revision")
        with closing(sqlite3.connect(index.path + ".stage")) as db:
            db.execute("CREATE TABLE IF NOT EXISTS pages (pos INTEGER PRIMARY KEY, fingerprint TEXT, payload TEXT, checksum TEXT)")
            start = 0
            total = None
            while total is None or start < total:
                check()
                if shutil.disk_usage(root).free < 32*1024**2 + (total or 0)*4096:
                    raise CatalogIndexError("Málo místa pro bezpečnou obnovu.")
                saved = db.execute("SELECT fingerprint,payload,checksum FROM pages WHERE pos=?", (start,)).fetchone()
                count, prepared = page(rpc, kind, start, size, saved)
                check()
                if total is not None and count != total:
                    raise CatalogIndexError("Knihovna se změnila. Opakujte obnovu.")
                total = count
                # A resumed prefix must still match Kodi. Never mix revisions.
                if prepared is not None:
                    with db:
                        db.execute("DELETE FROM pages WHERE pos>=?", (start,))
                        db.execute("INSERT INTO pages VALUES(?,?,?,?)", (start,) + prepared)
                start = min(total, start+size)
                progress(start, total)
            check()
            if shutil.disk_usage(root).free < 32*1024**2 + total*4096:
                raise CatalogIndexError("Nedostatek místa.")
            def records():
                seen = 0
                for pos, payload, checksum in db.execute("SELECT pos,payload,checksum FROM pages WHERE pos<? ORDER BY pos", (total,)):
                    if pos != seen or checksum != hashlib.sha256(payload.encode()).hexdigest():
                        raise CatalogIndexError("Poškozené průběžné uložení.")
                    check()
                    batch = json.loads(payload)
                    seen += len(batch)
                    yield from batch
                if seen != total:
                    raise CatalogIndexError("Neúplný import.")
                check()
            result = index.replace_snapshot(viewer, kind, records(), complete=True,
                                            expected_revision=revision, progress=lambda n: check())
        os.remove(index.path + ".stage")
        return result
