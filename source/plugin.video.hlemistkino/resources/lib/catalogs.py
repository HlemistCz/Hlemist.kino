# -*- coding: utf-8 -*-
"""Catalogs for Hlemist.kino: TMDB (with user's own key, Czech) or Cinemeta (no key, English)."""
import datetime
import json
import re
import urllib.parse
import urllib.error
import urllib.request

UA = "HlemistKino/0.4.4.52 Kodi"

TMDB_GENRES = {
    "movie": {"Akční": 28, "Komedie": 35, "Drama": 18, "Horor": 27, "Krimi": 80, "Sci-fi": 878, "Fantasy": 14,
              "Romantické": 10749, "Thriller": 53, "Dokumentární": 99, "Kids": "10751|16"},
    "tv": {"Akční": 10759, "Komedie": 35, "Drama": 18, "Krimi": 80, "Sci-fi": 10765, "Sci-fi a fantasy": 10765, "Dokumentární": 99, "Kids": "10762|16"},
}
TMDB_LANG = {"České": "cs", "Slovenské": "sk"}
TMDB_GENRE_NAMES = {
    28: "Akční", 12: "Dobrodružný", 16: "Animovaný", 35: "Komedie",
    80: "Krimi", 99: "Dokumentární", 18: "Drama", 10751: "Rodinný",
    14: "Fantasy", 36: "Historický", 27: "Horor", 10402: "Hudební",
    9648: "Mysteriózní", 10749: "Romantický", 878: "Sci-fi",
    10770: "TV film", 53: "Thriller", 10752: "Válečný", 37: "Western",
    10759: "Akční a dobrodružný", 10762: "Dětský", 10763: "Zpravodajský",
    10764: "Reality show", 10765: "Sci-fi a fantasy", 10766: "Telenovela",
    10767: "Talk show", 10768: "Válečný a politický",
}

def _genre_names(ids):
    return [TMDB_GENRE_NAMES[x] for x in (ids or []) if x in TMDB_GENRE_NAMES]
CINEMETA_GENRES = {"Akční": "Action", "Komedie": "Comedy", "Drama": "Drama", "Horor": "Horror", "Krimi": "Crime",
                   "Sci-fi": "Sci-Fi", "Fantasy": "Fantasy", "Romantické": "Romance", "Thriller": "Thriller", "Dokumentární": "Documentary", "Kids": "Family"}


class CatalogError(Exception):
    pass


def _get(url, headers=None):
    h = {"User-Agent": UA, "Accept": "application/json"}
    if headers:
        h.update(headers)
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=18) as r:
        return json.loads(r.read().decode("utf-8-sig"))


def _number(value, default=None):
    if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 10:
        value = int(value)
    return value if type(value) is int and 0 <= value <= 2147483647 else default


def _metadata(row):
    clean = dict(row)
    if "id" in clean and not _number(clean["id"]):
        clean["id"] = None
    for field in ("name", "title", "original_name", "original_title", "overview",
                  "poster_path", "backdrop_path", "still_path", "air_date",
                  "first_air_date", "release_date", "original_language"):
        if field in clean and not isinstance(clean[field], str):
            clean[field] = ""
    for field in ("episode_count", "runtime", "vote_count"):
        if field in clean:
            clean[field] = _number(clean[field])
    if "vote_average" in clean:
        score = clean["vote_average"]
        if type(score) not in (int, float) or not 0 <= score <= 10:
            clean["vote_average"] = None
    if "genre_ids" in clean:
        ids = clean["genre_ids"]
        clean["genre_ids"] = [_number(i) for i in ids if _number(i)] if isinstance(ids, list) else []
    return clean


def _numbered_rows(rows, field):
    if not isinstance(rows, list):
        return []
    valid = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        number = _number(row.get(field))
        if number is None or (field == "episode_number" and number == 0):
            continue
        item = _metadata(row)
        item[field] = number
        valid.append(item)
    return valid


def _tmdb(path, key, params, language="cs-CZ"):
    params = dict(params, language=language, include_adult="false")
    headers = {}
    if key.startswith("eyJ"):  # v4 read access token
        headers["Authorization"] = "Bearer " + key
    else:
        params["api_key"] = key
    data = _get("https://api.themoviedb.org/3/%s?%s" % (path, urllib.parse.urlencode(params)), headers)
    if not isinstance(data, dict):
        raise CatalogError("TMDb nevrátil platnou odpověď.")
    if data.get("success") is False and data.get("status_code") in (3, 7, 10, 14, 30, 35):
        raise urllib.error.HTTPError("https://api.themoviedb.org/", 401, "TMDb", {}, None)
    if data.get("success") is False or (path.startswith(("discover/", "trending/", "search/"))
                                        and not isinstance(data.get("results"), list)):
        raise CatalogError("TMDb nevrátil platný katalog.")
    if path.startswith(("discover/", "trending/", "search/")):
        raw = data["results"]
        items = [_metadata(row) for row in raw if isinstance(row, dict)]
        items = [row for row in items if (row.get("name") or row.get("title") or _number(row.get("id")))]
        if raw and not items:
            raise CatalogError("TMDb nevrátil čitelné položky katalogu.")
        data = dict(data, results=items, total_pages=_number(data.get("total_pages"), 1))
    return data



