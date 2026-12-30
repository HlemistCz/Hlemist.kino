"""Bounded sport searches with explicit pagination. Never persist session URLs."""
import json
import re
import time
from .cache_io import atomic_json
from .news_db import clean, scopes
from .providers import release_metadata

TTL = 21600


def event(name, kind):
    brand = r"(?:ufc|ultimate[ ._-]+fighting[ ._-]+championship)" if kind=="ufc" else r"(?:oktagon|octagon)"
    return re.search(r"(?<![a-z0-9])" + brand +
                     r"(?![a-z])(?:[\s._:#–—-]*(?:mma[\s._:#–—-]*)?(?:č\.?|no\.?)?\s*#?\s*"
                     r"(\d{1,4})(?!\d|[pi]\b|[.]\d{1,2}[.]\d{4}))?",name,re.I)


def number(name, kind):
    match = event(name,kind)
    if not match:
        return -1
    n = int(match[1] or 0)
    return n if n < 1900 and n not in (480,720,1080) else 0


def display(item, kind, quality, language, size, source):
    name = item["name"]
    n = number(name,kind)
    if n > 0:
        match = event(name,kind)
        name = kind.upper()+" "+str(n)+" "+name[:match.start()]+" "+name[match.end():]
    name = re.sub(r"\.(mkv|mp4|avi|mov|wmv|m4v|ts|webm|mpg|mpeg)$","",name,flags=re.I)
    if n > 0:
        name = re.sub(r"\b\d{1,2}\.\d{1,2}\.\d{4}\b"," ",name)
    name = re.sub(r"[._\[\](){}/]+"," ",name)
    name = re.sub(r"(?i)\b(?:\d{3,4}x\d{3,4}|(?:2160|1080|720|480)[pi]|4k|uhd|full ?hd|web[- ]?dl|h ?26[45]|x26[45]|avc|hevc|aac|czdab|skdab|dabing|CZ|SK)\b"," ",name)
    name = re.sub(r"(?i)\b(?:Gala MMA|sportovní)\b"," ",name) if n>0 else name
    name = " ".join(name.split()).strip(" -:") or "Video"
    if len(name)>46:
        name=name[:43].rstrip()+"..."
    lang = language.replace(" ✓","").replace(" ~","~")
    if lang in ("Jazyk ?", "Jiné / ?"):
        lang = ""
    return " · ".join(x for x in (name,quality,lang,size.replace(".",","),source,
        "Neověřená shoda" if item.get("sport_uncertain") else "",
        "Bez odkazu" if not item.get("url") else "") if x)


def terms(kind):
    return ("OKTAGON","OCTAGON") if kind=="oktagon" else ("UFC","Ultimate Fighting Championship")


def related(name,kind):
    if kind not in ("ufc","oktagon"):
        return False
    return bool(event(name, kind) or (kind == "ufc" and re.search(
        r"(?i)(?<![a-z0-9])ufcfightnight(?![a-z])", name)))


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
