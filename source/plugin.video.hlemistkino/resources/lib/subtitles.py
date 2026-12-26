# -*- coding: utf-8 -*-
"""OpenSubtitles.com REST API client for Hlemist.kino (Kodi Python 3)."""
import json
from resources.lib.privacy import safe_error
import hashlib
import os
import re
import urllib.parse
import urllib.request
import xbmcaddon
import xbmcvfs

ADDON = xbmcaddon.Addon("plugin.video.hlemistkino")
BASE = "https://api.opensubtitles.com/api/v1"
UA = "HlemistKino/0.4.4.52 Kodi"
MAX_BYTES = 8 * 1024 * 1024


class SubtitleError(Exception):
    pass


def _request(path, method="GET", payload=None, token=None):
    api_key = ADDON.getSetting("opensubtitles_api_key").strip()
    if not api_key:
        raise SubtitleError("V nastavení doplňku zadej OpenSubtitles API klíč.")
    headers = {"Api-Key": api_key, "User-Agent": UA, "Accept": "application/json"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=8) as response:
            raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise SubtitleError("Příliš velká odpověď API.")
        return json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise SubtitleError("OpenSubtitles: %s" % type(exc).__name__) from None


def check_access():
    # Read-only: exercise the same API as subtitle search, without downloading.
    _request("/subtitles?" + urllib.parse.urlencode({"imdb_id": "0133093", "languages": "cs,sk", "per_page": 1}))
    return "vyhledávání odpovídá (stažení se netestuje)"


def search(title, language="cs", imdb_id="", season=None, episode=None, limit=20):
    """Search titles; no account login required, application API key required."""
    params = {"query": title, "languages": language, "order_by": "download_count",
              "order_direction": "desc", "per_page": min(max(int(limit), 1), 40)}
    if imdb_id:
        params["imdb_id"] = imdb_id
    if season is not None:
        params["season_number"] = int(season)
    if episode is not None:
        params["episode_number"] = int(episode)
    result = _request("/subtitles?" + urllib.parse.urlencode(params))
    rows = []
    for item in result.get("data", []):
        attrs = item.get("attributes", {})
        files = attrs.get("files") or []
        if not files:
            continue
        file_id = files[0].get("file_id")
        if not file_id:
            continue
        rows.append({
            "file_id": file_id,
            "file_name": files[0].get("file_name", ""),
            "language": (attrs.get("language", "") or "").lower(),
            "release": attrs.get("release", ""),
            "downloads": attrs.get("download_count", 0),
            "hearing_impaired": attrs.get("hearing_impaired", False),
            "fps": attrs.get("fps"),
        })
    return rows


def download(file_id, fps=None):
    """Download selected subtitle to Kodi profile and return its local path."""
    username = ADDON.getSetting("opensubtitles_user").strip()
    password = ADDON.getSetting("opensubtitles_pass")
    token = None
    if username and password:
        login = _request("/login", method="POST",
                         payload={"username": username, "password": password})
        token = login.get("token")
    result = _request("/download", method="POST",
                      payload={"file_id": int(file_id), "sub_format": "srt",
                               "force_download": 1}, token=token)
    link = result.get("link")
    if not link:
        raise SubtitleError(result.get("message", "OpenSubtitles nevrátil odkaz ke stažení."))
    req = urllib.request.Request(link, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            content = response.read(MAX_BYTES + 1)
    except Exception as exc:
        raise SubtitleError("Stažení titulků selhalo: %s" % type(exc).__name__) from None
    if len(content) > MAX_BYTES:
        raise SubtitleError("Soubor titulků je příliš velký.")
    if not content:
        raise SubtitleError("Stažený soubor titulků je prázdný.")
    # OpenSubtitles may return either the requested SRT directly or a ZIP
    # archive containing the subtitle. Extract only an SRT member; never use
    # archive paths as filesystem destinations.
    if content[:2] == b"PK":
        import io
        import zipfile
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                members = [n for n in archive.namelist()
                           if n.lower().endswith(".srt") and not n.endswith("/")]
                if not members:
                    raise SubtitleError("Stažený archiv neobsahuje soubor SRT.")
                if len(members) != 1 or archive.getinfo(members[0]).file_size > MAX_BYTES:
                    raise SubtitleError("Nejednoznačný nebo příliš velký archiv titulků.")
                content = archive.read(members[0])
        except SubtitleError:
            raise
        except Exception as exc:
            raise SubtitleError("Archiv titulků nelze otevřít: %s" % safe_error(exc))
    if not content or b"<html" in content[:512].lower() or b"{\"" in content[:32]:
        raise SubtitleError("OpenSubtitles nevrátil platný soubor titulků SRT.")
    content = normalize_srt(content)
    folder = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))
    if not os.path.isdir(folder):
        os.makedirs(folder, exist_ok=True)
    safe_title = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(file_id))[:24] or "subtitle"
    digest = hashlib.sha256((str(file_id) + "|").encode("utf-8") + content).hexdigest()[:10]
    path = os.path.join(folder, "external_%s_%s.srt" % (safe_title, digest))
    with open(path, "wb") as stream:
        stream.write(content)
    return path


def normalize_srt(content):
    if not content or len(content) > MAX_BYTES:
        raise SubtitleError("Prázdný nebo příliš velký soubor titulků.")
    encodings = ("utf-16",) if content.startswith((b"\xff\xfe", b"\xfe\xff")) else ("utf-8-sig", "cp1250")
    for encoding in encodings:
        try:
            text = content.decode(encoding)
            break
        except UnicodeError:
            continue
    else:
        raise SubtitleError("Neznámé kódování titulků.")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if "\x00" in text:
        raise SubtitleError("Neplatný text titulků.")
    pattern = r"(?m)^[ \t]*(\d{2,}):([0-5]\d):([0-5]\d)[,.](\d{3})[ \t]*-->[ \t]*(\d{2,}):([0-5]\d):([0-5]\d)[,.](\d{3})(?=[ \t\n]|$)"
    matches = list(re.finditer(pattern, text))
    def milliseconds(parts):
        h, m, sec, ms = map(int, parts)
        return ((h * 60 + m) * 60 + sec) * 1000 + ms
    if not matches or any(milliseconds(m.groups()[:4]) >= milliseconds(m.groups()[4:]) for m in matches):
        raise SubtitleError("Soubor neobsahuje platné časování SRT.")
    text = re.sub(pattern, lambda m: "%s:%s:%s,%s --> %s:%s:%s,%s" % m.groups(), text)
    return text.encode("utf-8")


def rank_results(rows, filename):
    def tokens(value):
        return set(re.findall(r"[a-z0-9]+", str(value or "").lower()))
    source = tokens(filename)
    def score(row):
        release = tokens(row.get("release") or row.get("file_name"))
        overlap = len(source & release) / max(1, len(release))
        return (row.get("language") in ("cs", "cz"), overlap, not row.get("hearing_impaired"), row.get("downloads") or 0)
    return sorted((r for r in rows if r.get("language") in ("cs", "cz", "sk")), key=score, reverse=True)
