"""Public TV schedules by category and calendar day. No stream extraction."""
import datetime as dt
from concurrent.futures import ThreadPoolExecutor
import html
import json
import os
import re
import tempfile
import time
import urllib.request

GROUPS = {"ceske":"České", "slovenske":"Slovenské", "filmove":"Filmové",
          "sportovni":"Sportovní", "detske":"Dětské", "dokumentarni":"Dokumentární",
          "zpravodajske":"Zpravodajské", "hudebni":"Hudební", "zahranicni":"Zahraniční"}


def parse(page, day):
    selected = re.search(r'<li class="act[^"]*">\s*<a href="[^"]*\?dt=(\d+\.\d+\.\d+)"', page)
    if not selected or dt.datetime.strptime(selected[1], "%d.%m.%Y").date() != day:
        raise ValueError("Unexpected schedule date")
    names = {code:html.unescape(label) for label,code in re.findall(
        r'<img class="tvlogo"[^>]*?title="([^"]+)"[^>]*?data-channel="(\d+)"', page)}
    stations = {key:[name, []] for key,name in names.items()}
    seen = set()
    for attrs, body in re.findall(r'<a ([^>]*data-show="[^>]+)>(.*?)</a>', page, re.S):
        data = dict(re.findall(r'data-([\w-]+)="(\d+)"', attrs))
        channel = data.get("channel")
        key = (channel, data.get("show"))
        start = int(data.get("start", "1440"))
        title = re.search(r"<h3[^>]*>(.*?)</h3>", body, re.S)
        if channel not in stations or not title or start >= 1440 or key in seen:
            continue
        seen.add(key)
        name = html.unescape(re.sub("<[^>]+>", "", title[1])).strip()
        movie = bool(re.search(r'class="[^"]*\bx-flm\b',body))
        row = [start, int(data.get("length","0")), name, movie]
        description = re.search(r"<p>(.*?)</p>", body, re.S)
        year = re.search(r"\((18\d{2}|19\d{2}|20\d{2})\)", description[1][:120]) if description else None
        if movie and year:
            row.append(year[1])
        stations[channel][1].append(row)
    for _, rows in stations.values():
        rows.sort()
    if not any(rows for _, rows in stations.values()):
        raise ValueError("Empty guide")
    return stations


def schedule(root, group, day):
    if group not in GROUPS or not -5 <= (day-dt.date.today()).days <= 14:
        raise ValueError("Invalid guide")
    cache = os.path.join(root, "tv-stations-v3")
    os.makedirs(cache, exist_ok=True)
    file = os.path.join(cache, group + "-" + day.isoformat() + ".json")
    try:
        if time.time()-os.path.getmtime(file) < 3600:
            with open(file, encoding="utf-8") as f:
                return json.load(f)
    except (OSError, ValueError):
        pass
    url = "https://tvprogram.idnes.cz/%s?dt=%d.%d.%d" % (group, day.day, day.month, day.year)
    with urllib.request.urlopen(url,timeout=12) as response:
        data = response.read(6000000)
    stations = parse(data.decode("utf-8" if b"charset=\"utf-8\"" in data[:2000].lower() else "cp1250","replace"), day)
    with tempfile.NamedTemporaryFile(dir=cache,delete=False,mode="w",encoding="utf-8") as f:
        json.dump(stations, f, ensure_ascii=False)
    os.replace(f.name,file)
    for name in os.listdir(cache):
        if name.endswith(".json") and name.split("-")[0] in GROUPS:
            try:
                if time.time()-os.path.getmtime(os.path.join(cache,name)) > 86400:
                    os.unlink(os.path.join(cache,name))
            except OSError:
                pass
    return stations


def display(params, root, group, day, folder, info):
    try:
        stations = schedule(root,group,day)
    except (OSError, ValueError):
        info("Program se nepodařilo načíst", "Zdroj TV program iDNES.cz nemá ověřená data pro tento den. Zkus jiný den nebo PVR.")
        return
    now = dt.datetime.now()
    minute = now.hour*60 + now.minute if day == now.date() else -1
    selected = params.get("station")
    if not selected:
        query = dict(action="tvguide",channel=group,day=day.isoformat())
        if minute >= 0:
            folder("Právě běží · všechny stanice skupiny", station="now", **query)
        folder("Večer od 20:00 · všechny stanice skupiny", station="evening", **query)
        for key,(name,rows) in stations.items():
            current = next((title for start,length,title,*_ in rows if start <= minute < start+length), "")
            folder(name + ("  ·  " + current if current else ""), station=key, **query)
        return
    items = []
    for key,(name,rows) in stations.items():
        for start,length,title,*_ in rows:
            live = start <= minute < start+length
            if selected == key or (selected=="now" and live) or (selected=="evening" and start >= 1200):
                items.append((start,name,title,live))
    if not items:
        info("Bez pořadů pro tento výběr", "Vyber jiný den nebo stanici.")
    for start,name,title,live in sorted(items):
        clock = "%02d:%02d" % divmod(start,60)
        label = ("▶ " if live else "") + clock + "  " + name + " · " + title
        info(label, "%s\n%s  %s  %s\nZdroj: TV program iDNES.cz" % (title,name,day.strftime("%d.%m.%Y"),clock))

def films(params, root, day, folder, info):
    group = params.get("group")
    station = params.get("station")
    if group and station:
        try:
            name, rows = schedule(root, group, day)[station]
        except (KeyError, OSError, ValueError):
            info("Program stanice není dostupný", "Vrať se na seznam stanic a zkus to znovu.")
            return
        found = False
        for start, length, title, movie, *years in sorted(rows):
            if movie and 0 <= start <= 23 * 60:
                found = True
                clock = "%02d:%02d" % divmod(start,60)
                year = years[0] if years else ""
                label = title + (" (%s)" % year if year else "")
                folder(clock + "  ·  " + label, action="movie_search", section="movies",
                       q=title, from_tv="1", tv_year=year)
        if not found:
            info("Žádné označené filmy", name + " · " + day.strftime("%d.%m.%Y"))
        return
    folder("Změnit den  ·  " + day.strftime("%d.%m.%Y"), action="tvguide", channel="films")
    folder("Kompletní program, seriály a archiv PVR", action="tvguide")
    order = ["filmove","ceske","slovenske"] + list(GROUPS)[3:]
    failed, seen = [], set()
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {key:pool.submit(schedule, root, key, day) for key in order}
        for key, job in jobs.items():
            try:
                stations = job.result()
            except (OSError,ValueError):
                failed.append(GROUPS[key])
                continue
            for code,(name,rows) in stations.items():
                if code in seen:
                    continue
                count = sum(1 for start,_,_,movie,*_extra in rows if movie and 0 <= start <= 1380)
                seen.add(code)
                folder(name + "  ·  " + str(count), action="tvguide", channel="films",
                           day=day.isoformat(),group=key,station=code)
    if failed:
        info("Nedostupné skupiny", ", ".join(failed))

def exact_movies(items, title, year):
    import unicodedata

    def key(text):
        value = unicodedata.normalize("NFKD", text or "").casefold()
        return "".join(c for c in value if c.isalnum())

    wanted = key(title)
    return [row for row in items if wanted
            and wanted in (key(row.get("name")), key(row.get("original_name")))
            and (not year or str(row.get("year")) == year)]