def _has_asian_script(value):
    """Return True when a title contains CJK, Japanese kana or Hangul characters."""
    for char in value or "":
        code = ord(char)
        if (0x3400 <= code <= 0x9FFF or 0xF900 <= code <= 0xFAFF or
                0x3040 <= code <= 0x30FF or 0xAC00 <= code <= 0xD7AF):
            return True
    return False


def _english_discover_names(kind, params, key):
    """Fetch one English-locale discover page for localized-title fallbacks."""
    try:
        data = _tmdb("discover/" + kind, key, params, language="en-US")
        return {str(item.get("id")): item for item in data.get("results", [])}
    except Exception:
        return {}


def _tmdb_catalog(section, period, genre, page, key, year="", sort=""):
    kind = "movie" if section == "movies" else "tv"
    date_field = "primary_release_date" if kind == "movie" else "first_air_date"
    p = {"page": page, "sort_by": date_field + ".desc", date_field + ".lte": datetime.date.today().isoformat()}
    today = datetime.date.today()
    if period in ("week", "month"):
        # True release window: newest-first, with a local date check below too.
        days = 7 if period == "week" else 30
        window_start = today - datetime.timedelta(days=days)
        p[date_field + ".gte"] = window_start.isoformat()
        p[date_field + ".lte"] = today.isoformat()
        p["sort_by"] = date_field + ".desc"
        if kind == "tv":
            p["include_null_first_air_dates"] = "false"
    elif period == "anime":
        p.update(with_genres="16", with_original_language="ja", sort_by="popularity.desc", include_adult="false")
    elif period == "christmas":
        if kind != "movie":
            raise CatalogError("Vánoční katalog je zatím připravený pro filmy a pohádky.")
        # TMDb keyword 207317 is the canonical Christmas tag.
        p["with_keywords"] = "207317"
        p["sort_by"] = "popularity.desc"
    elif period == "fairy":
        if kind != "movie":
            raise CatalogError("Katalog pohádek je zatím připravený pro filmy.")
        # Family, fantasy and animation genres cover the broad fairy-tale selection.
        p["with_genres"] = "10751|14|16"
        p["sort_by"] = "popularity.desc"
    elif period in ("csfd", "best_rated"):  # TMDb best rated
        p.update({"sort_by": "vote_average.desc", "vote_count.gte": 500 if kind == "movie" else 200})
    elif period == "filter":
        if sort == "popular":
            p["sort_by"] = "popularity.desc"
        elif sort == "rating":
            p.update({"sort_by": "vote_average.desc", "vote_count.gte": 300 if kind == "movie" else 150})
        elif sort == "newest":
            p.update({"sort_by": date_field + ".desc", date_field + ".lte": today.isoformat(), "vote_count.gte": 20})
        if year:
            p["primary_release_year" if kind == "movie" else "first_air_date_year"] = year
    if genre:
        if genre in TMDB_LANG:
            p["with_original_language"] = TMDB_LANG[genre]
        elif genre in TMDB_GENRES[kind]:
            p["with_genres"] = TMDB_GENRES[kind][genre]
        else:
            raise CatalogError("Žánr „%s“ není v TMDB pro tuto sekci dostupný." % genre)
    data = _tmdb("discover/" + kind, key, p)
    results = data.get("results", [])
    # TMDb may return the original CJK title when no Czech localization exists.
    # Fetch the same page in English once and use it only as a display fallback.
    needs_english_fallback = any(
        not (r.get("title") or r.get("name") or "").strip()
        or _has_asian_script(r.get("title") or r.get("name") or "")
        or not (r.get("overview") or "").strip()
        for r in results
    )
    english = _english_discover_names(kind, p, key) if needs_english_fallback else {}
    items = []
    wanted = set(str(p.get("with_genres", "")).split("|")) if genre and "with_genres" in p else set()
    for r in results:
        ids = r.get("genre_ids") or english.get(str(r.get("id")), {}).get("genre_ids")
        if wanted and ids and wanted.isdisjoint(map(str, ids)):
            continue
        # Recheck the requested period locally: reject missing, future or stale dates.
        if period in ("week", "month"):
            raw_date = r.get("release_date") if kind == "movie" else r.get("first_air_date")
            try:
                parsed_date = datetime.date.fromisoformat(str(raw_date or "")[:10])
            except (TypeError, ValueError):
                continue
            if not (window_start <= parsed_date <= today):
                continue
        localized_name = r.get("title") or r.get("name") or ""
        en = english.get(str(r.get("id")), {})
        english_name = en.get("title") or en.get("name") or ""
        name = english_name if (not localized_name or _has_asian_script(localized_name)) and english_name else localized_name
        date = r.get("release_date") or r.get("first_air_date") or ""
        if name:
            original_name = r.get("original_title") or r.get("original_name") or localized_name or name
            backdrop_path = r.get("backdrop_path") or en.get("backdrop_path") or ""
            items.append({"name": name, "original_name": original_name, "year": date[:4], "release_date": date,
                          "plot": (r.get("overview") or en.get("overview") or "").strip(), "tmdb_id": r.get("id"),
                          "original_language": r.get("original_language", ""),
                          "genres": _genre_names(r.get("genre_ids") or en.get("genre_ids")),
                          "poster": ("https://image.tmdb.org/t/p/w500" + r["poster_path"]) if r.get("poster_path") else "",
                          "backdrop": ("https://image.tmdb.org/t/p/w1280" + backdrop_path) if backdrop_path else "",
                          "rating": r.get("vote_average") or 0,
                          "tmdb": r.get("vote_average") or None, "tmdb_votes": r.get("vote_count") or None})
    return items, page < int(data.get("total_pages", 1))


