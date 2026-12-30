# -*- coding: utf-8 -*-
"""Independent provider adapters for Hlemist.kino (Kodi Python 3)."""
import json
from resources.lib.privacy import safe_error, FastShareLoginError
from concurrent.futures import ThreadPoolExecutor
import hashlib
import time
import unicodedata
import re
import urllib.parse
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET

import os
try:
    _VERSION = ET.parse(os.path.join(os.path.dirname(__file__), "..", "..", "addon.xml")).getroot().get("version", "unknown")
except (OSError, ET.ParseError):
    _VERSION = "unknown"
UA = "HlemistKino/%s Kodi" % _VERSION


def _request(url, data=None, headers=None, timeout=18):
    h = {"User-Agent": UA}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()


def _clean(name):
    name = str(name or "")
    # Provider JSON can contain escaped lone surrogates. Such names are not
    # representable by Kodi's UTF-8 API and must not reach route construction.
    if re.search(r"[\x00\ud800-\udfff]", name):
        return ""
    return re.sub(r"\s+", " ", name).strip()


_LANG = r"(cz|cze|czech|cesky|sk|slo|slovak|slovensky)"
_LMAP = {"cz": "CZ", "cze": "CZ", "czech": "CZ", "cesky": "CZ", "sk": "SK", "slo": "SK", "slovak": "SK", "slovensky": "SK"}
_SUB = r"(tit|titulky|titulek|sub|subs|subtitles)"
_DUB = r"(dab|dabing|dabovano|dub|audio)"


def language_tags(name):
    """Guess audio/subtitle languages from a file name (heuristic, not verified from the file)."""
    s = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode("ascii").lower()
    s = re.sub(r"[._\-+\[\]()]+", " ", s)
    tags = []

    def take(pattern, label_fn):
        nonlocal s
        for m in re.finditer(pattern, s):
            label = label_fn(m)
            if label not in tags:
                tags.append(label)
        s = re.sub(pattern, " ", s)

    take(r"\b%s\s*%s\b" % (_LANG, _SUB), lambda m: _LMAP[m.group(1)] + " tit.")
    take(r"\b%s\s*%s\b" % (_SUB, _LANG), lambda m: _LMAP[m.group(2)] + " tit.")
    take(r"\b%s\s*%s\b" % (_LANG, _DUB), lambda m: _LMAP[m.group(1)] + " dabing")
    take(r"\b(dab|dabing|dabovano|dub)\s*%s\b" % _LANG, lambda m: _LMAP[m.group(2)] + " dabing")
    take(r"\b(dabing|dabovano)\b", lambda m: "dabing")
    take(r"\b(titulky|titulek)\b", lambda m: "tit.")
    take(r"\b%s\b" % _LANG, lambda m: _LMAP[m.group(1)])
    if re.search(r"\b(dual|multi)\b", s):
        tags.append("multi")
    return tags


def fastshare_account(username, password):
    """Return session and account information from the supported Kodi API."""
    username = (username or "").strip()
    if not username or not password:
        raise FastShareLoginError("missing")
    login_params = urllib.parse.urlencode({
        "process": "login", "login": username, "password": password,
    })
    for attempt in range(2):
        try:
            raw = _request("https://fastshare.cz/api/api_kodi.php?" + login_params, timeout=10)
            login_data = json.loads(raw.decode("utf-8-sig"))
            break
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise FastShareLoginError("session") from None
            if exc.code == 429:
                raise FastShareLoginError("limited") from None
            if attempt or exc.code not in (502, 503, 504):
                raise FastShareLoginError("network") from None
        except (TimeoutError, ConnectionError, urllib.error.URLError):
            if attempt:
                raise FastShareLoginError("network") from None
        except (ValueError, TypeError, AttributeError):
            raise FastShareLoginError("response") from None
        time.sleep(0.5)
    if not isinstance(login_data, dict):
        raise FastShareLoginError("response")
    user = login_data.get("user")
    auth_hash = user.get("hash") if isinstance(user, dict) else None
    if not isinstance(auth_hash, str) or not auth_hash.strip():
        raise FastShareLoginError("session")
    data = user.get("data")
    try:
        credit = int(data.get("value")) if isinstance(data, dict) else None
        if credit is not None and credit < 0:
            credit = None
    except (ValueError, TypeError):
        credit = None
    return {"hash": auth_hash, "credit_mb": credit,
            "unlimited": str(user.get("unlimited", "")).lower() in ("true", "1")}


def fastshare_login(username, password):
    return fastshare_account(username, password)["hash"]


def fastshare_top(username, password):
    """Return FastShare's official top/currently-downloading listing."""
    auth_hash = fastshare_login(username, password)
    raw = _request(
        "https://fastshare.cz/api/api_kodi.php?process=top&kodi=1",
        headers={"Accept": "application/json"},
    )
    payload = json.loads(raw.decode("utf-8-sig"))
    block = payload.get("search") if isinstance(payload, dict) else None
    if not isinstance(block, dict) or payload.get("error") or block.get("error"):
        raise FastShareLoginError("search")
    files = block.get("file", [] if str(block.get("count")) == "0" else None)
    if not isinstance(files, (list, dict)):
        raise FastShareLoginError("search")
    if isinstance(files, dict):
        files = [files]
    results = []
    for field in ("count", "total"):
        if field in block:
            _validate_page(str(block[field]), len(files), 200)
    for item in files:
        if not isinstance(item, dict) or not isinstance(item.get("filename"), str) or not item["filename"].strip():
            raise FastShareLoginError("search")
        name = _clean(item.get("filename"))
        direct = str(item.get("download_url") or "").strip()
        if not name or not direct:
            continue
        data = item.get("data") or {}
        duration = item.get("duration") or {}
        size = data.get("value", "") if isinstance(data, dict) else data
        seconds = duration.get("value", "") if isinstance(duration, dict) else duration
        results.append({
            "name": name,
            "source": "FastShare",
            "url": direct + fastshare_cookie_suffix(auth_hash),
            "size": size,
            "duration": seconds,
            "resolution": item.get("resolution", ""),
            "uploaded_date": item.get("uploaded_date", ""),
            "thumbnail": item.get("thumbnail", ""),
            "position": item.get("position", ""),
        })
    return results


