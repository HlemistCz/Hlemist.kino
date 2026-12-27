"""Cache a short-lived status in Kodi's home window across plugin calls."""
import json
import time
import urllib.request
from http.client import HTTPException

URL = "https://hlemistcz.github.io/Hlemist.kino/hlemist-status.json"
KEY = "plugin.video.hlemistkino.maintenance.v1"


def is_paused():
    window = None
    now = time.monotonic()
    try:
        import xbmcgui
        window = xbmcgui.Window(10000)
        at, state = window.getProperty(KEY).split("|")
        if state in ("0", "1", "offline") and 0 <= now - float(at) < (30 if state == "offline" else 60):
            return state == "1"
    except (ImportError, AttributeError, RuntimeError, TypeError, ValueError):
        pass
    state = "offline"
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "Hlemist.kino", "Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=3) as response:
            data = json.loads(response.read(4096).decode("utf-8"))
        if isinstance(data, dict):
            state = "1" if data.get("paused") is True else "0"
    except (OSError, ValueError, HTTPException):
        pass
    if window is not None:
        try:
            window.setProperty(KEY, str(now) + "|" + state)
        except (AttributeError, RuntimeError):
            pass
    return state == "1"
