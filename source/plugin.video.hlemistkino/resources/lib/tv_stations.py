"""Public TV schedules by category and calendar day. No stream extraction."""
import datetime as dt
from concurrent.futures import ThreadPoolExecutor
import html
from http.client import HTTPException
import json
import os
import re
import tempfile
import time
import urllib.request
import urllib.error
import ssl

GROUPS = {"ceske":"České", "slovenske":"Slovenské", "filmove":"Filmové",
          "sportovni":"Sportovní", "detske":"Dětské", "dokumentarni":"Dokumentární",
          "zpravodajske":"Zpravodajské", "hudebni":"Hudební", "zahranicni":"Zahraniční"}


def _warn(message):
    # Kodi logs are separate from the test runner's unittest report.
    try:
        import xbmc
        xbmc.log("HK TV program: " + message, xbmc.LOGWARNING)
    except (ImportError, AttributeError, RuntimeError):
        pass


def attributes(tag):
    return {key.lower():html.unescape(value) for key, _, value in
            re.findall(r"""([\w-]+)\s*=\s*(["'])(.*?)\2""", tag, re.S)}


def parse(page, day):
    selected = None
    for attrs, link in re.findall(r'<li\b([^>]*)>\s*<a\b([^>]*)>', page, re.I):
        if {"act", "active"}.intersection(attributes(attrs).get("class","").split()):
            selected = re.search(r'[?&]dt=(\d+\.\d+\.\d+)(?:&|$)', attributes(link).get("href",""))
            if selected:
                break
    # Kodi's embedded Python can fail in datetime.strptime after an interpreter
    # restart (https://kodi.wiki/view/Python_Problems). Parse numeric components
    # directly, preserving calendar validation and the requested-date check.
    if not selected:
        raise ValueError("Unexpected schedule date")
    day_num, month_num, year_num = map(int, selected.group(1).split("."))
    if dt.date(year_num, month_num, day_num) != day:
        raise ValueError("Unexpected schedule date")
    names = {}
    for tag in re.findall(r"<img\b([^>]*)>", page, re.I):
        attrs = attributes(tag)
        code = attrs.get("data-channel", "")
        if code.isdigit() and "tvlogo" in attrs.get("class","").split() and attrs.get("title","").strip():
            names[code] = attrs["title"].strip()
    stations = {key:[name, []] for key,name in names.items()}
    seen = set()
    for attrs, body in re.findall(r'<a\b([^>]*\bdata-show\s*=[^>]*)>(.*?)</a>', page, re.S | re.I):
        data = {k[5:]:v for k,v in attributes(attrs).items() if k.startswith("data-") and v.isdigit()}
        if not data.get("show"):
            continue
        channel = data.get("channel")
        key = (channel, data.get("show"))
        start = int(data.get("start", "1440"))
        title = re.search(r"<h3[^>]*>(.*?)</h3>", body, re.S)
        if channel not in stations or not title or start >= 1440 or key in seen:
            continue
        name = html.unescape(re.sub("<[^>]+>", "", title[1])).strip()
        if not name:
            continue
        seen.add(key)
        movie = bool(re.search(r"""class\s*=\s*["'][^"']*\bx-flm\b""",body))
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


class ScheduleUnavailable(ValueError):
    """Safe, user-visible diagnostic; never retain raw URL or response."""

def failure_reason(exc):
    if isinstance(exc, urllib.error.HTTPError):
        return "Zdroj vrátil HTTP %d." % exc.code
    reason = exc.reason if isinstance(exc, urllib.error.URLError) else exc
    if isinstance(reason, ssl.SSLError):
        return "HTTPS nelze ověřit. Zkontroluj datum a čas zařízení."
    if isinstance(reason, TimeoutError):
        return "Zdroj neodpověděl včas. Zkus načíst jedinou skupinu znovu."
    if isinstance(exc, ValueError):
        return "Zdroj neposkytl platný program pro vybraný den."
    return "Zdroj nelze kontaktovat. Zkontroluj internet v Kodi."


class SavedSchedule(dict):
    """Last successful response for this station group and calendar date."""


