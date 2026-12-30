"""Local calendar, Kodi PVR guide and daily Czech Television listings."""
import datetime as dt
import json
import os
import re
import time
import tempfile
import urllib.request
import xml.etree.ElementTree as ET

CT = {"ct1":"ČT1", "ct2":"ČT2", "ct24":"ČT24", "ct4":"ČT sport", "ct5":"ČT :D", "ct6":"ČT art"}
DAYS = ("Po", "Út", "St", "Čt", "Pá", "So", "Ne")


def calendar(today):
    for n in range(-5, 15):
        day = today + dt.timedelta(days=n)
        label = {-1:"Včera", 0:"Dnes", 1:"Zítra"}.get(n, DAYS[day.weekday()])
        yield day, "%s  ·  %s" % (label, day.strftime("%d.%m.%Y"))


def rpc(kodi, method, **params):
    reply = json.loads(kodi.executeJSONRPC(json.dumps(dict(jsonrpc="2.0", id=1, method=method, params=params))))
    if not isinstance(reply, dict) or "error" in reply or "result" not in reply:
        raise ValueError(method)
    return reply["result"]


def broadcasts(kodi, channel):
    result = rpc(kodi, "PVR.GetBroadcasts", channelid=int(channel),
                 properties=["starttime","endtime","plot"])
    if not isinstance(result, dict) or not isinstance(result.get("broadcasts", []), list):
        raise ValueError("PVR.GetBroadcasts")
    rows = result.get("broadcasts", [])
    for row in rows:
        try:
            def local(field):
                # Fixed-width Kodi JSON-RPC UTC timestamp, without the embedded
                # datetime.strptime dependency that can fail after interpreter reload.
                match = re.fullmatch(r"([0-9]{4})-([0-9]{2})-([0-9]{2}) ([0-9]{2}):([0-9]{2}):([0-9]{2})", row[field])
                if not match:
                    raise ValueError("Invalid PVR timestamp")
                return dt.datetime(*map(int, match.groups()), tzinfo=dt.timezone.utc).astimezone()
            yield local("starttime"), local("endtime"), row.get("title") or row["label"], row.get("plot",""), int(row["broadcastid"])
        except (KeyError, TypeError, ValueError):
            continue


def parse_ct(data, channel, day):
    root = ET.fromstring(data)
    if root.get("datum_vysilani") != day.isoformat() or root.get("kanal") != channel:
        raise ValueError("date")
    rows = []
    for item in root.findall("porad"):
        title = item.findtext("nazvy/nazev")
        if not title:
            continue
        label = item.findtext("cas","") + "  " + title
        if item.findtext("datum") != day.isoformat():
            label = "+1  " + label
        detail = "\n".join(filter(None, (item.findtext(key) for key in
            ("datum","cas","nazvy/nadtitul","nazvy/nazev","nazvy/nazev_casti","noticka","linky/program","linky/ivysilani"))))
        rows.append((label, detail))
    return rows


def ct_day(root, channel, day):
    if channel not in CT:
        raise ValueError("channel")
    cache = os.path.join(root, "ct-guide")
    os.makedirs(cache, exist_ok=True)
    path = os.path.join(cache, channel + "-" + day.isoformat() + ".xml")
    now = time.time()
    old = []
    try:
        with open(path, "rb") as f:
            old = parse_ct(f.read(4000000), channel, day)
        if old and (day < dt.date.today() or now-os.path.getmtime(path) < 14400):
            return old, ""
    except (OSError, ValueError, ET.ParseError):
        pass
    if dt.date.today() >= dt.date(2027,1,1) and day < dt.date.today():
        return [], "ČT už neposkytuje starší dny. Zkus TV službu Kodi."
    # One shared request per minute, including simultaneous Kodi invocations.
    lock = os.path.join(cache, "request")
    from .news_lock import locked
    with locked(lock + ".guard") as acquired:
        if not acquired or (os.path.isfile(lock) and time.time()-os.path.getmtime(lock) < 60):
            return old, "ČT povoluje jeden dotaz za minutu. Zkus to za chvíli."
        with open(lock, "wb"):
            pass
    url = "https://www.ceskatelevize.cz/services-old/programme/xml/schedule.php?user=test&date=%s&channel=%s"
    try:
        with urllib.request.urlopen(url % (day.strftime("%d.%m.%Y"),channel),timeout=10) as response:
            data = response.read(4000000)
        rows = parse_ct(data, channel, day)
        if not rows:
            return old, "ČT zatím program neposkytla."
        with tempfile.NamedTemporaryFile(dir=cache,delete=False) as f:
            f.write(data)
        os.replace(f.name,path)
        for name in os.listdir(cache):
            if name.endswith(".xml") and name.split("-")[0] in CT:
                try:
                    if dt.date.fromisoformat(name.split("-",1)[1][:-4]) < dt.date.today()-dt.timedelta(days=5):
                        os.unlink(os.path.join(cache,name))
                except (ValueError,OSError):
                    pass
        return rows, ""
    except (OSError, ValueError, ET.ParseError):
        return old, "Program ČT se nepodařilo aktualizovat."


