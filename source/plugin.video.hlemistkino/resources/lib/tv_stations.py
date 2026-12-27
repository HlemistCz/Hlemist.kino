"""Public TV schedules by category and calendar day. No stream extraction."""
import datetime as dt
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
        stations[channel][1].append([start, int(data.get("length","0")), name])
    for _, rows in stations.values():
        rows.sort()
    if not any(rows for _, rows in stations.values()):
        raise ValueError("Empty guide")
    return stations


def schedule(root, group, day):
    if group not in GROUPS or not -5 <= (day-dt.date.today()).days <= 14:
        raise ValueError("Invalid guide")
    cache = os.path.join(root, "tv-stations")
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
            current = next((title for start,length,title in rows if start <= minute < start+length), "")
            folder(name + ("  ·  " + current if current else ""), station=key, **query)
        return
    items = []
    for key,(name,rows) in stations.items():
        for start,length,title in rows:
            live = start <= minute < start+length
            if selected == key or (selected=="now" and live) or (selected=="evening" and start >= 1200):
                items.append((start,name,title,live))
    if not items:
        info("Bez pořadů pro tento výběr", "Vyber jiný den nebo stanici.")
    for start,name,title,live in sorted(items):
        clock = "%02d:%02d" % divmod(start,60)
        label = ("▶ " if live else "") + clock + "  " + name + " · " + title
        info(label, "%s\n%s  %s  %s\nZdroj: TV program iDNES.cz" % (title,name,day.strftime("%d.%m.%Y"),clock))