def _cinemeta_catalog(section, period, genre, page, key, year="", sort=""):
    """Cinemeta fallback. Date-based lists include only entries with a full release date."""
    kind = "movie" if section == "movies" else "series"
    page = max(1, int(page or 1))
    skip = (page - 1) * 100
    extra = []
    date_window = None
    if genre:
        if genre not in CINEMETA_GENRES:
            raise CatalogError("Záložní katalog neumí tento filtr.")
        extra.append("genre=" + CINEMETA_GENRES[genre])
    if period in ("week", "month"):
        # Cinemeta has no dedicated weekly/monthly release endpoint. Only show entries
        # from its top feed when a full release date is supplied; never label a
        # popularity list or year-only metadata as actual new releases.
        days = 7 if period == "week" else 30
        today = datetime.date.today()
        date_window = (today - datetime.timedelta(days=days), today)
        cat = "top"
    elif period in ("christmas", "fairy"):
        raise CatalogError("Tento katalog vyžaduje TMDb API. Zkontroluj připojení nebo API klíč v Nastavení → Katalogy.")
    elif period in ("csfd", "best_rated"):
        # Cinemeta fallback is ranked by IMDb.
        cat = "imdbRating"
    elif period == "filter":
        cat = "imdbRating" if sort == "rating" else "top"
    elif period == "genre" and genre:
        cat = "top"
    else:
        raise CatalogError("Tento katalog není dostupný v záložním zdroji Cinemeta.")
    if skip:
        extra.append("skip=%d" % skip)
    path = "/".join(["catalog", kind, cat] + (["&".join(extra)] if extra else [])) + ".json"
    data = _get("https://v3-cinemeta.strem.io/" + path)
    items = []
    if not isinstance(data, dict) or not isinstance(data.get("metas"), list):
        raise CatalogError("Cinemeta nevrátila platný katalog.")
    for m in data["metas"]:
        if not isinstance(m, dict):
            continue
        if not m.get("name"):
            continue
        tags = m.get("genres")
        if genre and isinstance(tags, list) and tags:
            def normalized(tag):
                return str(tag).casefold().replace("-", "").replace(" ", "")
            if normalized(CINEMETA_GENRES[genre]) not in {normalized(t) for t in tags}:
                continue
        release = str(m.get("releaseInfo") or m.get("released") or "")
        if date_window:
            # Do not pretend a year-only value is a weekly/monthly release date.
            try:
                release_date = datetime.date.fromisoformat(release[:10])
            except (TypeError, ValueError):
                continue
            if not (date_window[0] <= release_date <= date_window[1]):
                continue
        y = str(m.get("year") or release or "")[:4]
        if year and y != str(year):
            continue
        try:
            rating = float(m.get("imdbRating") or 0)
        except (TypeError, ValueError):
            rating = 0
        items.append({"name": m["name"], "original_name": m.get("originalName") or m.get("name"),
                      "year": y, "release_date": str(m.get("released") or "")[:10], "plot": m.get("description", ""), "imdb_id": m.get("imdb_id") or m.get("id"),
                      "imdb": rating or None, "genres": m.get("genres") or [],
                      "poster": m.get("poster", ""), "backdrop": m.get("background", ""),
                      "rating": rating})
    return items, len(data["metas"]) >= 100




def get_movie_search_titles(tmdb_id, key, fallback_titles=None):
    """Return Czech, English, original and alternate TMDb movie titles for provider matching."""
    titles = []
    for value in (fallback_titles or []):
        value = str(value or '').strip()
        if value and value not in titles:
            titles.append(value)
    if not tmdb_id or not key:
        return titles
    path = "movie/%s" % urllib.parse.quote(str(tmdb_id))
    # Fetch localized detail records independently: a title may differ by locale.
    for language in ("cs-CZ", "en-US"):
        try:
            data = _tmdb(path, key, {}, language=language)
            for field in ("title", "original_title"):
                value = str(data.get(field) or '').strip()
                if value and value not in titles:
                    titles.append(value)
        except Exception:
            pass
    # TMDb alternative_titles contains regional/distributor titles not present in details.
    try:
        data = _tmdb(path + "/alternative_titles", key, {})
        for item in data.get("titles", []):
            value = str(item.get("title") or '').strip()
            if value and value not in titles:
                titles.append(value)
    except Exception:
        pass
    return titles