def valid_schedule(data):
    if not isinstance(data, dict):
        return False
    found = False
    for code, entry in data.items():
        if not isinstance(code, str) or not code.isdigit() or not isinstance(entry, list) or len(entry) != 2:
            return False
        name, rows = entry
        if not isinstance(name, str) or not name.strip() or not isinstance(rows, list):
            return False
        for row in rows:
            if (not isinstance(row, list) or len(row) not in (4, 5)
                    or type(row[0]) is not int or not 0 <= row[0] < 1440
                    or type(row[1]) is not int or row[1] < 0
                    or not isinstance(row[2], str) or not row[2].strip()
                    or type(row[3]) is not bool
                    or (len(row) == 5 and not (isinstance(row[4], str) and re.fullmatch(r"[0-9]{4}", row[4])))):
                return False
            found = True
    return found


def saved_notice(stations, info):
    if isinstance(stations, SavedSchedule):
        info("Uložený TV program", "Aktualizace se nezdařila. Časy pořadů se mohly změnit.")


def schedule(root, group, day):
    if group not in GROUPS or not -5 <= (day-dt.date.today()).days <= 14:
        raise ValueError("Invalid guide")
    cache = os.path.join(root, "tv-stations-v3")
    file = os.path.join(cache, group + "-" + day.isoformat() + ".json")
    saved = None
    try:
        with open(file, encoding="utf-8") as f:
            data = json.load(f)
        if valid_schedule(data):
            saved = data
            if 0 <= time.time()-os.path.getmtime(file) < 3600:
                return saved
    except (OSError, ValueError, RecursionError):
        pass
    try:
        url = "https://tvprogram.idnes.cz/%s?dt=%d.%d.%d" % (group, day.day, day.month, day.year)
        with urllib.request.urlopen(url,timeout=12) as response:
            data = response.read(6000000)
        stations = parse(data.decode("utf-8" if b"charset=\"utf-8\"" in data[:2000].lower() else "cp1250","replace"), day)
        if not valid_schedule(stations):
            raise ValueError("Invalid schedule")
    except (OSError, ValueError, HTTPException) as exc:
        if saved:
            return SavedSchedule(saved)
        raise ScheduleUnavailable(failure_reason(exc)) from None
    # A full or read-only cache must not hide a valid online schedule.
    temp = None
    try:
        os.makedirs(cache, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=cache,delete=False,mode="w",encoding="utf-8") as f:
            temp = f.name
            json.dump(stations, f, ensure_ascii=False)
        os.replace(temp,file)
        temp = None
        files = os.listdir(cache)
    except OSError:
        return stations
    finally:
        if temp:
            try:
                os.unlink(temp)
            except OSError:
                pass
    for name in files:
        if name.endswith(".json") and name.split("-")[0] in GROUPS:
            try:
                if time.time()-os.path.getmtime(os.path.join(cache,name)) > 21 * 86400:
                    os.unlink(os.path.join(cache,name))
            except OSError:
                pass
    return stations


