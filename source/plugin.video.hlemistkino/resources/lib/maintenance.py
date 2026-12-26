"""Public maintenance status. Network errors leave the add-on available."""
import json
import urllib.request
URL = "https://hlemistcz.github.io/Hlemist.kino/hlemist-status.json"
def is_paused():
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "Hlemist.kino/0.4.5", "Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=3) as response:
            data = json.loads(response.read(4096).decode("utf-8"))
        return isinstance(data, dict) and data.get("paused") is True
    except (OSError, ValueError, UnicodeError):
        return False