def search_tv_shows(query, key, page=1, year=""):
    """Search TV series metadata; results lead to seasons, never provider files."""
    query = str(query or '').strip()
    if not query:
        return [], False
    if not key:
        raise CatalogError("Vyhledávání seriálů potřebuje TMDb klíč.")
    params = {'query': query, 'page': max(1, int(page or 1)), 'include_adult': 'false'}
    if year:
        year = str(year)
        if not re.fullmatch(r"(?:18|19|20|21)\d{2}|2200", year):
            raise CatalogError("Neplatný rok seriálu.")
        params["first_air_date_year"] = year
    data = _tmdb('search/tv', key, params, language='cs-CZ')
    rows = data.get('results') or []
    # Use English metadata only when Czech title/description is missing.
    if any(_has_asian_script(r.get('name')) or not (r.get('name') or '').strip() or not (r.get('overview') or '').strip() for r in rows):
        try:
            en = _tmdb('search/tv', key, params, language='en-US')
            en_by_id = {str(r.get('id')): r for r in en.get('results', [])}
        except Exception:
            en_by_id = {}
    else:
        en_by_id = {}
    items = []
    seen = set()
    for row in rows:
        fallback = en_by_id.get(str(row.get('id')), {})
        name = (row.get('name') or fallback.get('name') or '').strip()
        if _has_asian_script(name) and fallback.get('name'):
            name = fallback['name']
        if not name or not row.get('id'):
            continue
        identity = str(row['id'])
        if identity in seen:
            continue
        seen.add(identity)
        original = row.get('original_name') or fallback.get('original_name') or name
        date = row.get('first_air_date') or fallback.get('first_air_date') or ''
        if year and date[:4] != year:
            continue
        poster = row.get('poster_path') or fallback.get('poster_path') or ''
        backdrop = row.get('backdrop_path') or fallback.get('backdrop_path') or ''
        items.append({
            'name': name, 'original_name': original, 'year': date[:4], 'release_date': date,
            'plot': (row.get('overview') or fallback.get('overview') or '').strip(),
            'tmdb_id': row.get('id'), 'poster': ('https://image.tmdb.org/t/p/w500' + poster) if poster else '',
            'backdrop': ('https://image.tmdb.org/t/p/w1280' + backdrop) if backdrop else '',
            'tmdb': row.get('vote_average') or fallback.get('vote_average') or None,
            'tmdb_votes': row.get('vote_count') or fallback.get('vote_count') or None,
        })
    return items, page < int(data.get('total_pages', 1))

def search_movies(query, key, page=1):
    """Find movie metadata by title; optional trailing year disambiguates remakes."""
    import re
    query = str(query or "").strip()
    if not query:
        return [], False
    if not key:
        raise CatalogError("Vyhledávání filmů potřebuje TMDb klíč.")
    # A trailing number can be part of a real title (e.g. "Film 1984").
    # Only an explicitly parenthesized year is a filter on the first request.
    match = re.fullmatch(r"(.+?)\s+\((18\d{2}|19\d{2}|20\d{2})\)", query)
    params = {"query": match.group(1).strip() if match else query,
              "page": max(1, int(page or 1)), "include_adult": "false"}
    if match:
        params["year"] = match.group(2)
    data = _tmdb("search/movie", key, params)
    rows, seen = [], set()
    for row in data.get("results") or []:
        if not isinstance(row, dict):
            continue
        ident = row.get("id")
        if not ident or str(ident) in seen or row.get("adult") or not row.get("title"):
            continue
        if match and str(row.get("release_date") or "")[:4] != match.group(2):
            continue
        seen.add(str(ident))
        rows.append(row)
    try:
        more = params["page"] < int(data.get("total_pages") or 1)
    except (ValueError, TypeError):
        more = False
    return _normalize_featured(rows), more


def get_imdb_id(kind, tmdb_id, key):
    """Return the numeric IMDb identifier for OpenSubtitles, when TMDb exposes it."""
    if not key or not tmdb_id:
        return ""
    endpoint = "tv" if kind in ("tv", "series") else "movie"
    try:
        value = _tmdb("%s/%s/external_ids" % (endpoint, urllib.parse.quote(str(tmdb_id))), key, {}).get("imdb_id") or ""
        text = str(value)
        return text[2:] if text.startswith("tt") else text
    except Exception:
        return ""


def series_aliases(tmdb_id, key):
    """Regional names for one exact series ID. A missing catalog is non-fatal."""
    if not key or not str(tmdb_id).isdigit():
        return []
    try:
        data = _tmdb("tv/%s/alternative_titles" % tmdb_id, key, {})
        rows = data.get("results") or []
        return [r["title"].strip() for region in ("JP", "CZ", "SK", "US", "GB")
                for r in rows if r.get("iso_3166_1") == region
                and isinstance(r.get("title"), str) and not _has_asian_script(r["title"])]
    except (OSError, ValueError, TypeError, AttributeError, CatalogError):
        return []