def display(params, root, group, day, folder, info):
    try:
        stations = schedule(root,group,day)
    except (OSError, ValueError) as exc:
        info("Program se nepodařilo načíst", str(exc) if isinstance(exc, ScheduleUnavailable) else "Zkus jiný den nebo PVR.")
        return
    saved_notice(stations, info)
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
            stations = schedule(root, group, day)
            if not valid_schedule(stations):
                raise ValueError("Invalid station schedule")
            name, rows = stations[station]
            saved_notice(stations, info)
        except (KeyError, OSError, ValueError) as exc:
            info("Program stanice není dostupný", str(exc) if isinstance(exc, ScheduleUnavailable) else "Vrať se na seznam stanic a zkus to znovu.")
            folder("Vybrat jinou stanici", action="tvguide", channel="films", day=day.isoformat(), group=group, view="groups")
            return
        found = False
        for start, length, title, movie, *years in sorted(rows):
            if movie and 0 <= start <= 1380:
                found = True
                clock = "%02d:%02d" % divmod(start,60)
                year = years[0] if years else ""
                label = title + (" (%s)" % year if year else "")
                folder(clock + "  ·  " + label, action="movie_search", section="movies",
                       q=title, from_tv="1", tv_year=year)
        if not found:
            info("Žádné označené filmy", name + " · " + day.strftime("%d.%m.%Y"))
            folder("Celý program skupiny", action="tvguide", channel=group, day=day.isoformat())
        return
    # Show the calendar and access to public stations before any HTTP request.
    # Android Kodi may not permit a fresh thread pool; the default route does
    # not need a PVR client or simultaneous requests for all nine groups.
    folder("Změnit den  ·  " + day.strftime("%d.%m.%Y"), action="tvguide", channel="films",
           **({"view":"groups"} if params.get("view")!="all" else {"view":"all"}))
    folder("Kompletní program, seriály a archiv PVR", action="tvguide")
    order = ["filmove","ceske","slovenske"] + list(GROUPS)[3:]
    if params.get("view") != "all" and not group:
        for key in order:
            folder(GROUPS[key] + " stanice", action="tvguide", channel="films",
                   day=day.isoformat(), group=key, view="groups")
        folder("Všechny stanice (načíst)", action="tvguide", channel="films",
               day=day.isoformat(), view="all")
        return
    failed, seen = [], set()

    def stations_for(key, stations):
        if not valid_schedule(stations):
            raise ValueError("Invalid group")
        for code,(name,rows) in stations.items():
            if code in seen:
                continue
            count = sum(1 for start,_,_,movie,*_extra in rows if movie and 0 <= start <= 1380)
            seen.add(code)
            folder(name + (" (uloženo)" if isinstance(stations, SavedSchedule) else "") + "  ·  " + str(count), action="tvguide", channel="films",
                   day=day.isoformat(),group=key,station=code)

    def report_failure(key, exc):
        failed.append(GROUPS[key])
        # Do not log request URLs or HTML; retain exception type for diagnosis.
        _warn("group %s: %s" % (key, type(exc).__name__))

    if group:
        if group not in GROUPS:
            info("Neznámá skupina stanic", "Vyber skupinu z nabídky TV programu.")
            return
        try:
            stations_for(group, schedule(root,group,day))
        except (OSError,ValueError,RuntimeError,TypeError,KeyError,HTTPException,RecursionError) as exc:
            report_failure(group, exc)
            if isinstance(exc, ScheduleUnavailable):
                info("Příčina nedostupnosti TV programu", str(exc))
            folder("Zkusit skupinu znovu", action="tvguide", channel="films", day=day.isoformat(), group=group, view="groups")
        folder("Vybrat jinou skupinu",action="tvguide",channel="films",
               day=day.isoformat(),view="groups")
    else:
        try:
            with ThreadPoolExecutor(max_workers=3) as pool:
                jobs = {key:pool.submit(schedule, root, key, day) for key in order}
                for key, job in jobs.items():
                    try:
                        stations_for(key,job.result())
                    except (OSError,ValueError,RuntimeError,TypeError,KeyError,HTTPException,RecursionError) as exc:
                        report_failure(key, exc)
        except (OSError, RuntimeError) as exc:
            _warn("pool: " + type(exc).__name__)
            info("Hromadné načítání není dostupné", "Vyber jednu skupinu stanic.")
            folder("Vybrat skupinu stanic",action="tvguide",channel="films",
                   day=day.isoformat(),view="groups")
    if failed:
        info("Nedostupné skupiny", ", ".join(failed))
        if not group and not seen:
            folder("Vybrat skupinu stanic",action="tvguide",channel="films",
                   day=day.isoformat(),view="groups")


def part_title(title):
    match = re.search(r"\s+(?:\((\d{1,2})\)|(\d{1,2})\.\s*část)\s*$", title, re.I)
    if match:
        return title[:match.start()], str(int(match[1] or match[2]))
    return title, ""


def exact_movies(items, title, year):
    import unicodedata

    def key(text):
        text, part = part_title(text or "")
        value = unicodedata.normalize("NFKD", text or "").casefold()
        value = "".join(c for c in value if not unicodedata.combining(c))
        tokens = re.findall(r"[^\W_]+", value)
        if part:
            tokens.append(part)
        return tuple(tokens)

    wanted = key(title)
    return [row for row in items if wanted
            and wanted in (key(row.get("name")), key(row.get("original_name")))
            and (not year or str(row.get("year")) == year)]