def fastshare_cookie_suffix(auth_hash):
    """Kodi URL header suffix used to play a FastShare link with the account session."""
    return "|Cookie=" + urllib.parse.quote_plus("FASTSHARE=" + str(auth_hash))


class InvalidPage(ValueError):
    """Provider returned malformed or incomplete search data."""


def _validate_page(total, actual, limit, offset=0):
    if total is None:
        return
    if not re.fullmatch(r"[0-9]{1,12}", str(total).strip()):
        raise InvalidPage("Neplatný počet výsledků.")
    expected = min(limit, max(0, int(total) - offset))
    if actual != expected:
        raise InvalidPage("Neúplná nebo rozporná stránka výsledků.")


class FastSharePageError(InvalidPage):
    """Safe structured diagnostics, independent of remote error messages."""
    def __init__(self, reason, actual=None, count=None, total=None):
        self.reason, self.actual, self.count, self.total = reason, actual, count, total
        super().__init__(reason)

    def detail(self):
        label = {"invalid": "neplatný počet položek", "contradiction": "rozporné počty položek",
                 "empty": "prázdná stránka přes hlášené výsledky", "partial": "neúplná nebo omezená stránka"}[self.reason]
        numbers = ["vráceno %d" % self.actual] if self.actual is not None else []
        for name, value in (("count", self.count), ("total", self.total)):
            if value is not None:
                numbers.append("%s %d" % (name, value))
        return label + (" (" + ", ".join(numbers) + ")" if numbers else "")


def _fastshare_page_status(block, actual, limit=200):
    # The legacy client consumes search.file, not a guaranteed page size.
    # Positive, structurally valid rows can be retained as partial evidence;
    # never treat a contradictory or empty positive-count response as success.
    values = {}
    for key in ("count", "total"):
        if key in block:
            value = str(block[key]).strip()
            if not re.fullmatch(r"[0-9]{1,12}", value):
                raise FastSharePageError("invalid", actual)
            values[key] = int(value)
    count, total = values.get("count"), values.get("total")
    if (any(v < actual for v in values.values()) or
            (count is not None and total is not None and count > total)):
        raise FastSharePageError("contradiction", actual, count, total)
    expected = min(limit, max(values.values(), default=actual))
    if actual < expected:
        if actual == 0:
            raise FastSharePageError("empty", actual, count, total)
        return FastSharePageError("partial", actual, count, total)
    return None


def _fastshare_classic(term, username, password, auth_hash=None):
    """Use the same authenticated API flow as the official FastShare Kodi addon."""
    auth_hash = auth_hash or fastshare_login(username, password)
    search_params = urllib.parse.urlencode({
        "process": "search",
        "pagination": 200,
        "term": term,
        "adult": "false",
    })
    raw = _request("https://fastshare.cz/api/api_kodi.php?" + search_params)
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except ValueError:
        raise FastShareLoginError("search") from None
    block = data.get("search") if isinstance(data, dict) else None
    for part in (data, block):
        if not isinstance(part, dict):
            raise FastShareLoginError("search")
        code = str(part.get("code") or part.get("status") or "").lower()
        if code in ("401", "403"):
            raise FastShareLoginError("session")
        if code == "429":
            raise FastShareLoginError("limited")
        if (part.get("error") not in (False, None, "", "0", [], {})
                or part.get("errors") or part.get("success") is False
                or code in ("error", "failed", "fail", "false")
                or (code.isdigit() and int(code) >= 400)):
            raise FastShareLoginError("search")
    files = block.get("file")
    if files is None and str(block.get("count")) == "0":
        files = []
    if isinstance(files, dict):
        files = [files]
    if not isinstance(files, list):
        raise FastShareLoginError("search")
    results = []
    page_status = _fastshare_page_status(block, len(files))
    for item in files:
        if not isinstance(item, dict) or not isinstance(item.get("filename"), str) or not _clean(item["filename"]):
            raise FastShareLoginError("search")
        name = _clean(item.get("filename"))
        direct = item.get("download_url") or ""
        if direct and (not isinstance(direct, str) or not re.fullmatch(r"https?://[^/\s|]+[^\s|]*", direct, re.I)):
            raise FastShareLoginError("search")
        metadata_size = item.get("data") or {}
        metadata_duration = item.get("duration") or {}
        size = metadata_size.get("value", "") if isinstance(metadata_size, dict) else metadata_size
        duration = metadata_duration.get("value", "") if isinstance(metadata_duration, dict) else metadata_duration
        if name and direct:
            # The official addon passes the account session as a Kodi URL header.
            stream = direct + fastshare_cookie_suffix(auth_hash)
            results.append({
                "name": name, "source": "FastShare", "url": stream,
                "size": size,
                "duration": duration,
                "resolution": item.get("resolution", ""),
            })
        elif name:
            # Do not advertise a /free/ page as a playable stream.
            results.append({
                "name": name, "source": "FastShare", "url": "",
                "size": size,
                "duration": duration,
                "resolution": item.get("resolution", ""),
            })
    if files and not results:
        raise FastShareLoginError("search")
    return _FastSharePartial(results, page_status) if page_status else results


def _fastshare_json2(term, page=1):
    """Search FastShare through its current JSON search endpoint.

    The public endpoint returns identifiers for free-account results; direct
    download URLs may only be present for eligible premium accounts.
    """
    params = urllib.parse.urlencode({
        "process": "search",
        "term": term,
        "page": max(1, int(page or 1)),
    })
    raw = _request(
        "https://fastshare.cz/api/api_json2.php?" + params,
        headers={"Accept": "application/json"},
    )
    data = json.loads(raw.decode("utf-8-sig"))

    # API responses have appeared with slightly different envelopes.
    files = data
    if isinstance(data, dict):
        for key in ("search", "files", "data", "result"):
            if key in data:
                files = data[key]
                break
    if isinstance(files, dict):
        for key in ("file", "files", "items", "results"):
            if key in files:
                files = files[key]
                break
        else:
            files = [files]
    if not isinstance(files, list):
        files = []

    results = []
    for item in files:
        if not isinstance(item, dict):
            continue
        name = _clean(item.get("filename") or item.get("name") or item.get("title"))
        ident = str(item.get("ident") or item.get("id") or item.get("file_id") or "")
        link = item.get("download_url") or item.get("url") or ""
        if not link and ident:
            link = "https://fastshare.cz/free/?lang=cs&u=" + urllib.parse.quote(ident)
        size = item.get("size", "")
        duration = item.get("duration", "")
        if isinstance(size, dict):
            size = size.get("value", "")
        if isinstance(duration, dict):
            duration = duration.get("value", "")
        results.append({
            "name": name,
            "source": "FastShare",
            "url": link,
            "ident": ident,
            "size": size,
            "duration": duration,
            "resolution": item.get("resolution", ""),
        }) if name else None
    return results


