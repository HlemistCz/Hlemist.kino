# -*- coding: utf-8 -*-
"""Catalogue ratings: IMDb (Cinemeta/OMDb) and TMDb. No ČSFD network access."""
import json
import os
from resources.lib.cache_io import atomic_json, prune
from resources.lib.news_lock import locked
from resources.lib.privacy import safe_error
import re
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from resources.lib.catalogs import _get, _tmdb

TTL_FOUND = 7 * 86400
TTL_MISSING = 900
ERRORS = []
FIELDS = ("imdb", "imdb_votes")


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
    """The legacy want_csfd argument is ignored; never fetch external ČSFD ratings."""
    ERRORS.clear()
    cache = _load(cache_path)
    now = time.time()
    todo = []
    for item in items:
        key = "%s|%s|%s|%s" % (section, item.get("tmdb_id") or "", item["name"], item.get("year", ""))
        item["_key"] = key
        c = cache.get(key)
        # Old cache rows may hold ČSFD fields; only IMDb data is read.
        for field in ("csfd", "csfd_votes", "csfd_url", "_retry_missing_csfd"):
            item.pop(field, None)
        fresh = c and now - c.get("t", 0) < (TTL_FOUND if c.get("imdb") else TTL_MISSING)
        if fresh and c.get("v") == 5 and (c.get("omdb") or not omdb_key):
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
        return item, out

    if todo:
        updates = {}
        with ThreadPoolExecutor(max_workers=8) as pool:
            for item, out in pool.map(work, todo):
                item.update(out)
                updates[item["_key"]] = dict(out, t=now, v=5, csfd_done=False, omdb=bool(omdb_key))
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


def label_text(item):
    parts = []
    if item.get("imdb"):
        parts.append("IMDb %.1f" % item["imdb"])
    if item.get("tmdb"):
        parts.append("TMDb %.1f" % item["tmdb"])
    return " | ".join(parts)


def detail_text(item):
    """Multi-line block with colored source names, values and number of ratings (Kodi text markup)."""
    lines = []
    if item.get("imdb"):
        line = "[COLOR FFF5C518][B]IMDb[/B][/COLOR]  %.1f / 10" % item["imdb"]
        if item.get("imdb_votes"):
            line += "  (%s hodnocení)" % _n(item["imdb_votes"])
        lines.append(line)
    if item.get("tmdb"):
        line = "[COLOR FF01B4E4][B]TMDB[/B][/COLOR]  %.1f / 10" % item["tmdb"]
        if item.get("tmdb_votes"):
            line += "  (%s hodnocení)" % _n(item["tmdb_votes"])
        lines.append(line)
    return "\n".join(lines)
