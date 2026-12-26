"""User-supplied season intro markers: never guess or automatically seek."""
import json
import math
import re
from .cache_io import atomic_json

MAX_START = 600
MAX_LENGTH = 180
MAX_MARKERS = 1000


def key(tmdb_id, season):
    a, b = str(tmdb_id or ""), str(season or "")
    if not re.fullmatch(r"[0-9]{1,12}", a) or not re.fullmatch(r"[0-9]{1,4}", b):
        raise ValueError("Invalid series identity")
    if int(a) <= 0 or int(b) <= 0:
        raise ValueError("Special seasons and unknown shows are unsupported")
    return "%d:%d" % (int(a), int(b))


def seconds(value):
    s = str(value).strip()
    if re.fullmatch(r"[0-9]{1,4}", s):
        return int(s)
    if re.fullmatch(r"[0-9]{1,2}:[0-5][0-9]", s):
        m, sec = map(int, s.split(":"))
        return m * 60 + sec
    raise ValueError("Use seconds or MM:SS")


def validate(start, end):
    if (type(start) is not int or type(end) is not int or
            not 0 <= start <= MAX_START or not 3 <= end-start <= MAX_LENGTH):
        raise ValueError("Invalid intro interval")
    return {"start": start, "end": end}


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict) or len(data) > MAX_MARKERS:
        raise ValueError("Invalid intro markers")
    result = {}
    for k, row in data.items():
        a, b = k.split(":", 1)
        if key(a, b) != k or not isinstance(row, dict):
            raise ValueError("Invalid intro marker")
        result[k] = validate(row.get("start"), row.get("end"))
    return result


def lookup(path, tmdb_id, season):
    return load(path).get(key(tmdb_id, season))


def edit(path, tmdb_id, season, start=None, end=None):
    k = key(tmdb_id, season)
    data = load(path)
    if start is None and end is None:
        data.pop(k, None)
    else:
        if k not in data and len(data) >= MAX_MARKERS:
            raise ValueError("Marker limit")
        data[k] = validate(start, end)
    atomic_json(path, data)


def can_offer(marker, position, total):
    """Offer only while inside the chosen intro interval, far from the ending."""
    try:
        m = validate(marker["start"], marker["end"])
        return (math.isfinite(position) and math.isfinite(total) and
                m["start"] <= position < m["end"] - 2 and
                total >= m["end"] + 30 and m["end"] <= total * .5)
    except (ValueError, KeyError, TypeError):
        return False


def format_time(seconds_value):
    return "%02d:%02d" % divmod(seconds_value, 60)