def show(params, kodi, root, folder, info, item):
    today = dt.date.today()
    channel = params.get("channel","")
    from . import tv_stations
    if not channel:
        for group, label in tv_stations.GROUPS.items():
            folder(label + " stanice", action="tvguide", channel=group)
        for key, label in CT.items():
            folder(label + "  ·  program ČT", action="tvguide", channel=key)
        try:
            result = rpc(kodi, "PVR.GetChannels", channelgroupid="alltv")
            channels = result.get("channels",[]) if isinstance(result, dict) else []
            channels = [ch for ch in channels if isinstance(ch, dict) and isinstance(ch.get("label"), str)
                        and type(ch.get("channelid")) is int and ch["channelid"] > 0] if isinstance(channels, list) else []
        except (ValueError, RuntimeError, TypeError, OSError):
            channels = []
        for ch in channels:
            folder(ch["label"] + "  ·  TV služba Kodi",action="tvguide",channel=str(ch["channelid"]))
        if not channels:
            info("Další stanice a archiv", "Pro další stanice a zpětné přehrávání nastav TV službu PVR v Kodi.")
        return
    dates = dict(calendar(today))
    if not params.get("day"):
        for day in sorted(dates, key=lambda x:(x!=today,x)):
            if channel in CT and today >= dt.date(2027,1,1) and day < today:
                if not os.path.isfile(os.path.join(root, "ct-guide", channel + "-" + day.isoformat() + ".xml")):
                    continue
            folder(dates[day], action="tvguide",channel=channel,day=day.isoformat(),
                   **({"view":params["view"]} if params.get("view") in ("groups","all") else {}))
        return
    day = today if params["day"] == "today" else dt.date.fromisoformat(params["day"])
    if day not in dates:
        info("Datum je mimo rozsah", "Vyber den znovu.")
        return
    if channel == "films":
        return tv_stations.films(params,root,day,folder,info)
    if channel in tv_stations.GROUPS:
        return tv_stations.display(params,root,channel,day,folder,info)
    if channel in CT:
        rows, note = ct_day(root,channel,day)
        if note:
            info(note, "Načtené dny zůstávají uložené v zařízení.")
        for label, detail in rows:
            info(label, detail)
        return
    now = dt.datetime.now().astimezone()
    try:
        rows = sorted(r for r in broadcasts(kodi,channel) if r[0].date()==day)
    except (ValueError, RuntimeError, TypeError, OSError):
        info("TV služba Kodi není dostupná", "Veřejný TV program lze otevřít bez PVR.")
        folder("Veřejný TV program", action="tvguide", channel="films", day="today", view="groups")
        return
    if not rows:
        info("Pro tento den chybí program", "Zkontroluj rozsah EPG v Kodi a dostupnost u poskytovatele.")
    for start,end,title,plot,bid in rows:
        label = start.strftime("%H:%M") + "  " + title
        if end <= now:
            item(label, title, plot, bid, channel, day.isoformat())
        else:
            info(("▶ " if start <= now else "") + label, title + "\n" + plot)


def replay(kodi, params):
    bid = int(params["bid"])
    now = dt.datetime.now().astimezone()
    for start,end,_,_,identity in broadcasts(kodi,params["channel"]):
        if (identity == bid and start.date().isoformat()==params["day"] and end <= now
                and 0 <= (now.date()-start.date()).days <= 5):
            if rpc(kodi,"PVR.GetBroadcastIsPlayable",broadcastid=bid) is True:
                return rpc(kodi,"Player.Open",item={"broadcastid":bid}) == "OK"
    return False
