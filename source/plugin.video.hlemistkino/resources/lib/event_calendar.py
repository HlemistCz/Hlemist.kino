"""Small public calendar cache. No network access from directory callbacks."""
import datetime as dt
import html
import json
import os
import re
import time
import urllib.request
from .cache_io import atomic_json

URL = "https://oktagonmma.com/cs/events/"
LIMIT = 2 * 1024 * 1024


def parse(page):
    page = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", page)
    plain = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())
    events = {}
    for part in re.split(r"\bOKTAGON\s+", plain, flags=re.I)[1:]:
        match = re.match(r"(\d{2,4})(?![\d.])[^0-9]{0,110}?(\d{1,2})\.\s*(\d{1,2})\.\s*(20\d\d)\b", part)
        if match:
            number, day, month, year = map(int, match.groups())
            try:
                events[str(number)] = dt.date(year, month, day).isoformat()
            except ValueError:
                continue
    return events


def read(root):
    path = os.path.join(root, "oktagon_dates.json")
    try:
        with open(path, encoding="utf-8") as file:
            data = json.loads(file.read(16384))
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {}


def latest(root, today=None):
    today = today or dt.date.today()
    result = 100
    for key, value in read(root).items():
        try:
            if re.fullmatch(r"[1-9]\d{2,3}", key) and dt.date(2026,12,29) < dt.date.fromisoformat(value) < today:
                result = max(result, int(key))
        except (ValueError, TypeError):
            continue
    return result


def refresh(root):
    path = os.path.join(root, "oktagon_dates.json")
    try:
        if 0 <= time.time() - os.path.getmtime(path) < 86400:
            return
    except OSError:
        pass
    with urllib.request.urlopen(URL, timeout=4) as response:
        if response.geturl().split("?")[0].rstrip("/") != URL.rstrip("/"):
            return
        raw = response.read(LIMIT+1)
    if len(raw) > LIMIT:
        return
    events = parse(raw.decode("utf-8"))
    if events:
        today = dt.date.today().isoformat()
        old = {k:v for k,v in read(root).items() if isinstance(v,str) and v < today}
        old.update(events)
        atomic_json(path, dict(sorted(old.items(), key=lambda x:x[1])[-50:]))
