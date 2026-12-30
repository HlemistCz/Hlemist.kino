"""Manual viewing state: exact catalogue identities, not filenames."""
import datetime
import time
from .playback import content_identity


def scope(row):
    section = row.get("section")
    ident = str(row.get("show_tmdb_id") or row.get("tmdb_id") or "") if section == "series" else str(row.get("tmdb_id") or "")
    if section not in ("movies", "series") or not ident.isdigit() or int(ident) <= 0:
        raise ValueError("Chybí identifikátor TMDb.")
    if section == "movies":
        return section, ident
    if row.get("episode") not in (None, ""):
        if row.get("season") in (None, ""):
            raise ValueError("Chybí řada.")
        key = content_identity(row)
        if key is None:
            raise ValueError("Neplatný díl.")
        return key
    return section, ident


def matches(row, target):
    key = content_identity(row)
    return bool(key and key[:len(target)] == target)


def aired_entries(row, show, get_season, today=None):
    """Fetch complete regular-season metadata only after an explicit bulk action."""
    today = today or datetime.date.today()
    key = scope(row)
    if key[0] != "series" or len(key) != 2:
        raise ValueError("Neplatný seriál.")
    seasons = show.get("seasons")
    if not isinstance(seasons, list) or not seasons:
        raise ValueError("Chybí řady.")
    result = []
    seen = set()
    for season in seasons:
        n = int(season["season_number"])
        if n == 0:
            continue
        if n < 0 or n in seen:
            raise ValueError("Neplatná řada.")
        seen.add(n)
        if int(season.get("episode_count") or 0) <= 0:
            continue
        episodes = get_season(n).get("episodes")
        if not isinstance(episodes, list) or len(episodes) != int(season["episode_count"]):
            raise ValueError("Neúplný seznam dílů.")
        numbers = set()
        for ep in episodes:
            number = int(ep["episode_number"])
            if number <= 0 or number in numbers:
                raise ValueError("Neplatný díl.")
            numbers.add(number)
            try:
                aired = datetime.date.fromisoformat(ep.get("air_date") or "")
            except (TypeError, ValueError):
                continue
            if aired > today:
                continue
            name = row.get("name") or show.get("name") or "Seriál"
            search = row.get("original_title") or show.get("original_name") or name
            result.append(dict(section="series", show_tmdb_id=key[1], show_name=name,
                               search_name=search, season=n, episode=number,
                               name="%s – %02d×%02d %s" % (name,n,number,ep.get("name") or ""),
                               q="%s S%02dE%02d" % (search,n,number)))
    return result


def update(progress, completed, target, entries, mark, now=None):
    """Return both lists. Manual marks do not manufacture a played source."""
    now = time.time() if now is None else now
    if not mark:
        return ([r for r in progress if not matches(r,target)],
                [r for r in completed if not matches(r,target)])
    keys = {content_identity(r) for r in entries}
    if not keys or None in keys or any(k[:len(target)] != target for k in keys):
        raise ValueError("Neplatný rozsah.")
    existing = {content_identity(r) for r in completed}
    added = []
    for row in entries:
        key = content_identity(row)
        if key not in existing:
            # Keep source only from genuine saved progress, never fabricate one.
            prior = next((p for p in progress if content_identity(p) == key), {})
            record = dict(row, src=prior.get("src",""), t=now, manual=True)
            added.append(record)
            existing.add(key)
    return ([r for r in progress if content_identity(r) not in keys], added + completed)
