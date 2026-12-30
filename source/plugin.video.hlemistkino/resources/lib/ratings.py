# -*- coding: utf-8 -*-
"""Ratings for catalog items: IMDb (Cinemeta, votes via optional OMDb key), ČSFD (read from web page), TMDB.

ČSFD has no public API, so its rating is read from the web page. If that fails, the value stays
empty and the reason is written to ERRORS (logged by the addon). Results are cached for 7 days."""
import json
import os
from resources.lib.cache_io import atomic_json, prune
from resources.lib.news_lock import locked
import html
import unicodedata
from resources.lib.privacy import safe_error
import re
import time
import urllib.parse
import urllib.request
import urllib.error
import socket
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor

from resources.lib.catalogs import _get, _tmdb

UA = "Mozilla/5.0 (X11; Linux x86_64; rv:120.0) Gecko/20100101 Firefox/120.0"
TTL_FOUND = 7 * 86400
TTL_MISSING = 900
ERRORS = []
FIELDS = ("imdb", "imdb_votes", "csfd", "csfd_votes", "csfd_url")


def _html(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "cs,en;q=0.8",
                                               "Accept": "text/html,application/xhtml+xml"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as exc:
        raise CsfdError("HTTP %d" % exc.code) from exc
    except (TimeoutError, socket.timeout) as exc:
        raise CsfdError("vypršel časový limit") from exc
    except urllib.error.URLError as exc:
        raise CsfdError("síťové spojení selhalo (%s)" % type(exc.reason).__name__) from exc


class CsfdError(RuntimeError):
    """Safe diagnostic message without URLs or credentials."""


def _int(text):
    digits = re.sub(r"\D", "", text or "")
    return int(digits) if digits else None


def imdb_info(item, section, tmdb_key, omdb_key):
    """Return (rating, votes). Votes only with an OMDb key."""
    imdb_id = item.get("imdb_id")
    if not imdb_id and item.get("tmdb_id") and tmdb_key:
        kind = "movie" if section == "movies" else "tv"
        imdb_id = _tmdb("%s/%s/external_ids" % (kind, item["tmdb_id"]), tmdb_key, {}).get("imdb_id")
    if not imdb_id:
        return item.get("imdb"), None
    if omdb_key:
        data = _get("https://www.omdbapi.com/?i=%s&apikey=%s" % (imdb_id, urllib.parse.quote(omdb_key)))
        try:
            rating = float(data.get("imdbRating"))
        except (TypeError, ValueError):
            rating = None
        if rating:
            return rating, _int(data.get("imdbVotes"))
    if item.get("imdb"):
        return item["imdb"], None
    kind = "movie" if section == "movies" else "series"
    meta = _get("https://v3-cinemeta.strem.io/meta/%s/%s.json" % (kind, imdb_id)).get("meta") or {}
    try:
        value = float(meta.get("imdbRating") or 0)
    except ValueError:
        value = 0
    return (value or None), None


def _film_links(page):
    links = []
    class Parser(HTMLParser):
        def handle_starttag(self, tag, attrs):
            if tag != "a":
                return
            href = dict(attrs).get("href") or ""
            url = urllib.parse.urlsplit(urllib.parse.urljoin("https://www.csfd.cz/", href))
            if url.scheme != "https" or url.hostname not in ("www.csfd.cz", "csfd.cz"):
                return
            match = re.match(r"^(/film/\d+(?:-[^/]+)?)(?:/|$)", url.path)
            if match:
                link = match.group(1) + "/"
                if not any(re.match(r"^/film/(\d+)", x).group(1) == match.group(1).split("/")[-1].split("-")[0] for x in links):
                    links.append(link)
    Parser().feed(page)
    return links


def _title_key(value):
    text = unicodedata.normalize("NFKD", html.unescape(str(value or ""))).casefold()
    return "".join(ch for ch in text if ch.isalnum())


def _plain(value):
    return html.unescape(re.sub(r"<[^>]*>", " ", value or ""))


def _csfd_candidates(page, item):
    """Match the visible title and its own nearby year, not arbitrary page text."""
    names = {_title_key(item.get(key)) for key in ("name", "original_name", "original_title")}
    names.discard("")
    year = str(item.get("year") or "")
    links = set(_film_links(page))
    hits = []
    anchors = list(re.finditer(r'<a\b[^>]*\bhref\s*=\s*(["\'])(.*?)\1[^>]*>(.*?)</a\s*>', page, re.I | re.S))
    for index, anchor in enumerate(anchors):
        href = html.unescape(anchor.group(2))
        component = urllib.parse.urlsplit(urllib.parse.urljoin("https://www.csfd.cz/", href))
        if component.scheme != "https" or component.hostname not in ("www.csfd.cz", "csfd.cz"):
            continue
        match = re.match(r"^(/film/\d+(?:-[^/]+)?)(?:/|$)", component.path)
        if not match:
            continue
        link = match.group(1) + "/"
        candidate_id = link.split("/")[2].split("-")[0]
        if not any(x.split("/")[2].split("-")[0] == candidate_id for x in links):
            continue
        if _title_key(_plain(anchor.group(3))) not in names:
            continue
        stop = min(anchor.end() + 550, len(page))
        # Never borrow the year of an adjacent title.
        for following in anchors[index + 1:]:
            if following.start() >= stop:
                break
            if re.search(r"/film/\d+", following.group(2)):
                stop = following.start()
                break
        nearby = _plain(page[anchor.end():stop])
        if year and not re.search(r"(?<!\d)" + re.escape(year) + r"(?!\d)", nearby):
            continue
        if not any(x.split("/")[2].split("-")[0] == candidate_id for x in hits):
            hits.append(link)
    return hits


def csfd_info(item, section=None):
    """Return a rating only for a unique matched title/year; reject known type conflicts."""
    q = urllib.parse.quote(item["name"])
    page = _html("https://www.csfd.cz/hledat/?q=%s" % q)
    links = _csfd_candidates(page, item)
    if len(links) != 1:
        raise CsfdError("název a rok neodpovídají jednoznačnému titulu")
    link = links[0]
    detail = _html("https://www.csfd.cz" + link)
    # If structured type is available, reject type conflicts.
    types = set(re.findall(r'"@type"\s*:\s*"(Movie|TVSeries|TVSeason|TVEpisode)"', detail, re.I))
    if types:
        expected = "movie" if section == "movies" else "tvseries" if section == "series" else ""
        if expected and expected not in {x.casefold() for x in types}:
            raise CsfdError("nesouhlasí typ filmu nebo seriálu")
    percent = None
    m = re.search(r'film-rating-average[^>]*>\s*(\d{1,3})\s*%', detail)
    if m:
        percent = int(m.group(1))
    else:
        m = re.search(r'"ratingValue"\s*:\s*"?(\d+(?:[.,]\d+)?)"?', detail)
        if m:
            v = float(m.group(1).replace(",", "."))
            scale = re.search(r'"bestRating"\s*:\s*"?(100|10|5)(?:\.0+)?(?![\d.])', detail)
            maximum = int(scale[1]) if scale else (10 if v <= 10 else 100)
            percent = int(round(100 * v / maximum))
    if percent is None or not 0 <= percent <= 100:
        raise CsfdError("na stránce filmu se nepodařilo najít hodnocení")
    votes = None
    m = re.search(r'"ratingCount"\s*:\s*"?(\d+)"?', detail)
    if m:
        votes = int(m.group(1))
    else:
        m = re.search(r'hodnocen[ií][^<]{0,40}<[^>]*>\s*\(?([\d\s\xa0]{1,12})\)?', detail)
        if m:
            votes = _int(m.group(1))
    return percent, votes, "https://www.csfd.cz" + link


CACHE_LIMIT = 2000
CACHE_BYTES = 4 * 1024 * 1024


def _load(path):
    try:
        with open(path, encoding="utf-8") as f:
            if os.fstat(f.fileno()).st_size > CACHE_BYTES:
                return {}
            return prune(json.load(f), TTL_FOUND, CACHE_LIMIT)
    except Exception:
        return {}


def enrich(items, section, tmdb_key, omdb_key, want_csfd, cache_path):
    ERRORS.clear()
    cache = _load(cache_path)
    now = time.time()
    todo = []
    for item in items:
        key = "%s|%s|%s|%s" % (section, item.get("tmdb_id") or "", item["name"], item.get("year", ""))
        item["_key"] = key
        c = cache.get(key)
        fresh = c and now - c.get("t", 0) < (TTL_FOUND if (c.get("imdb") or c.get("csfd")) else TTL_MISSING)
        if item.pop("_retry_missing_csfd", False) and want_csfd and c and c.get("csfd") is None:
            fresh = False
        if fresh and (not want_csfd or c.get("csfd") is not None or now - c.get("t", 0) < TTL_MISSING) and c.get("v") == 5 and (c.get("csfd_done") or not want_csfd) and (c.get("omdb") or not omdb_key):
            for f in FIELDS:
                item[f] = c.get(f)
        else:
            todo.append(item)

    def work(item):
        out = {f: None for f in FIELDS}
        out["imdb"] = item.get("imdb")
        try:
            out["imdb"], out["imdb_votes"] = imdb_info(item, section, tmdb_key.strip(), omdb_key.strip())
        except Exception as exc:
            ERRORS.append("IMDb %s: %s" % (item["name"], safe_error(exc)))
        if want_csfd:
            try:
                out["csfd"], out["csfd_votes"], out["csfd_url"] = csfd_info(item, section)
            except Exception as exc:
                ERRORS.append("ČSFD %s: %s" % (item["name"], safe_error(exc)))
        return item, out

    if todo:
        updates = {}
        with ThreadPoolExecutor(max_workers=8) as pool:
            for item, out in pool.map(work, todo):
                item.update(out)
                updates[item["_key"]] = dict(out, t=now, v=5, csfd_done=bool(want_csfd), omdb=bool(omdb_key))
        try:
            with locked(os.fspath(cache_path) + ".ratings") as acquired:
                if acquired:
                    latest = _load(cache_path)
                    for key, row in updates.items():
                        if latest.get(key, {}).get("t", 0) <= now:
                            latest[key] = row
                    bounded = prune(latest, TTL_FOUND, CACHE_LIMIT)
                    if len(json.dumps(bounded, ensure_ascii=False).encode("utf-8")) <= CACHE_BYTES:
                        atomic_json(cache_path, bounded)
        except Exception:
            pass
    return items


def _n(votes):
    return "{:,}".format(votes).replace(",", " ")


def csfd_ranked(items):
    """Return only items with a real ČSFD score, sorted by score and vote count.

    Missing ČSFD data must never be silently replaced by IMDb or TMDb in a
    catalogue explicitly presented as a ČSFD ranking.
    """
    ranked = [item for item in items if item.get("csfd") is not None]
    return sorted(ranked, key=lambda x: (x.get("csfd") or 0, x.get("csfd_votes") or 0), reverse=True)


def label_text(item):
    parts = []
    if item.get("imdb"):
        parts.append("IMDb %.1f" % item["imdb"])
    if item.get("csfd") is not None:
        parts.append("ČSFD %d %%" % item["csfd"])
    return " | ".join(parts)


def detail_text(item):
    """Multi-line block with colored source names, values and number of ratings (Kodi text markup)."""
    lines = []
    if item.get("imdb"):
        line = "[COLOR FFF5C518][B]IMDb[/B][/COLOR]  %.1f / 10" % item["imdb"]
        if item.get("imdb_votes"):
            line += "  (%s hodnocení)" % _n(item["imdb_votes"])
        lines.append(line)
    if item.get("csfd") is not None:
        line = "[COLOR FFD9232D][B]ČSFD[/B][/COLOR]  %d %%" % item["csfd"]
        if item.get("csfd_votes"):
            line += "  (%s hodnocení)" % _n(item["csfd_votes"])
        lines.append(line)
    if item.get("tmdb"):
        line = "[COLOR FF01B4E4][B]TMDB[/B][/COLOR]  %.1f / 10" % item["tmdb"]
        if item.get("tmdb_votes"):
            line += "  (%s hodnocení)" % _n(item["tmdb_votes"])
        lines.append(line)
    return "\n".join(lines)
