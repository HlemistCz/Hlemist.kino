"""Shared Kodi playback hand-off and atomic progress persistence."""
import hashlib
import json
import os
import tempfile
import time
import urllib.parse
import xbmcgui

WINDOW = 10000
PROPERTY = "HlemistKino.NextPlay"
TTL_SECONDS = 120


def media_key(value):
    """Match the resolved URL without sending headers or keeping signed URLs."""
    value = (value or "").split("|", 1)[0].strip()
    if not value:
        return ""
    parsed = urllib.parse.urlsplit(value)
    normalized = urllib.parse.urlunsplit((
        parsed.scheme.lower(), parsed.netloc.lower(),
        urllib.parse.quote(urllib.parse.unquote(parsed.path), safe="/:@+"),
        parsed.query, ""
    ))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def content_identity(item):
    """Stable identity only from catalogue ID, never filename guessing."""
    section = item.get("section")
    ident = str((item.get("show_tmdb_id") or item.get("tmdb_id")) if section == "series" else item.get("tmdb_id") or "")
    if not ident.isdigit() or int(ident) <= 0:
        return None
    if section == "movies":
        return section, ident
    if section == "series":
        try:
            season, episode = int(item.get("season") or 0), int(item.get("episode") or 0)
            if season >= 0 and episode > 0:
                return section, ident, season, episode
        except (ValueError, TypeError):
            pass
    return None


def same_progress_item(first, second, same_source_only=False):
    a = str(first.get("src") or "").split("|", 1)[0]
    b = str(second.get("src") or "").split("|", 1)[0]
    ia, ib = content_identity(first), content_identity(second)
    # Contradictory verified catalogue IDs must not leak progress.
    if not same_source_only and ia and ib:
        return ia == ib
    return bool(a and a == b)


def find_progress(items, requested, src, same_source_only=False):
    target = dict(requested, src=src)
    matches = [i for i in items if same_progress_item(i, target, same_source_only)]
    def number(item, field):
        try:
            return max(0, float(item.get(field) or 0))
        except (ValueError, TypeError, OverflowError):
            return 0
    # Prefer newest nonzero record over an unsuccessful launch with no progress.
    return max(matches, key=lambda i: (number(i, "position") > 5, number(i, "updated"), number(i, "position")), default={})


_EPISODE_FIELDS = ("section", "next_q", "next_name", "next_season", "next_episode", "next_status",
                   "show_tmdb_id", "tmdb_id", "show_name", "search_name", "show_year", "season", "episode")


def arm_language_selection(url, entry=None, viewer="main"):
    try:
        xbmcgui.Window(WINDOW).setProperty(PROPERTY, json.dumps(
            {"key": media_key(url), "until": time.time() + TTL_SECONDS, "viewer": viewer,
             "episode": {k: entry[k] for k in _EPISODE_FIELDS if k in entry}
             if isinstance(entry, dict) and entry.get("section") == "series" else None}))
    except Exception:
        # Without a verified match, leave Kodi's own audio/subtitle settings alone.
        pass


def claim_playback(url):
    win = xbmcgui.Window(WINDOW)
    raw = win.getProperty(PROPERTY)
    if not raw:
        return False
    try:
        pending = json.loads(raw)
        if pending["until"] < time.time():
            win.clearProperty(PROPERTY)
            return False
        key = media_key(url)
        if key and key == pending["key"]:
            win.clearProperty(PROPERTY)
            return pending
    except (ValueError, KeyError, TypeError):
        win.clearProperty(PROPERTY)
    return False


def claim_language_selection(url):
    return bool(claim_playback(url))


def write_progress(path, entries, limit=150):
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".progress-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(entries if limit is None else entries[:limit], f, ensure_ascii=False)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