def fastshare_search(term, username="", password=""):
    """Authenticated FastShare search, following the official Kodi addon's API flow."""
    return _fastshare_classic(term, username, password)



def _md5crypt(password, salt):
    """Portable implementation of the traditional $1$ MD5-crypt used by Webshare."""
    magic = b"$1$"
    pw = password.encode("utf-8") if isinstance(password, str) else password
    salt_b = salt.encode("utf-8") if isinstance(salt, str) else salt
    salt_b = salt_b.split(b"$", 1)[0][:8]
    ctx = hashlib.md5()
    ctx.update(pw + magic + salt_b)
    alt = hashlib.md5(pw + salt_b + pw).digest()
    remaining = len(pw)
    while remaining > 0:
        ctx.update(alt[:min(16, remaining)])
        remaining -= 16
    i = len(pw)
    while i:
        if i & 1:
            ctx.update(b"\x00")
        else:
            ctx.update(pw[:1])
        i >>= 1
    digest = ctx.digest()
    for _ in range(1000):
        c = hashlib.md5()
        c.update(pw if _ & 1 else digest)
        if _ % 3:
            c.update(salt_b)
        if _ % 7:
            c.update(pw)
        c.update(digest if _ & 1 else pw)
        digest = c.digest()
    # crypt's custom base64 permutation
    itoa64 = b"./0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    def b64(b2, b1, b0, n):
        v = (b2 << 16) | (b1 << 8) | b0
        out = bytearray()
        for _i in range(n):
            out.append(itoa64[v & 0x3f])
            v >>= 6
        return bytes(out)
    result = (b64(digest[0], digest[6], digest[12], 4) +
              b64(digest[1], digest[7], digest[13], 4) +
              b64(digest[2], digest[8], digest[14], 4) +
              b64(digest[3], digest[9], digest[15], 4) +
              b64(digest[4], digest[10], digest[5], 4) +
              b64(0, 0, digest[11], 2))
    return (magic + salt_b + b"$" + result).decode("ascii")


def _webshare_post(method, params):
    payload = urllib.parse.urlencode(params).encode("utf-8")
    raw = _request("https://webshare.cz/api/%s/" % method, payload, {
        "Accept": "text/xml; charset=UTF-8",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://webshare.cz/",
    })
    root = ET.fromstring(raw)
    if root.findtext("status") != "OK":
        msg = root.findtext("message") or root.findtext("code") or ("Webshare API: " + method)
        raise RuntimeError(msg)
    return root


def webshare_login(username, password):
    """Authenticate locally against Webshare and return its WST session token."""
    if not username or not password:
        raise RuntimeError("Doplň uživatelské jméno a heslo Webshare v Nastavení zdrojů.")
    salt_root = _webshare_post("salt", {"username_or_email": username})
    salt = salt_root.findtext("salt")
    if not salt:
        raise RuntimeError("Webshare nevrátil přihlašovací sůl.")
    crypted = _md5crypt(password, salt)
    password_hash = hashlib.sha1(crypted.encode("utf-8")).hexdigest()
    digest = hashlib.md5((username + ":Webshare:" + password).encode("utf-8")).hexdigest()
    login_root = _webshare_post("login", {
        "username_or_email": username,
        "password": password_hash,
        "digest": digest,
        "keep_logged_in": "1",
    })
    token = login_root.findtext("token")
    if not token:
        raise RuntimeError("Webshare nepředal přihlašovací token.")
    return token


WEBSHARE_PAGE = 50


def webshare_search(term, token, offset=0):
    """Search Webshare and return files identified by their stable file identifier."""
    root = _webshare_post("search", {
        "what": term, "limit": str(WEBSHARE_PAGE), "offset": str(int(offset)),
        "category": "video", "sort": "", "wst": token,
    })
    results = []
    nodes = root.findall("file")
    if (root.tag != "response" or root.findtext("status") != "OK" or root.find("error") is not None
            or root.findtext("total") is None):
        raise InvalidPage("Neplatná odpověď Webshare.")
    _validate_page(root.findtext("total"), len(nodes), WEBSHARE_PAGE, int(offset))
    for node in nodes:
        name = _clean(node.findtext("name"))
        ident = node.findtext("ident") or ""
        if not name or not re.fullmatch(r"[A-Za-z0-9_-]+", ident) or node.findtext("password") not in (None,"0","1"):
            raise InvalidPage("Neúplný záznam Webshare.")
        if name and ident:
            results.append({
                "name": name, "source": "WebShare",
                "protected": (node.findtext("password") or "").strip() == "1",
                "url": "webshare://" + ident, "ident": ident,
                "size": node.findtext("size") or "",
                "votes": node.findtext("positive_votes") or "",
                "resolution": "",
            })
    return results


def webshare_resolve(ident, token):
    """Resolve a Webshare file identifier to a direct video stream URL."""
    root = _webshare_post("file_link", {
        "ident": ident,
        "wst": token,
        "download_type": "video_stream",
        "force_https": "1",
    })
    link = root.findtext("link")
    if not link:
        raise RuntimeError("Webshare nevrátil přímý odkaz na video.")
    return link



# HellSpy public API. Search results keep a stable ID/hash; the signed CDN URL
# is requested only when the user starts playback.
HELLSPY_API = "https://api.hellspy.to/gw/"
HELLSPY_UA = "Mozilla/5.0 (compatible; HlemistKino/%s)" % _VERSION

class _HellspyNoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _safe_nonnegative_int(value):
    """Treat malformed optional provider metadata as unknown, not a search failure."""
    try:
        return max(0, int(value or 0))
    except (ValueError, TypeError, OverflowError):
        return 0


