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


def _language(value):
    if not isinstance(value, str):
        return ""
    code = value.strip().lower().split("-", 1)[0]
    codes = {"ces":"cs", "cze":"cs", "slk":"sk", "slo":"sk", "eng":"en"}
    return codes.get(code, code) if re.fullmatch("[a-z]{2,3}",code) and code not in ("und","zxx","mul") else ""


def _resolution(stream):
    if not isinstance(stream, dict):
        return ""
    w, h = stream.get("width"), stream.get("height")
    w = w if type(w) is int and w>0 else 0
    h = h if type(h) is int and h>0 else 0
    if w >= 7600 or h >= 4000:
        return "8K"
    if w >= 3800 or h >= 2100:
        return "4K"
    if w >= 1900 or h >= 1080:
        return "1080p"
    if w >= 1200 or h >= 720:
        return "720p"
    return "SD" if w and h else ""


def _stream_values(details, key):
    rows = details.get(key) or []
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise CatalogIndexError("Neplatná metadata stop.")
    return rows


def _rpc_result(rpc, request):
    try:
        response = json.loads(rpc(json.dumps(request)))
        if not isinstance(response, dict) or "error" in response:
            raise ValueError()
        result = response.get("result")
        if not isinstance(result, dict):
            raise ValueError()
        return result
    except (ValueError,TypeError,RuntimeError,OSError) as exc:
        raise CatalogIndexError("Kodi nevrátil platnou odpověď knihovny.") from None


def library_count(rpc, kind):
    """Read only the local database count; no paths or metadata are stored."""
    if kind not in ("movies","series"):
        raise CatalogIndexError("Neplatný typ katalogu.")
    method = "VideoLibrary.GetMovies" if kind == "movies" else "VideoLibrary.GetTVShows"
    result = _rpc_result(rpc, dict(jsonrpc="2.0",id=1,method=method,
                                 params=dict(limits=dict(start=0,end=1))))
    limits = result.get("limits")
    total = limits.get("total") if isinstance(limits, dict) else None
    if type(total) is not int or total < 0:
        raise CatalogIndexError("Kodi nevrátil počet titulů.")
    return total


def page(rpc, kind, start, size, saved=None):
    movie = kind == "movies"
    name, key = ("Movies", "movieid") if movie else ("TVShows", "tvshowid")
    fields = ["title", "originaltitle", "year", "genre", "tag"]
    if movie:
        fields.append("streamdetails")
    request = dict(jsonrpc="2.0", id=1, method="VideoLibrary.Get" + name,
                   params=dict(properties=fields, limits=dict(start=start, end=start+size),
                               sort=dict(method="title", order="ascending")))
    result = _rpc_result(rpc, request)
    limits = result.get("limits")
    if not isinstance(limits, dict):
        raise CatalogIndexError("Kodi nevrátil rozsah knihovny.")
    total = limits.get("total")
    if total == 0 and type(total) is int:
        raise CatalogIndexError("Vlastní knihovna Kodi je prázdná. Online katalog HK zatím není v A–Z.")
    batch = result.get(name.lower(), [])
    if (type(total) is not int or not 0 < total <= 100000 or not isinstance(batch, list)
            or limits.get("start") != start or limits.get("end") != min(total, start+size)
            or not batch or len(batch) != limits["end"] - start):
        raise CatalogIndexError("Prázdná, neúplná nebo příliš velká knihovna Kodi.")
    fingerprint = hashlib.sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest()
    if saved and saved[0] == fingerprint and saved[2] == hashlib.sha256(saved[1].encode()).hexdigest():
        return total, None
    rows = []
    for item in batch:
        try:
            if not isinstance(item, dict):
                raise CatalogIndexError("Neplatná položka.")
            if type(item[key]) is not int or item[key] <= 0:
                raise CatalogIndexError("Neplatné ID.")
            details = item.get("streamdetails") or {}
            tags = item.get("tag") or []
            if not isinstance(details, dict) or not isinstance(tags, list) or not all(isinstance(t,str) for t in tags):
                raise CatalogIndexError("Neplatná metadata knihovny.")
            audio = {_language(a.get("language")) for a in _stream_values(details,"audio")}
            subtitles = {_language(a.get("language")) for a in _stream_values(details,"subtitle")}
            qualities = {_resolution(v) for v in _stream_values(details,"video")}
            # For a TV series Kodi does not expose aggregate streamdetails.
            # Only an explicit local tag may add that facet; never infer it.
            audio.update(_language(t[6:]) for t in tags if t.startswith("audio:"))
            subtitles.update(_language(t[4:]) for t in tags if t.startswith("sub:"))
            qualities.update(t[8:] for t in tags if t.startswith("quality:") and t[8:] in ("SD","720p","1080p","4K","8K"))
            languages = audio | {_language(t[5:]) for t in tags if t.startswith("lang:")}
            row = dict(source="kodi", id=str(item[key]), title=item["title"],
                       original_title=item.get("originaltitle"), year=item.get("year") or None,
                       genres=item.get("genre") or [], languages=sorted(languages-{ "" }),
                       audio_languages=sorted(audio-{ "" }), subtitle_languages=sorted(subtitles-{ "" }),
                       qualities=sorted(qualities-{ "" }),
                       aliases=[t[6:] for t in tags if t.startswith("alias:")])
            _row(row)
            values = [row["title"], row["original_title"]] + row["genres"] + row["aliases"]
            if any("://" in _text(v) for v in values):
                raise CatalogIndexError("Odkaz místo metadat.")
        except (CatalogIndexError, KeyError, TypeError, ValueError, AttributeError):
            # Keep source offsets and checksums intact across paused imports.
            rows.append(None)
            continue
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
            # Kodi JSON-RPC is paged, not an atomic source snapshot. Even
            # the same total can hide a changed row or an item moving between
            # pages. Recheck all staged fingerprints before committing.
            for pos, fingerprint, payload, checksum in db.execute(
                    "SELECT pos,fingerprint,payload,checksum FROM pages WHERE pos<? ORDER BY pos", (total,)):
                check()
                count, prepared = page(rpc,kind,pos,size,(fingerprint,payload,checksum))
                if count != total or prepared is not None:
                    raise CatalogIndexError("Knihovna se během importu změnila. Opakujte obnovu.")
            check()
            def records():
                seen = valid = 0
                for pos, payload, checksum in db.execute("SELECT pos,payload,checksum FROM pages WHERE pos<? ORDER BY pos", (total,)):
                    if pos != seen or checksum != hashlib.sha256(payload.encode()).hexdigest():
                        raise CatalogIndexError("Poškozené průběžné uložení.")
                    check()
                    batch = json.loads(payload)
                    seen += len(batch)
                    for row in batch:
                        if row is not None:
                            valid += 1
                            yield row
                if not valid:
                    raise CatalogIndexError("Žádná platná položka. Původní index zachován.")
                if seen != total:
                    raise CatalogIndexError("Neúplný import.")
                check()
            result = index.replace_snapshot(viewer, kind, records(), complete=True,
                                            expected_revision=revision, progress=lambda n: check())
        os.remove(index.path + ".stage")
        return result