def get_tv_show(tmdb_id, key):
    """Fetch TMDB TV show seasons and metadata."""
    if not key or not tmdb_id:
        raise CatalogError("Detail seriálu vyžaduje TMDb identifikátor.")
    path = "tv/%s" % urllib.parse.quote(str(tmdb_id))
    data = _metadata(_tmdb(path, key, {}))
    data["seasons"] = _numbered_rows(data.get("seasons"), "season_number")
    localized_name = data.get("name") or ""
    data["original_name"] = data.get("original_name") or localized_name
    if not localized_name or _has_asian_script(localized_name):
        try:
            english = _metadata(_tmdb(path, key, {}, language="en-US"))
            if english.get("name"):
                data["name"] = english["name"]
            if not data.get("overview") and english.get("overview"):
                data["overview"] = english["overview"]
        except Exception:
            pass
    genres = data.get("genres")
    data["genres_cz"] = _genre_names([_number(g.get("id")) for g in genres
                                      if isinstance(g, dict)]) if isinstance(genres, list) else []
    return data


def get_tv_season(tmdb_id, season_number, key):
    """Fetch a season's episode list from TMDB."""
    if not key or not tmdb_id:
        raise CatalogError("Seznam dílů vyžaduje TMDb identifikátor.")
    path = "tv/%s/season/%s" % (
        urllib.parse.quote(str(tmdb_id)), urllib.parse.quote(str(season_number)))
    data = _tmdb(path, key, {})
    episodes = _numbered_rows(data.get("episodes"), "episode_number")
    data = dict(data, episodes=episodes)
    if any(not (e.get("name") or "") or _has_asian_script(e.get("name") or "") for e in episodes):
        try:
            english = _tmdb(path, key, {}, language="en-US")
            english_episodes = {int(e.get("episode_number") or 0): e for e in _numbered_rows(english.get("episodes"), "episode_number")}
            for episode in episodes:
                fallback = english_episodes.get(int(episode.get("episode_number") or 0), {})
                current_name = episode.get("name") or ""
                if (not current_name or _has_asian_script(current_name)) and fallback.get("name"):
                    episode["original_name"] = current_name or fallback.get("original_name") or fallback["name"]
                    episode["name"] = fallback["name"]
                if not episode.get("overview") and fallback.get("overview"):
                    episode["overview"] = fallback["overview"]
        except Exception:
            pass
    return data

class BackupItems(list):
    """Expose the fallback cause without changing the catalog result tuple."""


def get_catalog(section, period, genre, page, tmdb_key, year="", sort=""):
    key = tmdb_key.strip()
    combined = section == "series" and genre == "Sci-fi a fantasy"
    horror = section == "series" and genre == "Horor"
    reason = "Žánr Horor" if horror else "Chybí klíč TMDb"
    if key and not horror:
        try:
            return _tmdb_catalog(section, period, genre, page, key, year, sort)
        except (OSError, ValueError, CatalogError) as exc:
            if (period not in ("genre", "week", "month", "filter", "csfd", "best_rated")
                    or (genre and not combined and genre not in CINEMETA_GENRES)):
                raise
            reason = ("TMDb HTTP %d" % exc.code if isinstance(exc, urllib.error.HTTPError)
                      else "TMDb není dostupný")
    if period == "anime":
        raise CatalogError("Katalog Anime potřebuje klíč TMDb.")
    try:
        if combined:
            rows, more, seen, errors = [], False, set(), []
            for part in ("Sci-fi", "Fantasy"):
                try:
                    batch, following = _cinemeta_catalog(section, period, part, page, "", year, sort)
                except (OSError, ValueError, CatalogError) as exc:
                    errors.append(exc)
                    continue
                more = more or following
                for item in batch:
                    identity = str(item["imdb_id"] or (item["name"], item["year"]))
                    if identity not in seen:
                        rows.append(item)
                        seen.add(identity)
            if len(errors) == 2:
                raise errors[0]
            if errors:
                reason += " – část žánrů se nepodařilo načíst"
            if sort == "rating":
                rows.sort(key=lambda item: item["rating"], reverse=True)
            elif sort == "newest" or period in ("week", "month"):
                rows.sort(key=lambda item: item["release_date"] or item["year"], reverse=True)
        else:
            rows, more = _cinemeta_catalog(section, period, genre, page, "", year, sort)
    except (OSError, ValueError, CatalogError) as exc:
        raise CatalogError(reason + ". Záložní katalog není pro tento výběr dostupný.") from exc
    rows = BackupItems(rows)
    rows.notice = reason + " – náhradní katalog Cinemeta"
    return rows, more


# ---------------- Music (Deezer public API, Apple Music RSS for CZ/SK charts) ----------------
DEEZER_GENRES = {"Pop": 132, "Rock": 152, "Rap": 116, "Hip-hop": 116, "Elektronická": 106, "Klasická": 98}
APPLE_COUNTRY = {"Česká": "cz", "Slovenská": "sk"}


def _deezer_items(rows):
    items = []
    for a in rows or []:
        title = a.get("title")
        artist = (a.get("artist") or {}).get("name", "")
        if title:
            items.append({"name": (artist + " – " + title) if artist else title, "year": (a.get("release_date") or "")[:4],
                          "plot": artist, "poster": a.get("cover_xl") or a.get("cover_big") or "", "rating": 0,
                          "q": ((artist + " ") if artist else "") + title})
    return items