def hellspy_search(term, limit=40, offset=0):
    params = urllib.parse.urlencode({"query": term, "limit": int(limit), "offset": int(offset)})
    req = urllib.request.Request(HELLSPY_API + "search?" + params, headers={
        "Accept": "application/json", "User-Agent": HELLSPY_UA,
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise InvalidPage("Neplatný JSON HellSpy.") from exc

    results = []
    if (not isinstance(payload, dict) or not isinstance(payload.get("items"), list)
            or payload.get("error") or payload.get("errors") or payload.get("success") is False
            or str(payload.get("status", "ok")).lower() not in ("ok","success","200")):
        raise InvalidPage("Neplatná odpověď HellSpy.")
    items = payload["items"]
    for field in ("total","totalCount"):
        if field in payload:
            _validate_page(str(payload[field]), len(items), int(limit), int(offset))
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("objectType"), str) or not item["objectType"]:
            raise InvalidPage("Neplatný záznam HellSpy.")
        if item.get("objectType") != "GWSearchVideo":
            raise InvalidPage("Nerozpoznaný typ záznamu HellSpy.")
        file_id = str(item.get("id") or "")
        file_hash = str(item.get("fileHash") or "")
        name = _clean(item.get("title") or "")
        if not (file_id.isdigit() and re.fullmatch(r"[0-9A-Za-z]+", file_hash) and name and isinstance(item.get("title"), str)):
            raise InvalidPage("Neúplný záznam HellSpy.")
        size = _safe_nonnegative_int(item.get("size"))
        duration = _safe_nonnegative_int(item.get("duration"))
        thumbs = item.get("thumbs") or []
        thumb = next((x for x in thumbs if isinstance(x, str) and x.startswith("https://")), "")
        results.append({
            "name": name, "source": "HellSpy",
            "url": "hellspy://%s/%s" % (file_id, file_hash),
            "ident": file_id, "file_hash": file_hash,
            "size": size, "duration": duration, "thumbnail": thumb,
        })
    return results


def hellspy_resolve(stable_url):
    match = re.fullmatch(r"hellspy://(\d+)/([0-9A-Za-z]+)", str(stable_url or ""))
    if not match:
        raise RuntimeError("Neplatný identifikátor souboru HellSpy.")
    url = HELLSPY_API + "video/%s/%s/download" % (match.group(1), match.group(2))
    req = urllib.request.Request(url, headers={"User-Agent": HELLSPY_UA})
    opener = urllib.request.build_opener(_HellspyNoRedirect)
    link = ""
    # Retry only temporary gateway failures; never retry authorization or rate limits.
    for attempt in range(2):
        try:
            with opener.open(req, timeout=20) as response:
                link = response.headers.get("Location", "")
            break
        except urllib.error.HTTPError as exc:
            link = exc.headers.get("Location", "") if exc.code in (301, 302, 303, 307, 308) else ""
            if link:
                break
            if exc.code in (502, 503, 504) and attempt == 0:
                continue
            raise RuntimeError("HellSpy nevrátil odkaz na video (HTTP %s)." % exc.code)
        except Exception as exc:
            raise RuntimeError("HellSpy: odkaz se nepodařilo získat: %s" % safe_error(exc)[:100])
    if not link or not link.startswith("https://"):
        raise RuntimeError("HellSpy nevrátil platný zabezpečený odkaz na video.")
    return link

def fmt_size(value):
    """Bytes (or an already formatted string) -> '1.4 GB'."""
    s = str(value or "").strip()
    if not s:
        return ""
    if s.isdigit():
        n = int(s)
        if n >= 1 << 30:
            return "%.1f GB" % (n / (1 << 30))
        if n >= 1 << 20:
            return "%d MB" % round(n / (1 << 20))
        return "%d kB" % max(1, round(n / 1024))
    return s


def duration_seconds(value):
    s = str(value or "").strip()
    if s.isdigit():
        return int(s)
    m = re.fullmatch(r"(?:(\d+):)?(\d{1,2}):(\d{2})", s)
    if m:
        return int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
    return 0


def fmt_duration(value):
    sec = duration_seconds(value)
    if not sec:
        return ""
    return "%d:%02d:%02d" % (sec // 3600, sec % 3600 // 60, sec % 60)


def size_bytes(value):
    """Convert provider size (bytes or formatted text) to an integer byte count."""
    s = str(value or "").strip().lower().replace(",", ".")
    if not s:
        return 0
    m = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)\s*(b|bytes?|kb|kib|mb|mib|gb|gib|tb|tib)?", s)
    if not m:
        return 0
    number = float(m.group(1))
    unit = m.group(2) or "b"
    factor = {"b": 1, "byte": 1, "bytes": 1, "kb": 1000, "kib": 1024,
              "mb": 1000**2, "mib": 1024**2, "gb": 1000**3, "gib": 1024**3,
              "tb": 1000**4, "tib": 1024**4}.get(unit, 1)
    return int(number * factor)


def estimated_bitrate(size, duration):
    """Average total file bitrate, not video-only; no network requests."""
    try:
        n, seconds = size_bytes(size), duration_seconds(duration)
        if n <= 0 or seconds <= 0:
            return ""
        rate = n * 8 / seconds / 1_000_000
        return "%.2f Mb/s" % rate if rate >= 0.01 else ""
    except (ValueError, OverflowError, TypeError):
        return ""

def is_playable(item):
    return not item.get("protected") and bool(item.get("url")) and "/free/" not in item["url"]


_QUALITY_RANK = {"4K": 4, "1080p": 3, "720p": 2, "SD": 1}


def quality_of(item):
    """Guess 4K / 1080p / 720p / SD from the API resolution field or the file name."""
    res = str(item.get("resolution") or "")
    nums = [int(n) for n in re.findall(r"\d{3,4}", res)]
    if nums:
        if len(nums) >= 2:
            w, h = nums[:2]
            return "4K" if w >= 3800 or h >= 2000 else "1080p" if w >= 1900 or h >= 1000 else "720p" if w >= 1250 or h >= 700 else "SD"
        h = nums[0]
        return "4K" if h >= 2000 else "1080p" if h >= 1000 else "720p" if h >= 700 else "SD"
    s = str(item.get("name") or "").lower()
    if re.search(r"2160p?|\b4k\b|\buhd\b", s):
        return "4K"
    if re.search(r"1080[pi]?|full ?hd", s):
        return "1080p"
    if re.search(r"720p?", s):
        return "720p"
    if re.search(r"480p?|dvdrip|\bdvd\b|\bsd\b|webrip 360", s):
        return "SD"
    return ""



def release_metadata(name):
    """Infer release tags from filename; these are not verified stream properties."""
    s = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode("ascii").lower()
    # Keep '+' so HDR10+ and DD+ remain distinguishable.
    s = re.sub(r"[._\-\[\](){}]", " ", s)
    out = {}
    groups = [
        ("video_codec", [(r"\b(hevc|h[ ._-]?265|x265)\b", "HEVC / H.265"),
                         (r"\b(avc|h[ ._-]?264|x264)\b", "AVC / H.264"),
                         (r"\bav1\b", "AV1"), (r"\b(xvid|divx)\b", "XviD / DivX")]),
        ("hdr", [(r"\b(dolby[ ._-]?vision|dovi)\b", "Dolby Vision"),
                  (r"\bhdr10\s*\+", "HDR10+"), (r"\bhdr10plus\b", "HDR10+"),
                  (r"\bhdr10\b", "HDR10"), (r"\bhdr\b", "HDR")]),
        ("source_type", [(r"\bremux\b", "REMUX"),
                         (r"\b(uhd[ ._-]?blu[ ._-]?ray|blu[ ._-]?ray|bluray|bdrip|brrip)\b", "Blu-ray"),
                         (r"\b(web[ ._-]?dl|webdl)\b", "WEB-DL"),
                         (r"\b(web[ ._-]?rip|webrip)\b", "WEBRip"),
                         (r"\bhdtv\b", "HDTV"), (r"\b(dvdrip|dvd)\b", "DVD")]),
        ("audio_codec", [(r"\b(true[ ._-]?hd)\b", "Dolby TrueHD"),
                         (r"\b(dts[ ._-]?hd[ ._-]?ma)\b", "DTS-HD MA"),
                         (r"\b(dts[ ._-]?hd)\b", "DTS-HD"), (r"\bdts\b", "DTS"),
                         (r"\b(e[ ._-]?ac[ ._-]?3|ddp(?:\s*[257]\s*1)?|dd\s*\+)\b", "E-AC-3"),
                         (r"\b(ac[ ._-]?3|dd)\b", "AC-3"), (r"\baac\b", "AAC"),
                         (r"\bflac\b", "FLAC"), (r"\bmp3\b", "MP3")]),
    ]
    for key, patterns in groups:
        for pattern, label in patterns:
            if re.search(pattern, s):
                out[key] = label
                break
    if re.search(r"\batmos\b", s):
        out["audio_feature"] = "Dolby Atmos"
    channels = re.search(r"\b(7[ ._-]?1|5[ ._-]?1|2[ ._-]?0)\b", s)
    if channels:
        out["audio_channels"] = re.sub(r"[ _-]", ".", channels.group(1))
    return out


def split_year(term):
    """'Pět švestek 2026' -> ('Pět švestek', '2026'). A lone number or a future year is part of the title."""
    tokens = term.split()
    if len(tokens) >= 2 and re.fullmatch(r"(19|20)\d{2}", tokens[-1]) and int(tokens[-1]) <= time.localtime().tm_year + 1:
        return " ".join(tokens[:-1]), tokens[-1]
    return term, ""


class _PartialPage(list):
    """Retain usable results without caching an incomplete season count."""


class _FastSharePartial(_PartialPage):
    def __init__(self, rows, status):
        super().__init__(rows)
        self.status = status


def _webshare_paged(q, token, pages, start=0):
    out = []
    for p in range(max(1, pages)):
        try:
            part = webshare_search(q, token, offset=(start+p) * WEBSHARE_PAGE)
        except Exception:
            if out:
                return _PartialPage(out)
            raise
        out.extend(part)
        if len(part) < WEBSHARE_PAGE:
            break
    return out


def _webshare_search_authenticated(q, settings, pages=1, start=0):
    """Reuse a saved WST token and reauthenticate once only when it is rejected."""
    token = str(settings.get("webshare_token", "") or "").strip()
    username = settings.get("webshare_user", "")
    password = settings.get("webshare_pass", "")
    if not token:
        if not username or not password:
            raise RuntimeError("WebShare: chybí přihlašovací token i údaje účtu.")
        token = webshare_login(username, password)
        settings["webshare_token"] = token
    try:
        return _webshare_paged(q, token, pages, start) if start else _webshare_paged(q, token, pages)
    except Exception as first_error:
        if (not username or not password or not (
                getattr(first_error, "code", None) in (401,403) or
                isinstance(first_error, RuntimeError) and re.search(
                    r"(?i)token|session|wst|login|přihl|unauthor|logged|revoked|expired|invalid user", str(first_error)))):
            raise
        # A stale/revoked token is refreshed once. Do not log or expose the token.
        try:
            token = webshare_login(username, password)
            settings["webshare_token"] = token
            return _webshare_paged(q, token, pages, start) if start else _webshare_paged(q, token, pages)
        except Exception:
            raise first_error


def _title_key(value):
    """Normalize a title for strict, accent-insensitive matching in provider filenames."""
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(ch for ch in value if not unicodedata.combining(ch)).lower()
    value = re.sub(r"[\W_]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def theatre_results(items, title):
    """Match the play itself, excluding episode subtitles and repeated uploads."""
    key = _title_key(title)
    if not key:
        return []
    from .theatre import PLAYS
    record = next((r for r in PLAYS if key in (_title_key(r[0]), _title_key(r[1]))),
                  (title, "", "", "", None, None))
    primary, alias, scene, actors, year, minutes = record
    titles = [t for t in (primary, alias) if t]
    keys = [_title_key(t) for t in titles]
    found, seen = [], set()
    for item in items:
        name = _title_key(item.get("name"))
        if not any(" " + t + " " in " " + name + " " for t in keys):
            continue
        if re.search(r"\b(?:s\d{1,2}\s*e\d{1,3}|\d{1,2}\s*x\s*\d{1,3}|e\d{1,3}|(?:epizoda|dil|ep) \d+|\d+ dil)\b", re.sub(r"\bx26[45]\b", "codec", name)):
            continue
        stage = bool(re.search(r"\b(?:divadlo|divadla|divadelni|predstaveni|inscenace|nd|cinohra)\b", name))
        actor = bool(set(_title_key(actors).split()).intersection(name.split()))
        if not stage and not actor and not _matches_catalog_title(item["name"], titles):
            continue
        score = 4 * actor + 2 * stage
        if scene and _title_key(scene) in name:
            score += 2
        if year and str(year) in name.split():
            score += 1
        if minutes and abs(duration_seconds(item.get("duration")) - minutes * 60) <= 300:
            score += 2
        size = size_bytes(item.get("size"))
        identity = (item.get("source"), name, size)
        if size and identity in seen:
            continue
        seen.add(identity)
        found.append(dict(item, stage_score=score))
    return found


def _movie_key(value):
    # Keep part numbers distinct from both years and adjacent digits.
    return re.sub(r"\b([0-9]{1,2}) cast\b", r"\1", _title_key(value))


def _matches_catalog_title(filename, titles, year="", allow_uncertain=False):
    """Match a catalogue title at the meaningful end of a provider filename.

    Keep explicitly labelled recorded theatre performances, but reject incidental
    mentions such as "Hospoda (Zaskok)" or "Zaskok pro Sissi".
    """
    raw = str(filename or "")
    name = _title_key(raw)
    if not name:
        return False

    # Obvious episodic identifiers are never a movie match. Theatre recordings
    # without episode identifiers remain eligible below.
    if re.search(r"(?<![a-z0-9])s\d{1,2}\s*e\d{1,3}(?![a-z0-9])", name):
        return False
    if re.search(r"(?<![a-z0-9])\d{1,2}\s*x\s*\d{1,3}(?![a-z0-9])", re.sub(r"\bx26[45]\b", "codec", name)):
        return False
    if re.search(r"(?<![a-z0-9])e\d{1,3}(?![a-z0-9])", name):
        return False

    # Remove technical/release suffixes and a year before comparing the title.
    # Remove a release group only after an explicit closing codec tag, never
    # after a plain hyphen in a film title (which may describe a sequel).
    stem = re.sub(r"\.(mkv|mp4|avi|mov|wmv|ts|m2ts|mpg|mpeg)$", "", raw, flags=re.I)
    stem = re.sub(r"(?i)([. _](?:x26[45]|h[. ]?26[45]|hevc|avc|av1))-[a-z0-9][a-z0-9_]{1,24}$", r"\1", stem)
    stem = re.sub(r"(?i)^(?:\s*\[(?:cz|sk|czsk|en|cz dabing|sk dabing)\]\s*)+", "", stem)
    core = _movie_key(stem)
    # Match the title first. Preserve words and sequel numbers inside it.
    theatre = re.search(r"\b(divadlo|j cimrman|jary cimrman|cimrman|divadelni|predstaveni)\b", core)
    keys = sorted({_movie_key(t) for t in (titles or ()) if t}, key=len, reverse=True)
    for key in keys:
        if not key:
            continue
        found = re.search(r"\b" + re.escape(key) + r"\b", core)
        if not found or (found.start() and not (theatre and theatre.end() <= found.start())):
            continue
        suffix = core[found.end():].strip()
        for other in keys:
            if other and other != key and (suffix == other or suffix.startswith(other + " ")):
                suffix = suffix[len(other):].strip()
                break
        suffix = re.sub(r"\b(?:[1-9]\d{2,3}x[1-9]\d{2,3})\b", " hd ", suffix)
        suffix = re.sub(r"\b(?:ultra hd|director s cut|directors cut|extended edition|extended cut|final cut|dolby vision|dolby atmos)\b", " ", suffix)
        # Without a year, an extra word before all technical labels
        # can be a subtitle or sequel, not a trailing release group.
        starts_with_tag = bool(suffix.split() and suffix.split()[0] in _RELEASE_TAGS)
        years = set(re.findall(r"\b(?:19|20)\d{2}\b", suffix))
        if years and (len(years) > 1 or (year and years != {str(year)})):
            continue
        suffix = re.sub(r"\b(?:19|20)\d{2}\b", " ", suffix)
        suffix = re.sub(r"\b(?:web dl|blu ray|full hd|h 26[45]|(?:ddp?|aac|e?ac3|dts|truehd) ?(?:[57] 1|2 0)|[57] 1|10 bit|dts hd ma)\b", " ", suffix)
        suffix = re.sub(r"\b(?:mkv|mp4|avi|mov|wmv|ts|m2ts|mpg|mpeg)\s*$", "", suffix)
        unknown = [word for word in suffix.split() if word not in _RELEASE_TAGS]
        if not unknown:
            if year and not years and not allow_uncertain:
                continue
            return True
        # Two trailing labels are candidates only after exact year and resolution.
        if (allow_uncertain and year and years == {str(year)} and len(unknown) == 2
                and re.fullmatch(r"(?:480p|720p|1080p|2160p|4k) [a-z]{3,24} [a-z]{3,24}", " ".join(suffix.split()))
                and not set(unknown).intersection("trailer teaser bonus ukazka soundtrack sample preview extras serial epizoda part dil cast iii extended sequel".split())):
            return True
        # A single release label is only a candidate, never a confirmed match.
        if (allow_uncertain and len(unknown) == 1 and len(key.replace(" ", "")) >= 4
                and (years or starts_with_tag)
                and re.fullmatch(r"[a-z]{3,24}", unknown[0])
                and unknown[0] not in {"trailer", "teaser", "bonus", "ukazka", "soundtrack",
                                       "sample", "preview", "extras", "serial", "epizoda",
                                       "part", "dil", "cast", "iii", "vii", "viii", "xii"}):
            return True
    return False


_RELEASE_TAGS = frozenset("""
480p 576p 720p 1080p 1080i 2160p 4k uhd fhd fullhd hd hdr hdr10 dv
xvid divx mp3 web dvd hdrip 3d imax remastered unrated multi czsk dd
webdl webrip hdtv dvdrip brrip bdrip bluray remux x264 x265 hevc h264 h265 avc av1 10bit
cz cze cs sk en eng dab czdab skdab czdabing skdabing extended dabing tit titulky aac dts ac3 mh atmos ddp truehd eac3
""".split())


def _series_key(text):
    text = unicodedata.normalize("NFKD", text or "").casefold().replace("×", "x")
    return re.sub(r"[\W_]+", " ", "".join(c for c in text if not unicodedata.combining(c))).strip()


def episode_offset(seasons, season):
    """Only count complete, unambiguous regular seasons before this one."""
    if not 1 < season <= 999:
        return 0
    counts = {}
    for row in seasons or ():
        if not isinstance(row, dict):
            return 0
        n, count = row.get("season_number"), row.get("episode_count")
        if type(n) is not int or not 0 < n < season:
            continue
        if n in counts or type(count) is not int or count < 1:
            return 0
        counts[n] = count
    return sum(counts.values()) if len(counts) == season - 1 else 0


def _series_filter(term, titles, absolute=0, region=""):
    query = _series_key(term)
    marker = re.search(r" s(\d{1,3})(?: *e(\d{1,4}))?$", query)
    base = query[:marker.start()] if marker else query
    aliases = {_series_key(t) for t in titles} | {base}
    aliases.discard("")
    code_pattern = r"\b(?:s(\d+) *e|(\d{1,2}) *x) *(\d+)(?:v\d+)?\b"
    def strip_labels(tail, title):
        for alias in sorted(aliases, key=len, reverse=True):
            if alias != title and tail.startswith(alias + " "):
                tail = tail[len(alias):].strip()
                break
        return re.sub(r"^(?:(?:cz|sk|en|dabing|dab|tit|titulky|hd|fullhd|720p|1080p|2160p) +){1,4}", "", tail)

    def matches(name):
        # Keep fractional episode markers distinct from whole episodes.
        name = re.sub(r"(?i)(\d)[.,](\d{1,2})(?=$|[\W_])(?![.,]\d\b)", r"\1fraction\2", name or "")
        key = _series_key(re.sub(r"^(?:\s*\[[^]]+\]\s*)+", "", name or ""))
        key = re.sub(r"\bx26[45]\b", "hevc", key)
        leading = re.match(code_pattern, key)
        if marker and leading:
            rest = key[leading.end():].strip()
            for alias in sorted(aliases, key=len, reverse=True):
                if rest == alias or rest.startswith(alias + " "):
                    tail = rest[len(alias):].strip()
                    if not tail or all(t in _RELEASE_TAGS or t in ("mkv","mp4","avi","ts") for t in tail.split()):
                        key = alias + " " + leading[0] + " " + tail
                        break
        for title in aliases:
            if not (key + " ").startswith(title + " "):
                continue
            if not marker:
                return True
            tail = re.sub(r"^(?:19|20)\d\d ", "", key[len(title):].strip())
            tail = strip_labels(tail, title)
            if region and re.fullmatch("[a-z]{2}", region) and tail.startswith(region + " "):
                tail = tail[3:]
            season, episode = int(marker[1]), int(marker[2] or 0)
            tail = re.sub(r"^(?:season|serie|series) *(\d+) *(?:episode|ep) *", r"s\1e", tail)
            if absolute and season > 1 and episode and re.fullmatch(
                    r"0*%d(?:v\d+)?(?: (?:cz|sk|en|dabing|tit|hd|720p|1080p|2160p|mkv|avi|mp4))*" % absolute, tail):
                return True
            if re.search(r"\b(?:sample|trailer|teaser|ukazka|preview)\b", tail):
                continue
            if episode and any(int(n) != episode for n in re.findall(r"\bep? *(\d{1,4})\b", tail)):
                continue
            explicit = code_pattern
            codes = list(re.finditer(explicit, tail))
            if any(int(c[1] or c[2]) != season or
                   (marker[2] and int(c[3]) != episode) for c in codes):
                continue
            if codes and codes[0].start() == 0:
                return True
            if season == 1 and marker[2] and re.match(r"^(?:e(?:p)? *)?0*%d(?:v\d+)?\b" % episode, tail):
                return True
        return False

    return matches


def _episode_name_filter(shows, title):
    """Require the series and a distinctive episode name, even with a running number."""
    key = _series_key(title)
    if (len(key) < 6 or not any(c.isalpha() for c in key)
            or re.fullmatch(r"(?:dil|epizoda|episode|cast|part|ep) \d+|\d+ (?:dil|cast|epizoda)", key)):
        return None
    names = {_series_key(show) for show in shows if show}
    names.discard("")
    if not names or key in names:
        return None
    pattern = re.compile(
        r"(?:" + "|".join(re.escape(n) for n in names) + r") "
        r"(?:[0-9]{1,4} (?:dil )?)?" + re.escape(key) +
        r"(?: (?:cz|sk|en|dabing|tit|titulky|hd|fullhd|4k|720p|1080p|2160p|web|dl|webrip|hdtv|x26[45]|aac|mp4|mkv|avi|ts))*")
    return lambda name: bool(pattern.fullmatch(_series_key(name)))


def search_all(term, settings, pages=1, strict_titles=None, strict_year="", series_titles=None, alias_loader=None,
               episode_title="", include_uncertain=False, absolute_episode=0, region="", diagnostics=None, sport_page=0, sport_terms=()):
    """Return (results, errors, note). note is a short Czech message about year filtering or ''.
    pages > 1 lets WebShare return more than one page (used for counting a whole season).
    strict_titles enables exact catalog-title matching for TMDb-selected movies; ordinary
    text searches remain unrestricted unless series_titles is provided."""
    query, year = split_year(term)
    results, errors = [], []
    providers = []
    if settings.get("fastshare_enabled", "true") == "true":
        providers.append(("FastShare", lambda q: fastshare_search(q, settings.get("fastshare_user", ""), settings.get("fastshare_pass", ""))))
    if settings.get("webshare_enabled", "true") == "true":
        depth = max(pages, 2) if strict_titles and include_uncertain else pages
        providers.append(("WebShare", lambda q: _webshare_search_authenticated(q, settings, depth, sport_page) if sport_page else _webshare_search_authenticated(q, settings, depth)))
    if settings.get("hellspy_enabled", "true") == "true":
        providers.append(("HellSpy", lambda q: hellspy_search(q, limit=40, offset=40*sport_page)))
    # Independent providers run concurrently; collect in original order for stable results.
    failed = set()
    partial = set()

    def collect(search_query):
        if not providers:
            return
        with ThreadPoolExecutor(max_workers=min(3, len(providers))) as executor:
            pending = [(name, executor.submit(fn, search_query))
                       for name, fn in providers if name not in failed]
            for name, future in pending:
                try:
                    rows = future.result()
                    results.extend(rows)
                    if isinstance(diagnostics, dict) and sport_terms:
                        counts = diagnostics.setdefault("counts", {})
                        counts[name] = counts.get(name, 0) + len(rows)
                        if name in ("WebShare","HellSpy") and len(rows) >= (WEBSHARE_PAGE if name=="WebShare" else 40):
                            diagnostics.setdefault("more", []).append([name,search_query])
                    if isinstance(rows, _PartialPage) and name not in partial:
                        partial.add(name)
                        errors.append("%s: %s." % (name, rows.status.detail()) if isinstance(rows, _FastSharePartial)
                                      else "%s: další stránku se nepodařilo načíst." % name)
                except Exception as exc:
                    failed.add(name)
                    if name not in partial:
                        detail = (exc.detail() if isinstance(exc, FastSharePageError) else
                                  "Neplatná nebo neúplná odpověď" if isinstance(exc, (InvalidPage, ET.ParseError))
                                  else safe_error(exc))
                        errors.append("%s: %s" % (name, detail))

    collect(query)
    for extra in sport_terms:
        if extra != query:
            collect(extra)
    movie_year = str(strict_year or year or "")
    if strict_titles and re.fullmatch(r"(?:19|20)[0-9]{2}", movie_year) and len(failed) < len(providers):
        collect(query + " " + movie_year)
    note = ""
    if series_titles is not None:
        absolute = int(absolute_episode) if re.fullmatch(r"[1-9][0-9]{0,3}", str(absolute_episode)) else 0
        matches = _series_filter(term, series_titles, absolute, region)
        def need_more():
            return len(failed) < len(providers) and not any(
                matches(r.get("name")) and not r.get("protected")
                and not (r.get("url") and not is_playable(r)) for r in results)

        episode = re.fullmatch(r"(.+) (S(\d{1,3})E(\d{1,4}))", term, re.I)
        if episode and need_more():
            title, code, season, number = episode.groups()
            # Use explicit numbering before any computed absolute number.
            alternate = number if int(season) == 1 else "%dx%02d" % (int(season), int(number))
            collect(title + " " + alternate)
            if need_more():
                known = _series_key(title)
                def choose_alias(names):
                    return next((t for t in names if t and len(_series_key(t)) >= 3
                                 and _series_key(t) != known), None)

                alias = choose_alias(series_titles)
                if not alias and alias_loader:
                    alias = choose_alias(alias_loader())
                if alias:
                    matches = _series_filter(term, list(series_titles) + [alias], absolute, region)
                    if need_more():
                        collect(alias + " " + (number if int(season) == 1 else code))
        if episode and absolute and int(episode[3]) > 1 and need_more():
            collect(episode[1] + " " + str(absolute))
        if episode and episode_title:
            by_name = _episode_name_filter(series_titles, episode_title)
            if by_name:
                by_code = matches
                matches = lambda name: by_code(name) or by_name(name)
                if need_more():
                    show = next((t for t in series_titles if t), episode[1])
                    collect(show + " " + episode_title)
        before = len(results)
        results = [r for r in results if matches(r.get("name"))]
        if before > len(results):
            note = "Vyřazeno %d výsledků bez shody se seriálem nebo dílem." % (before - len(results))
    elif strict_titles:
        def usable_movie(row):
            return (not row.get("protected") and (not row.get("url") or is_playable(row))
                    and _matches_catalog_title(row.get("name", ""), strict_titles, strict_year or year))

        if len(failed) < len(providers) and not any(map(usable_movie, results)):
            # Try one distinct localized/original title after the two local queries.
            alternate = next((title for title in strict_titles if _title_key(title)
                              and _title_key(title) != _title_key(query)), None)
            if alternate:
                collect(alternate)
        before = len(results)
        selected = []
        for row in results:
            args = row.get("name", ""), strict_titles, strict_year or year
            if _matches_catalog_title(*args):
                selected.append(row)
            elif include_uncertain and _matches_catalog_title(*args, allow_uncertain=True):
                selected.append(dict(row, uncertain_movie=True))
        results = selected
        removed = before - len(results)
        if removed:
            note = "Vyřazeno %d nesouvisejících výsledků podle názvu a roku." % removed
    elif year:
        matched = [r for r in results if re.search(r"(?<!\d)%s(?!\d)" % year, r["name"])]
        if matched:
            results = matched
        elif results:
            note = "Žádný soubor nemá v názvu rok %s, zobrazuji všechny." % year
    # Deduplicate before expensive filename parsing; selection uses only raw fields.
    results = _unique_results(results)
    protected = sum(bool(r.get("protected")) for r in results)
    if isinstance(diagnostics, dict):
        # Aggregate only; never expose protected titles, identifiers or links.
        diagnostics.update(returned=len(results), protected=protected)
        if series_titles is not None:
            diagnostics["blocked"] = [{"name":r["name"],"source":r.get("source"),
                                        "ident":r.get("ident"),"protected":True}
                                       for r in results if r.get("protected")]
    if protected:
        results = [r for r in results if not r.get("protected")]
        note = "Zdroj vyžaduje heslo u %d souborů. HK je přeskočilo." % protected
    for item in results:
        item["tags"] = language_tags(item["name"])
        item["quality"] = quality_of(item)
        item["release_meta"] = release_metadata(item["name"])
    return results, errors, note


def _unique_results(results):
    """Deduplicate stable provider identities, retaining independent alternatives."""
    groups = {}
    for index, item in enumerate(results):
        source = str(item.get("source") or "")
        ident = str(item.get("ident") or "").strip()
        url = str(item.get("url") or "").strip()
        if source and ident:
            key = (source, "id", ident)
        elif source and url:
            key = (source, "url", url)
        else:
            key = ("unknown", index)
        groups.setdefault(key, []).append(item)
    unique = []
    for group in groups.values():
        best = dict(max(group, key=lambda g: (is_playable(g), not g.get("uncertain_movie"), bool(g.get("url")), bool(g.get("size")))))
        best["count"] = len(group)
        best["sources"] = sorted({g.get("source", "") for g in group if g.get("source")})
        unique.append(best)
    return unique
