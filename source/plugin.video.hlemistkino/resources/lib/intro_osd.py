"""Non-modal intro marker data for Kodi player skins and user-invoked seek."""
import json
import math
import time
from . import intro_markers

WINDOW = 10000
SESSION = "HlemistKino.IntroSession"
RANGE = "HlemistKino.IntroRange"
AVAILABLE = "HlemistKino.IntroAvailable"
END = "HlemistKino.IntroEnd"
TTL = 4


def marker_fits(marker,total):
    try:
        m=intro_markers.validate(marker["start"],marker["end"])
        return math.isfinite(total) and total >= m["end"]+30 and m["end"] <= total*.5
    except (ValueError,TypeError,KeyError):
        return False


def range_text(marker,total):
    if not marker_fits(marker,total):
        return ""
    return "%.6f,%.6f"%(100*marker["start"]/total,100*marker["end"]/total)


def data(marker,position,total,viewer,media_key,now=None):
    if not marker_fits(marker,total) or not viewer or not media_key:
        return None
    now=time.time() if now is None else now
    return {"marker":marker,"viewer":viewer,"key":media_key,"until":now+TTL,
            "range":range_text(marker,total),
            "available":intro_markers.can_offer(marker,position,total)}


def publish(window,record):
    if not record:
        clear(window)
        return
    window.setProperty(SESSION,json.dumps(record,separators=(",",":")))
    window.setProperty(RANGE,record["range"])
    window.setProperty(AVAILABLE,"true" if record["available"] else "false")
    window.setProperty(END,intro_markers.format_time(record["marker"]["end"]))


def clear(window):
    for name in (SESSION,RANGE,AVAILABLE,END):
        window.clearProperty(name)


def target(record,viewer,media_key,position,total,now=None):
    """No seek based on arbitrary arguments; require a fresh matching HK session."""
    now=time.time() if now is None else now
    try:
        if (record["viewer"] != viewer or record["key"] != media_key or
                not math.isfinite(record["until"]) or not now <= record["until"] <= now+TTL+1):
            return None
        m=record["marker"]
        return float(m["end"]) if intro_markers.can_offer(m,position,total) else None
    except (KeyError,TypeError,ValueError):
        return None


def read(window):
    try:
        record=json.loads(window.getProperty(SESSION))
        return record if isinstance(record,dict) else {}
    except (ValueError,TypeError):
        return {}