def get_music_catalog(period, genre, page):
    index = (page - 1) * 50
    if period in ("week", "month"):
        data = _get("https://api.deezer.com/editorial/0/releases?limit=50&index=%d" % index)
        items = _deezer_items(data.get("data"))
        return items, len(items) >= 50
    if genre in DEEZER_GENRES:
        data = _get("https://api.deezer.com/editorial/%d/charts?limit=50" % DEEZER_GENRES[genre])
        return _deezer_items((data.get("albums") or {}).get("data")), False
    if genre == "Alba":
        data = _get("https://api.deezer.com/chart/0/albums?limit=50&index=%d" % index)
        items = _deezer_items(data.get("data"))
        return items, len(items) >= 50
    if genre in APPLE_COUNTRY:
        data = _get("https://rss.applemarketingtools.com/api/v2/%s/music/most-played/50/albums.json" % APPLE_COUNTRY[genre])
        items = []
        for r in (data.get("feed") or {}).get("results", []):
            artist, title = r.get("artistName", ""), r.get("name", "")
            if title:
                items.append({"name": artist + " – " + title, "year": (r.get("releaseDate") or "")[:4], "plot": artist,
                              "poster": (r.get("artworkUrl100") or "").replace("100x100", "500x500"), "rating": 0,
                              "q": artist + " " + title})
        return items, False
    raise CatalogError("Pro „%s“ zatím není hudební katalog. Použijte Vyhledávání." % (genre or "tuto položku"))


def _normalize_featured(rows):
    items = []
    for r in rows or []:
        name = r.get('title') or r.get('name') or ''
        if not name:
            continue
        date = r.get('release_date') or r.get('first_air_date') or ''
        original = r.get('original_title') or r.get('original_name') or name
        backdrop = r.get('backdrop_path') or ''
        poster = r.get('poster_path') or ''
        items.append({
            'name': name, 'original_name': original, 'year': date[:4], 'release_date': date,
            'plot': (r.get('overview') or '').strip(), 'tmdb_id': r.get('id'),
            'original_language': r.get('original_language') or '',
            'genres': _genre_names(r.get('genre_ids') or []),
            'poster': ('https://image.tmdb.org/t/p/w500' + poster) if poster else '',
            'backdrop': ('https://image.tmdb.org/t/p/w1280' + backdrop) if backdrop else '',
            'rating': r.get('vote_average') or 0,
            'tmdb': r.get('vote_average') or None, 'tmdb_votes': r.get('vote_count') or None,
        })
    return items


def _production_country_codes(row):
    """Return production/origin country ISO codes present on a TMDb result."""
    codes = set()
    for item in row.get('production_countries') or []:
        code = item.get('iso_3166_1') if isinstance(item, dict) else None
        if code:
            codes.add(str(code).upper())
    for code in row.get('origin_country') or []:
        if code:
            codes.add(str(code).upper())
    return codes


def _era_params(era):
    today = datetime.date.today().isoformat()
    ranges = {'1980': ('', '1980-12-31'), '1981': ('1981-01-01', '2000-12-31'),
              '2001': ('2001-01-01', '2010-12-31'), '2011': ('2011-01-01', today),
              '': ('', today)}
    if era not in ranges:
        raise CatalogError('Neplatné časové období.')
    lo, hi = ranges[era]
    result = {'sort_by': 'primary_release_date.desc', 'primary_release_date.lte': hi}
    if lo:
        result['primary_release_date.gte'] = lo
    return result


