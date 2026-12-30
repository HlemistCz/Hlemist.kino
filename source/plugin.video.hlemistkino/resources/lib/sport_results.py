"""Bounded sport searches with explicit pagination. Never persist session URLs."""
import json
import re
import time
from .cache_io import atomic_json
from .news_db import clean, scopes
from .providers import release_metadata

TTL = 21600


def number(name, kind):
    brand = "ufc" if kind == "ufc" else "(?:oktagon|octagon)"
    m = re.search(r"(?<![a-z0-9])" + brand + r"(?![a-z])(?:[\s._#-]*(\d{1,4})(?!\d|p\b))?", name, re.I)
    if not m:
        return -1
    n = int(m[1] or 0)
    return n if n < 1900 and n not in (480,720,1080) else 0


def terms(kind):
    return ("OKTAGON","OCTAGON") if kind=="oktagon" else ("UFC","Ultimate Fighting Championship")


def related(name,kind):
    text = re.sub(r"[^a-z0-9]", "", name.casefold())
    return any(term.lower().replace(" ","") in text for term in terms(kind))


def page(kind, settings, search, diag, provider, term, index):
    if provider not in ("WebShare","HellSpy") or term not in terms(kind) or not 1 <= index <= 10000:
        return [], ["Neplatná stránka sportu"], ""
    selected = settings.copy()
    for name in ("FastShare","WebShare","HellSpy"):
        if name != provider:
            selected[name.lower()+"_enabled"] = "false"
    rows, errors, note = search(term, selected, diagnostics=diag, sport_page=index, sport_terms=(term,))
    if selected.get("webshare_token"):
        settings["webshare_token"] = selected["webshare_token"]
    return rows,errors,note


def fetch(path, kind, settings, search, diag, force=False):
    key = dict(scopes(settings))
    now = time.time()
    if not force:
        try:
            with open(path, encoding="utf-8") as file:
                data = json.loads(file.read(2000000))
            if data["scope"] == key and 0 <= now-data["time"] < TTL:
                rows = [clean(r) for r in data["rows"]]
                if rows and all(r and r["source"] in key for r in rows):
                    for row in rows:
                        row["release_meta"] = release_metadata(row["name"])
                    counts = {k:int(data[k]) for k in ("returned","protected")}
                    errors, note = [], ""
                    if "FastShare" in key:
                        fast = dict(settings, webshare_enabled="false", hellspy_enabled="false")
                        extra, errors, note = search(kind.upper(), fast, diagnostics=diag, sport_terms=terms(kind))
                        rows.extend(extra)
                    for k,v in counts.items():
                        diag[k] = diag.get(k,0)+v
                    diag.setdefault("counts",{}).update(data.get("counts",{}))
                    diag["more"] = data.get("more",[])
                    diag["cached"] = True
                    return rows, errors, note
        except (ValueError, KeyError, TypeError, OSError, OverflowError):
            pass
    rows, errors, note = search(kind.upper(), settings, diagnostics=diag, sport_terms=terms(kind))
    if not errors:
        safe = [clean(row) for row in rows if row.get("source") != "FastShare"]
        try:
            if safe and all(safe):
                # Aggregate counts cannot be split across sources. Only cache
                # mixed responses when no protected rows would be misattributed.
                if "FastShare" not in key or not diag.get("protected"):
                    atomic_json(path, dict(scope=key,time=now,rows=safe,
                                counts={k:v for k,v in diag.get("counts",{}).items() if k!="FastShare"},
                                more=diag.get("more",[]),
                                returned=len(safe)+diag.get("protected",0),protected=diag.get("protected",0)))
                    return rows, errors, note
            atomic_json(path,{})
        except (ValueError, TypeError, OSError):
            pass
    return rows, errors, note