def get_featured_catalog(mode, page, key, watched=None, era=''):
    """Curated Hlemist.kino rows; all catalog metadata comes from TMDb."""
    if not key:
        raise CatalogError('Tato nabídka potřebuje TMDb API klíč. Doplň ho v Nastavení → Katalogy.')
    page = max(1, int(page or 1))
    if mode in ('weekly_movies', 'weekly_series'):
        kind = 'movie' if mode == 'weekly_movies' else 'tv'
        data = _tmdb('trending/%s/week' % kind, key, {'page': page})
        return _normalize_featured(data.get('results', [])[:10]), False

    if mode in ('monthly_movies', 'monthly_series'):
        # TMDb has no monthly trending endpoint. Current popularity is a proxy,
        # not a measured ranking of views over the last 30 days.
        kind = 'movie' if mode == 'monthly_movies' else 'tv'
        params = {'sort_by': 'popularity.desc'}
        excluded = ()
        if kind == 'tv':
            # Scripted series (4) or miniseries (2). The TV type alone
            # also includes animation and documentary miniseries.
            params['with_type'] = '2|4'
            excluded = (16, 99, 10763, 10764, 10767)
            params['without_genres'] = ','.join(map(str, excluded))
        rows, seen = [], set()
        max_pages = 5 if kind == 'tv' else 2
        for p in range(1, max_pages + 1):
            try:
                data = _tmdb('discover/' + kind, key, dict(params, page=p))
            except Exception:
                if rows:
                    break
                raise
            results = data.get('results') or []
            for row in results:
                if not isinstance(row, dict):
                    continue
                ident = str(row.get('id') or '')
                if not ident or ident in seen or row.get('adult') or not (row.get('title') or row.get('name')):
                    continue
                if excluded and any(g in excluded for g in (row.get('genre_ids') or [])):
                    continue
                seen.add(ident)
                rows.append(row)
                if len(rows) == 30:
                    return _normalize_featured(rows), False
            try:
                last_page = int(data.get('total_pages') or max_pages)
            except (TypeError, ValueError):
                last_page = max_pages
            if not results or p >= last_page:
                break
        return _normalize_featured(rows), False

    if mode in ('reality_cz', 'reality_other'):
        czech = mode == 'reality_cz'
        params = {'page': page, 'sort_by': 'popularity.desc', 'with_genres': '10764'}
        if czech:
            params['with_origin_country'] = 'CZ'
        data = _tmdb('discover/tv', key, params)
        rows, seen = [], set()
        for row in data.get('results') or []:
            ident = row.get('id')
            if not ident or ident in seen or row.get('adult') or not row.get('name'):
                continue
            if 10764 not in (row.get('genre_ids') or []):
                continue
            # Czech co-productions belong only in the Czech folder.
            if ('CZ' in _production_country_codes(row)) != czech:
                continue
            seen.add(ident)
            rows.append(row)
        return _normalize_featured(rows), page < min(int(data.get('total_pages') or 1), 500)

    if mode in ('czsk_movies', 'christmas_all', 'fairy_cz'):
        params = dict(_era_params(era), page=page)
        if mode == 'christmas_all':
            params['with_keywords'] = '207317'
        else:
            params['with_origin_country'] = 'CZ|SK|XC'
            params['without_genres'] = '99,10402'
            params['with_runtime.gte'] = 40
            params['include_adult'] = 'false'
            if mode == 'fairy_cz':
                params['with_genres'] = '10751|14'
        data = _tmdb('discover/movie', key, params)
        rows = []
        for row in data.get('results', []):
            date = row.get('release_date') or ''
            if not date or date > params['primary_release_date.lte'] or date < params.get('primary_release_date.gte', ''):
                continue
            if mode != 'christmas_all':
                countries = _production_country_codes(row)
                if countries and not countries.intersection({'CZ', 'SK', 'XC', 'CS'}):
                    continue
                if set(row.get('genre_ids') or []).intersection({99, 10402}):
                    continue
                if row.get('runtime') is not None and row['runtime'] < 40:
                    continue
                if row.get('adult'):
                    continue
            rows.append(row)
        rows.sort(key=lambda row: row.get('release_date') or '', reverse=True)
        return _normalize_featured(rows), page < int(data.get('total_pages', 1))

    if mode in ('christmas_cz', 'christmas_foreign'):
        # The old implementation confused original language with production
        # country. Use TMDb's country metadata where available and apply a
        # defensive local check to avoid Czech/Slovak titles in the foreign list.
        params = dict(_era_params(era), page=page, with_keywords='207317', include_adult='false')
        domestic = {'CZ', 'SK', 'XC', 'CS'}
        checked, errors, more = {}, [], False
        # Filter before TMDb paginates. Discover rows may omit country metadata.
        for country in (('CZ', 'SK', 'XC') if mode == 'christmas_cz' else (None,)):
            query = dict(params, with_origin_country=country) if country else params
            try:
                data = _tmdb('discover/movie', key, query)
                more = more or page < int(data.get('total_pages') or 1)
            except (OSError, ValueError, CatalogError) as exc:
                errors.append(exc)
                continue
            for row in data.get('results', []):
                date = row.get('release_date') or ''
                if not date or not params.get('primary_release_date.gte', '') <= date <= params['primary_release_date.lte']:
                    continue
                if row.get('adult') or not row.get('id'):
                    continue
                countries = _production_country_codes(row)
                if countries:
                    local = bool(countries & domestic)
                else:
                    local = bool(country) or (row.get('original_language') or '').lower() in ('cs', 'sk')
                if local == bool(country):
                    checked[row['id']] = row
        if errors and not checked and len(errors) == (3 if mode == 'christmas_cz' else 1):
            raise errors[0]
        rows = sorted(checked.values(), key=lambda row: row['release_date'], reverse=True)
        return _normalize_featured(rows), more

    if mode in ('best_cz_movies', 'best_cz_series'):
        kind = 'movie' if mode == 'best_cz_movies' else 'tv'
        rows, seen, errors = [], set(), []
        more = False
        for country in ('CZ', 'SK'):
            params = {'page': page, 'sort_by': 'vote_average.desc', 'vote_count.gte': 20,
                      'with_origin_country': country,
                      'include_adult': 'false'}
            try:
                data = _tmdb('discover/' + kind, key, params)
                more = more or page < int(data.get('total_pages') or 1)
            except (OSError, ValueError, CatalogError) as exc:
                errors.append(exc)
                continue
            for row in data.get('results', []):
                origins = _production_country_codes(row)
                if (origins and country not in origins) or row.get('adult'):
                    continue
                if not row.get('id') or row['id'] in seen:
                    continue
                seen.add(row['id'])
                rows.append(row)
        if errors and not rows:
            raise errors[0]
        return _normalize_featured(rows), more

    if mode in ('cz_movies', 'sk_movies', 'cz_series', 'sk_series'):
        # Separate country catalogues use TMDb production-country metadata.
        # Do not equate original language with production country: a Czech
        # production may be multilingual and a Slovak production may be Czech-dubbed.
        kind = 'movie' if mode.endswith('_movies') else 'tv'
        country = 'CZ' if mode.startswith('cz_') else 'SK'
        params = {
            'page': page,
            'sort_by': ('primary_release_date' if kind == 'movie' else 'first_air_date') + '.desc',
            ('primary_release_date' if kind == 'movie' else 'first_air_date') + '.lte': datetime.date.today().isoformat(),
            'with_origin_country': country,
            'vote_count.gte': 5 if kind == 'movie' else 3,
        }
        if kind == 'movie':
            params.update(_era_params(era), without_genres='99,10402', include_adult='false')
            params['with_runtime.gte'] = 40
        data = _tmdb('discover/' + kind, key, params)
        rows = data.get('results', [])
        # Defensive local check: only retain results explicitly marked with the
        # requested production country when TMDb includes origin_country.
        checked = []
        for row in rows:
            origins = _production_country_codes(row)
            if origins and country not in origins:
                continue
            if kind == 'movie':
                date = row.get('release_date') or ''
                if not date or date > params['primary_release_date.lte'] or date < params.get('primary_release_date.gte', ''):
                    continue
                if row.get('adult') or set(row.get('genre_ids') or []).intersection({99, 10402}):
                    continue
            checked.append(row)
        return _normalize_featured(checked), page < int(data.get('total_pages', 1))

    if mode == 'cimrman':
        # Theatre recordings are intentionally included. Search movie and TV
        # records, de-duplicate by TMDb id, and reject obvious unrelated hits.
        found = {}
        queries = ('Divadlo Járy Cimrmana', 'Jára Cimrman', 'Cimrman')
        for query in queries:
            data = _tmdb('search/multi', key, {'query': query, 'page': page})
            for row in data.get('results', []):
                media = row.get('media_type')
                if media not in ('movie', 'tv') or not row.get('id'):
                    continue
                title = (row.get('title') or row.get('name') or '').casefold()
                original = (row.get('original_title') or row.get('original_name') or '').casefold()
                overview = (row.get('overview') or '').casefold()
                haystack = ' '.join((title, original, overview))
                relevant = any(token in haystack for token in
                               ('cimrman', 'cimrmana', 'cimrmanem', 'divadlo járy',
                                'divadlo jary', 'záskok', 'zaskok', 'dobytí severního',
                                'dobytí severni'))
                countries = _production_country_codes(row)
                lang = (row.get('original_language') or '').lower()
                if countries and not countries.intersection({'CZ', 'SK'}):
                    continue
                if not countries and lang not in ('cs', 'sk') and not relevant:
                    continue
                # A search hit is not sufficient by itself: keep relevant theatre
                # recordings even if their metadata has no country field.
                # Exact theatre-name search may return a recording titled only
                # by the play name (for example "Záskok"). Keep Czech/Slovak
                # records from that targeted query even if the synopsis omits
                # the theatre name.
                targeted_theatre_hit = query == 'Divadlo Járy Cimrmana' and bool(
                    countries.intersection({'CZ', 'SK'}) or lang in ('cs', 'sk'))
                if not relevant and not targeted_theatre_hit:
                    continue
                found[(media, row['id'])] = row
        rows = sorted(found.values(), key=lambda r: (r.get('popularity') or 0), reverse=True)
        return _normalize_featured(rows), False

    if mode == 'for_you':
        seeds = [x for x in (watched or []) if isinstance(x, dict) and x.get('section') == 'movies']
        seen = {str(x['tmdb_id']) for x in seeds if x.get('tmdb_id')}
        found, used = {}, set()
        def collect(rows):
            for row in rows:
                ident = str(row.get('id') or '')
                if ident and ident not in seen and not row.get('adult') and row.get('title'):
                    found.setdefault(ident, row)
        for seed in seeds[:4]:
            try:
                seed_id = str(seed.get('tmdb_id') or '')
                if not seed_id.isdigit():
                    query = seed.get('q') or seed.get('name')
                    if not query:
                        continue
                    candidates = _tmdb('search/movie', key, {'query': query, 'page': 1}).get('results') or []
                    seed_id = str(candidates[0].get('id') or '') if candidates else ''
                if not seed_id.isdigit() or seed_id in used:
                    continue
                used.add(seed_id)
                seen.add(seed_id)
                collect(_tmdb('movie/%s/recommendations' % seed_id, key, {'page': 1}).get('results') or [])
            except Exception:
                continue
        rows = sorted((r for i, r in found.items() if i not in seen), key=lambda r: (r.get('vote_average') or 0, r.get('popularity') or 0), reverse=True)
        if not rows:
            # Cold start or no usable recommendations: show popular movies.
            data = _tmdb('discover/movie', key, {'page': page, 'sort_by': 'popularity.desc', 'include_adult': 'false', 'vote_count.gte': 100})
            collect(data.get('results') or [])
            return _normalize_featured(list(found.values())), page < int(data.get('total_pages') or 1)
        start = (page - 1) * 20
        return _normalize_featured(rows[start:start + 20]), start + 20 < len(rows)

    raise CatalogError('Tato katalogová nabídka není dostupná.')
