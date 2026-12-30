# -*- coding: utf-8 -*-
"""Hlemist.kino – Kodi 21 / Python 3 entry point."""
import sys
from resources.lib.privacy import safe_error, FastShareLoginError
import json
import re
import os
import time
import datetime
import urllib.parse
import xbmcvfs
import xbmc
import xbmcgui
import xbmcplugin
import xbmcaddon
from resources.lib.providers import search_all, estimated_bitrate, fmt_size, fmt_duration, duration_seconds, is_playable, webshare_login, webshare_resolve, fastshare_login, fastshare_cookie_suffix, fastshare_top, fastshare_search, hellspy_resolve
from resources.lib import explore
from resources.lib.catalogs import search_movies, get_catalog, get_music_catalog, get_featured_catalog, get_tv_show, get_tv_season, get_movie_search_titles, search_tv_shows, get_imdb_id, CatalogError
from resources.lib import probe as probe_mod
from resources.lib import ratings as ratings_mod
from resources.lib import qr as qr_mod
from resources.lib import checks as checks_mod
from resources.lib import manual_view, profile_rows, playback, menu_art, profiles, parental, intro_markers, intro_osd, rating_offer
from resources.lib.cache_io import atomic_json, prune
from resources.lib import serialzone as serialzone_mod

TMDB_FALLBACK_KEY = "131b9a82ee01510138ba25ae6637beaa"  # záložní TMDb klíč; vlastní se zadává v Nastavení

ADDON = xbmcaddon.Addon()


def tmdb_key():
    """User's own TMDb key from Settings, otherwise the bundled fallback."""
    return (ADDON.getSetting("tmdb_api_key") or "").strip() or TMDB_FALLBACK_KEY


def cz_plural(n, one, few, many):
    n = abs(int(n))
    if n == 1:
        return one
    if 2 <= n <= 4:
        return few
    return many
HANDLE = int(sys.argv[1]) if __name__ == "__main__" else -1
BASE = sys.argv[0]
ACTIVE_PROFILE = profiles.MAIN

SECTIONS = {
    "movies": {"label": "Filmy", "icon": "🎬", "genres": ["Akční", "Komedie", "Drama", "Horor", "Krimi", "Sci-fi", "Fantasy", "Romantické", "Thriller", "Dokumentární", "České", "Slovenské", "Kids"]},
    "series": {"label": "Seriály", "icon": "📺", "genres": ["Akční", "Komedie", "Drama", "Krimi", "Sci-fi a fantasy", "Horor", "České", "Slovenské", "Kids"]},
    "music": {"label": "Hudba", "icon": "🎵", "genres": ["Pop", "Rock", "Rap", "Hip-hop", "Elektronická", "Klasická", "Česká", "Slovenská", "Alba", "Koncerty"]},
}


def set_info(li, info):
    """Set Kodi VideoInfoTag fields while tolerating optional API differences."""
    try:
        tag = li.getVideoInfoTag()
        base = (("setTitle", "title"), ("setPlot", "plot"),
                ("setYear", "year"), ("setPremiered", "premiered"),
                ("setMediaType", "mediatype"), ("setDuration", "duration"))
        for method, key in base:
            if key not in info or info[key] in (None, ""):
                continue
            value = int(info[key]) if key in ("year", "duration") else info[key]
            getattr(tag, method)(value)
        optional = (("setOriginalTitle", "originaltitle"), ("setGenres", "genres"))
        for method, key in optional:
            if info.get(key):
                try:
                    getattr(tag, method)(info[key])
                except Exception:
                    pass
    except Exception:
        fallback = {k: v for k, v in info.items()
                    if k in ("title", "plot", "year", "premiered", "mediatype", "duration")}
        try:
            li.setInfo("video", fallback)
        except Exception:
            pass


def url_for(**query):
    query["_viewer"] = ACTIVE_PROFILE
    return BASE + "?" + urllib.parse.urlencode(query)


_view_snapshot = None


def _marked(label, row):
    global _view_snapshot
    if _view_snapshot is None or _view_snapshot[0] != ACTIVE_PROFILE:
        from resources.lib.view_state import Snapshot
        _view_snapshot = (ACTIVE_PROFILE, Snapshot(load_completed(), load_progress()))
    return _view_snapshot[1].label(label, row, viewing_label)


def viewing_menu(li, row, add_list=True, existing=()):
    """Same commands for catalogue items, episodes and saved lists."""
    if not hasattr(li, "addContextMenuItems"):
        return
    try:
        target = manual_view.scope(row)
    except (ValueError, TypeError):
        if existing:
            li.addContextMenuItems(list(existing))
        return
    fields = ("section", "tmdb_id", "show_tmdb_id", "season", "episode", "name",
              "show_name", "search_name", "show_year", "year", "q", "poster", "original_title")
    route = {k: row[k] for k in fields if row.get(k) not in (None, "")}
    bulk = target[0] == "series" and len(target) == 2
    menu = list(existing)
    for op, label in (("mark", "Označit odvysílané díly jako zhlédnuté" if bulk else "Označit jako zhlédnuté"),
                      ("reset", "Označit celý seriál jako nezhlédnutý" if bulk else "Označit jako nezhlédnuté"),
                      ("resume", "Pokračovat ve sledování"),
                      ("history", "Odebrat z historie sledování")):
        menu.append((label, "RunPlugin(%s)" % url_for(action="viewing_action", op=op, **route)))
    if add_list:
        listing = dict(route)
        if target[0] == "series":
            listing = dict(section="series", tmdb_id=target[1], name=row.get("show_name") or row.get("name", ""),
                           q=row.get("search_name") or row.get("name",""), year=row.get("show_year") or row.get("year",""),
                           original_title=row.get("search_name") or row.get("original_title",""), poster=row.get("poster",""))
        menu.append(("Přidat seriál do Mého seznamu" if len(target)==4 else "Přidat do Mého seznamu",
                     "RunPlugin(%s)" % url_for(action="mylist_add", **listing)))
    li.addContextMenuItems(menu)


def viewing_action(params):
    global _view_snapshot
    dlg = xbmcgui.Dialog()
    root = _profile_root()
    try:
        target = manual_view.scope(params)
        op = params.get("op")
        if op not in ("mark", "reset", "resume", "history"):
            raise ValueError("Neplatná akce.")
        if params.get("_viewer") != ACTIVE_PROFILE or profiles.active(root) != ACTIVE_PROFILE:
            raise ValueError("Profil se změnil.")
        if xbmc.Player().isPlaying():
            dlg.ok("Sledování", "Nejprve ukonči přehrávání.")
            return
        bulk = target[0] == "series" and len(target) == 2
        if op == "resume":
            with _parent_lock(root) as got:
                if not got or profiles.active(root) != ACTIVE_PROFILE:
                    raise ValueError("Profil se změnil.")
                candidates = [r for r in profile_rows.read(_progress_path())
                              if manual_view.matches(r,target) and r.get("src")
                              and _safe_history_seconds(r.get("position")) > 5]
                item = max(candidates, key=lambda r: _safe_history_seconds(r.get("updated")), default=None)
                if item:
                    xbmc.executebuiltin("PlayMedia(%s)" % url_for(**_replay_params(item, resume="1")))
                    return
            dlg.ok("Sledování", "Pro tento titul není uložena rozkoukaná pozice.")
            return
        entries = [dict(params)]
        if op == "mark" and bulk:
            if not dlg.yesno("Sledování", "Označit všechny dosud odvysílané běžné díly? Speciály a díly bez data se nezmění."):
                return
            show = get_tv_show(target[1], tmdb_key())
            entries = manual_view.aired_entries(params, show, lambda n: get_tv_season(target[1], n, tmdb_key()))
            if not entries:
                dlg.ok("Sledování", "Žádné odvysílané díly se nepodařilo ověřit.")
                return
            if not dlg.yesno("Sledování", "Označit %d ověřených dílů jako zhlédnuté? Jejich rozkoukané pozice budou odstraněny." % len(entries)):
                return
        elif op in ("mark", "reset", "history"):
            message = {"mark": "Označit jako zhlédnuté? Případná rozkoukaná pozice se odstraní.",
                       "reset": "Odstranit označení zhlédnuto i rozkoukané pozice pro tento %s?" % ("celý seriál" if bulk else "titul"),
                       "history": "Odebrat z historie přehrávání? Stav zhlédnutí, pozice a Můj seznam zůstanou zachovány."}[op]
            if not dlg.yesno("Sledování", message):
                return
        with _parent_lock(root) as got:
            if not got or profiles.active(root) != ACTIVE_PROFILE or xbmc.Player().isPlaying():
                raise ValueError("Profil nebo přehrávání se změnilo.")
            if op == "history":
                profile_rows.edit(_watch_path(), lambda rows: [r for r in rows if not manual_view.matches(r,target)])
            else:
                # Store only catalogue data, not action parameters or viewer tokens.
                clean = [{k:v for k,v in row.items() if k not in ("action","op","_viewer")} for row in entries]
                profile_rows.edit_playback(_progress_path(), lambda p,c: manual_view.update(p,c,target,clean,op=="mark"))
        _view_snapshot = None
        dlg.notification("Sledování", "Změna uložena.")
        xbmc.executebuiltin("Container.Refresh")
    except (OSError, ValueError, TypeError, KeyError, RecursionError, CatalogError) as exc:
        xbmc.log("HK viewing: " + type(exc).__name__, xbmc.LOGWARNING)
        dlg.ok("Sledování", "Akci se nepodařilo bezpečně dokončit. Zkus to znovu.")


def add_folder(label, **query):
    if query.get("action") in ("search","tv_seasons","play") and (query.get("tmdb_id") or query.get("show_tmdb_id") or query.get("src")):
        label = _marked(label,query)
    li = xbmcgui.ListItem(label=label)
    menu_art.apply(li, label, query)
    if query.get("action") in ("search", "tv_seasons"):
        viewing_menu(li, dict(query, section="series", name=query.get("name") or label) if query.get("action")=="tv_seasons" else dict(query, name=query.get("title") or query.get("name") or label))
    xbmcplugin.addDirectoryItem(HANDLE, url_for(**query), li, True)


def _page_number(value, minimum=1):
    """Normalize malformed navigation parameters without breaking the directory."""
    try:
        return max(minimum, int(value))
    except (ValueError, TypeError):
        return minimum


def add_pagination_navigation(params, page, more, label="Další strana »"):
    """Navigation works from every paged view; keep all active filters."""
    page = _page_number(page)
    if page > 1:
        add_folder("« Předchozí strana", **dict(params, page=page - 1))
    if more:
        add_folder(label, **dict(params, page=page + 1))
    add_folder("⌂ Návrat do menu", action="home")


def add_info(label, message):
    li = xbmcgui.ListItem(label=label)
    set_info(li, {"title": label, "plot": message})
    li.setProperty("IsPlayable", "false")
    xbmcplugin.addDirectoryItem(HANDLE, url_for(action="info", message=message), li, False)


def search_prompt(section):
    title = {"movies": "Hledat film", "series": "Hledat seriál", "music": "Hledat hudbu"}.get(section, "Hledat")
    keyboard = xbmc.Keyboard("", title)
    keyboard.doModal()
    if keyboard.isConfirmed() and keyboard.getText().strip():
        action = "movie_search" if section == "movies" else "search"
        xbmc.executebuiltin("Container.Update(%s)" % url_for(action=action, q=keyboard.getText().strip(), section=section, hist="1"))


def _profile_root():
    root = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))
    os.makedirs(root, exist_ok=True)
    return root


def _personal_path(name):
    return profiles.personal_path(_profile_root(), ACTIVE_PROFILE, name)


def _shared_path(name):
    return os.path.join(_profile_root(), name)


def _hist_path():
    return _personal_path("history.json")


def _probe_path():
    return _shared_path("probe.json")


def load_probe_cache():
    try:
        with open(_probe_path(), encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return {}
    if not isinstance(data, dict):
        return {}
    return prune({key:row for key,row in data.items() if isinstance(row,dict)
                  and all(isinstance(row[k], (str,list)) for k in ("audio","subs") if k in row)},
                 30 * 86400, 2000)


def _probe_cache_key(url):
    # Never store credentials/tokens in the cache key; hash the stable URL only.
    import hashlib
    stable = (url or "").split("|", 1)[0].strip()
    return "url:" + hashlib.sha256(stable.encode("utf-8")).hexdigest()


def save_probe(name, url, audio, subs, details=None):
    data = load_probe_cache()
    from resources.lib.episode_status import scope_id
    record = {"t": time.time(), "audio": audio, "subs": subs,
              "access_scope": scope_id(ACTIVE_PROFILE, _news_settings())}
    if details:
        record.update({k: details.get(k) for k in ("container", "audio_tracks", "subtitle_tracks", "audio_detail", "subtitle_detail", "width", "height")})
    data[_probe_cache_key(url)] = record
    try:
        atomic_json(_probe_path(), prune(data, 30 * 86400, 2000))
    except Exception as exc:
        xbmc.log("Hlemist.kino cache: %s" % safe_error(exc), xbmc.LOGWARNING)


def _webshare_link(ident):
    token = ADDON.getSetting("webshare_token")
    if not token:
        token = webshare_login(ADDON.getSetting("webshare_user"), ADDON.getSetting("webshare_pass"))
        ADDON.setSetting("webshare_token", token)
    try:
        return webshare_resolve(ident, token)
    except Exception:
        # A stale session is refreshed once; credentials remain on this device.
        token = webshare_login(ADDON.getSetting("webshare_user"), ADDON.getSetting("webshare_pass"))
        ADDON.setSetting("webshare_token", token)
        return webshare_resolve(ident, token)


def _with_fastshare_cookie(src):
    """Attach a fresh FastShare session cookie to direct links on all FastShare hosts."""
    host = urllib.parse.urlparse((src or "").split("|", 1)[0]).netloc.lower()
    if "fastshare" in host and "|" not in src and "/free/" not in src:
        src += fastshare_cookie_suffix(fastshare_login(ADDON.getSetting("fastshare_user"), ADDON.getSetting("fastshare_pass")))
    return src


def probe_file(params):
    name, url = params.get("name", ""), params.get("src", "")
    dlg = xbmcgui.Dialog()
    if not url:
        dlg.ok("Hlemist.kino", "Soubor nemá přímý odkaz, ověřit ho nejde.")
        return
    if not dlg.yesno("Zjistit jazyky", "Kontrola přečte až 0,75 MiB, u MP4 až 4,75 MiB. Poskytovatel může odečíst kredit. Pokračovat?"):
        return
    try:
        direct = url
        if url.startswith("hellspy://"):
            direct = hellspy_resolve(url)
        elif url.startswith("webshare://"):
            direct = _webshare_link(url.split("://", 1)[1])
        result = probe_mod.probe(direct)
    except Exception as exc:
        xbmc.log("Hlemist.kino probe: %s" % safe_error(exc), xbmc.LOGWARNING)
        dlg.ok("Hlemist.kino", "Ověření se nepovedlo: %s" % safe_error(exc))
        return
    audio, subs = probe_mod.summarize(result)
    save_probe(name, url, audio, subs, {
        "container": result.get("container", ""),
        "audio_tracks": len(result.get("audio", [])),
        "subtitle_tracks": len(result.get("subs", [])),
        "audio_detail": "; ".join("%s %s%s" % (x.get("lang", "?"), x.get("codec", ""), (" %sch" % x.get("ch")) if x.get("ch") else "") for x in result.get("audio", [])),
        "subtitle_detail": "; ".join("%s %s" % (x.get("lang", "?"), x.get("codec", "")) for x in result.get("subs", [])),
        "width": result.get("width", 0),
        "height": result.get("height", 0),
    })
    resolution = "%s × %s" % (result.get("width"), result.get("height")) if result.get("width") and result.get("height") else "nezjištěno"
    dlg.ok("Technické informace souboru", "Kontejner: %s\nRozlišení: %s\nZvuk: %s (%d stop)\nTitulky: %s (%d stop)\n\nOvěřeno ze souboru; výsledek se uloží na 30 dní." % (
        result.get("container", "?"), resolution, audio, len(result.get("audio", [])),
        subs, len(result.get("subs", []))))
    xbmc.executebuiltin("Container.Refresh")


def _watch_path():
    return _personal_path("watched.json")


def _progress_path():
    return _personal_path("progress.json")


def load_progress():
    try:
        return profile_rows.read(_progress_path())
    except (OSError,ValueError,RecursionError) as exc:
        xbmc.log("HK progress: " + type(exc).__name__, xbmc.LOGWARNING)
        return []


def mark_progress_watched_silent(src):
    key = str(src or "").split("|", 1)[0]
    profile_rows.edit(_progress_path(), lambda rows: [
        i for i in rows if str(i.get("src") or "").split("|", 1)[0] != key])


def mark_progress_watched(src):
    try:
        mark_progress_watched_silent(src)
    except (OSError,ValueError,RecursionError):
        xbmcgui.Dialog().ok("Hlemist.kino", "Rozkoukané položky nelze bezpečně změnit.")
        return
    xbmcgui.Dialog().notification("Hlemist.kino", "Položka odebrána z rozkoukaných.", xbmcgui.NOTIFICATION_INFO, 2500)
    xbmc.executebuiltin("Container.Refresh")


_EPISODE_TEXT = ("show_tmdb_id", "show_name", "search_name", "show_year", "year", "original_title", "next_q", "next_name")
_EPISODE_NUMBERS = ("season", "episode", "next_season", "next_episode")


def _episode_identity(item):
    result = {k: item[k] for k in _EPISODE_TEXT + _EPISODE_NUMBERS if item.get(k) not in ("", None)}
    successor = ("next_q", "next_name", "next_season", "next_episode")
    if item.get("section") == "series":
        status = item.get("next_status")
        # Empty query parameters are dropped by Kodi URL parsing. A non-empty
        # marker distinguishes a confirmed final episode from missing metadata.
        explicit_none = status == "none"
        if explicit_none:
            result.update(next_status="none",next_q="",next_name="",next_season="0",next_episode="0")
        elif item.get("next_q"):
            result["next_status"] = "known"
        else:
            for k in successor:
                result.pop(k,None)
    if item.get("section") == "series" and not result.get("show_tmdb_id") and item.get("tmdb_id"):
        result["show_tmdb_id"] = item["tmdb_id"]  # compatibility with 0.3.75 progress
    return result


def _safe_history_seconds(value):
    """Malformed or old history values must never prevent reopening a video."""
    try:
        seconds = int(float(value))
        return max(0, seconds)
    except (TypeError, ValueError, OverflowError):
        return 0


def _replay_params(item, **extra):
    src = str(item.get("src") or "").split("|", 1)[0]
    result = dict(action="play", src=src, name=item.get("name") or "Video",
                  section=item.get("section", "movies"), q=item.get("q", ""))
    if item.get("tmdb_id") and result["section"] != "series":
        result["tmdb_id"] = item["tmdb_id"]
    result.update(_episode_identity(item))
    host = urllib.parse.urlsplit(src.split("|", 1)[0]).hostname or ""
    if "fastshare" in host.lower():
        result["refresh_fs"] = "1"
    result.update(extra)
    return result


def show_continue(section):
    items = [i for i in load_progress() if (i.get("section") == section or (section == "all" and i.get("section") in ("movies", "series"))) and _safe_history_seconds(i.get("position", 0)) > 5]
    if not items:
        xbmcgui.Dialog().notification("Hlemist.kino", "Nemáš tu žádný rozkoukaný titul.", xbmcgui.NOTIFICATION_INFO, 3000)
    for i in items:
        pos = max(0, _safe_history_seconds(i.get("position", 0)))
        total = max(0, _safe_history_seconds(i.get("total", 0)))
        pct = int(min(100, pos * 100 / total)) if total else 0
        label = i.get("name") or "Video"
        li = xbmcgui.ListItem(label=viewing_label(label,(False,min(99,pct))) if total else label, label2="Pokračovat · %d %%" % pct)
        set_info(li, {"title": label, "plot": "Rozkoukáno: %d %%\nPozice: %s / %s" % (pct, fmt_duration(pos), fmt_duration(total)), "mediatype": "video"})
        li.setProperty("IsPlayable", "true")
        src = i.get("src", "")
        menu = [
            ("Přehrát od začátku", "PlayMedia(%s)" % url_for(**_replay_params(i, restart="1"))),
            ("Odebrat z rozkoukaných", "RunPlugin(%s)" % url_for(action="mark_watched", src=src)),
        ]
        if i.get("q"):
            alternative = dict(_replay_params(i), action="search", q=i["q"])
            alternative.pop("src", None)
            alternative.pop("refresh_fs", None)
            menu.append(("Vyhledat jiný zdroj", "Container.Update(%s)" % url_for(**alternative)))
        viewing_menu(li, i, existing=menu)
        xbmcplugin.addDirectoryItem(HANDLE, url_for(**_replay_params(i, resume="1")), li, False)
    xbmcplugin.setContent(HANDLE, "songs" if section == "music" else "videos")


def load_watched():
    try:
        return profile_rows.read(_watch_path())
    except (OSError,ValueError,RecursionError) as exc:
        xbmc.log("HK watched: " + type(exc).__name__, xbmc.LOGWARNING)
        return []


def add_watched(section, name, src, q, tmdb_id="", episode_meta=None):
    entry = {"section": section, "name": name, "src": src, "q": q,
             "tmdb_id": tmdb_id, "t": time.time()}
    entry.update(episode_meta or {})
    try:
        profile_rows.edit(_watch_path(),lambda rows:[entry]+[i for i in rows if i.get("src") != src],150)
    except Exception as exc:
        xbmc.log("Hlemist.kino historie přehrávání: %s" % safe_error(exc), xbmc.LOGWARNING)


def _video_mime_type(url):
    """Return a useful MIME type from a direct media URL, ignoring Kodi header suffixes."""
    import urllib.parse
    path = urllib.parse.urlparse((url or "").split("|", 1)[0]).path.lower()
    ext = os.path.splitext(path)[1]
    return {
        ".mkv": "video/x-matroska",
        ".mp4": "video/mp4",
        ".m4v": "video/mp4",
        ".avi": "video/x-msvideo",
        ".mov": "video/quicktime",
        ".webm": "video/webm",
        ".ts": "video/mp2t",
        ".m2ts": "video/mp2t",
        ".mpg": "video/mpeg",
        ".mpeg": "video/mpeg",
        ".wmv": "video/x-ms-wmv",
        ".flv": "video/x-flv",
    }.get(ext, "video/*")


def _offer_subtitles_for_film(title, params):
    """Only prompt for films with evidence of non-Czech audio.

    Unknown language is deliberately not treated as foreign; Kodi's subtitle
    controls remain available for manual selection.
    """
    if params.get("section") != "movies":
        return False
    stable_url = (params.get("src") or "").split("|", 1)[0]
    known = load_probe_cache().get(_probe_cache_key(stable_url))
    if known:
        codes = _track_codes(known.get("audio"))
        if codes & {"CZ", "CS", "CZE", "CES", "CZECH", "SK", "SLK", "SLO", "SLOVAK"}:
            return False
        if codes and codes != {"?"}:
            return True
    filename = (title or "") + " " + urllib.parse.unquote(stable_url.rsplit("/", 1)[-1])
    if re.search(r"(?i)(?:^|[. _\-\[\(])(CZ|CZE|CZECH|CS|SK|SVK|SLOVAK|CZSK|DUAL)(?=$|[. _\-\]\)])", filename):
        return False
    return bool(re.search(r"(?i)(?:^|[. _\-\[\(])(EN|ENG|ENGLISH|ORIGINAL|JPN|JAPANESE|GER|DEU|FRE|FRA|FR|ESP|SPA|ITA|KOR)(?=$|[. _\-\]\)])", filename))


def _prepare_external_subtitle(title, params):
    """Offer Czech/Slovak OpenSubtitles results and return a local SRT path."""
    try:
        import xbmcaddon
        addon = xbmcaddon.Addon("plugin.video.hlemistkino")
        if addon.getSetting("offer_external_subtitles") == "false" or not _offer_subtitles_for_film(title, params):
            return ""
        # Do not interrupt the user with an external-subtitle prompt when a
        # previously probed file is already known to contain CZ/SK subtitles.
        stable_url = (params.get("src") or "").split("|", 1)[0]
        known = load_probe_cache().get(_probe_cache_key(stable_url))
        if known and any(code in str(known.get("subs", "")).upper() for code in ("CZ", "SK")):
            return ""
        from resources.lib import subtitles, titulky
        dialog = xbmcgui.Dialog()
        choices = ["OpenSubtitles", "Titulky.com – vyhledat odkaz", "Načíst vlastní SRT"]
        choice = dialog.select("Zdroj externích titulků", choices)
        if choice < 0:
            return ""
        if choice == 2:
            path = dialog.browseSingle(1, "Vyber soubor SRT", "files", ".srt")
            return titulky.import_srt(path) if path else ""
        if choice == 1:
            query = params.get("show_name") or title
            if params.get("season") and params.get("episode"):
                query += " S%02dE%02d" % (int(params["season"]), int(params["episode"]))
            rows = titulky.search(query)
            if not rows:
                dialog.ok("Titulky.com", "Žádné výsledky nebo služba není dostupná.")
                return ""
            selected = dialog.select("Titulky.com", ["[%s] %s" % (r[0], r[1]) for r in rows])
            if selected >= 0:
                dialog.ok("Titulky.com", rows[selected][2] + "\nStáhni SRT přes web a při dalším spuštění vyber Načíst vlastní SRT.")
            return ""
        if not addon.getSetting("opensubtitles_api_key").strip():
            dialog.ok("OpenSubtitles", "Zadej API klíč v nastavení.")
            return ""
        season = int(params.get("season", 0) or 0)
        episode = int(params.get("episode", 0) or 0)
        tmdb_id = params.get("show_tmdb_id") or params.get("tmdb_id") or ""
        kind = "tv" if params.get("show_tmdb_id") or season > 0 else "movie"
        imdb_id = get_imdb_id(kind, tmdb_id, tmdb_key()) if tmdb_id else ""
        subtitle_query = (params.get("show_name") or params.get("name") or title) if kind == "tv" else title
        rows = subtitles.search(
            subtitle_query, language="cs,sk", imdb_id=imdb_id,
            season=season if season > 0 else None,
            episode=episode if episode > 0 else None, limit=30)
        rows = subtitles.rank_results(rows, params.get("name") or title)
        if not rows:
            xbmcgui.Dialog().notification(
                "Hlemist.kino", "Žádné české ani slovenské titulky nebyly nalezeny.",
                xbmcgui.NOTIFICATION_INFO)
            return ""
        labels = ["Bez externích titulků"]
        for row in rows:
            lang = (row.get("language") or "").upper()
            release = row.get("release") or row.get("file_name") or "Titulky"
            downloads = row.get("downloads") or 0
            labels.append("[%s] %s (%s)%s%s" % (lang, release, downloads, " | %s fps" % row["fps"] if row.get("fps") else "", " | SDH" if row.get("hearing_impaired") else ""))
        selected = xbmcgui.Dialog().select("Vyber titulky", labels)
        if selected <= 0:
            return ""
        path = subtitles.download(rows[selected - 1].get("file_id"))
        xbmcgui.Dialog().notification(
            "Hlemist.kino", "Externí titulky jsou připravené.",
            xbmcgui.NOTIFICATION_INFO)
        return path
    except Exception as exc:
        xbmc.log("Hlemist.kino externí titulky: %s" % type(exc).__name__, xbmc.LOGWARNING)
        xbmcgui.Dialog().ok("Hlemist.kino", "Externí titulky se nepodařilo načíst. Zkontroluj nastavení a dostupnost služby.")
        return ""


def _prepared_subtitle_path(filename):
    """Only allow previously imported SRT files inside the add-on data root."""
    if not re.fullmatch(r"(?:manual_[0-9a-f]{20}|external_[A-Za-z0-9_.-]+)\.srt", filename or ""):
        return ""
    root = os.path.realpath(_profile_root())
    path = os.path.realpath(os.path.join(root, filename))
    return path if os.path.dirname(path) == root and os.path.isfile(path) else ""


def prepare_subtitle_play(params):
    # This route is launched explicitly from the result's context menu, not
    # from setResolvedUrl. Cancellation never touches the progress record.
    path = _prepare_external_subtitle(params.get("name", ""), params)
    if not path:
        return
    filename = os.path.basename(path)
    if not _prepared_subtitle_path(filename) or profiles.active(_profile_root()) != ACTIVE_PROFILE:
        return
    query = dict(params, action="play", subtitle_file=filename)
    query.pop("_viewer", None)
    xbmc.executebuiltin("PlayMedia(%s)" % url_for(**query))


def _refresh_fastshare_history_url(name, strict=False, query=""):
    """Refresh using the original filename and catalogue query, never guess a file."""
    import unicodedata
    username = ADDON.getSetting("fastshare_user")
    password = ADDON.getSetting("fastshare_pass")
    if not username or not password:
        raise RuntimeError("Pro opětovné přehrání z FastShare doplň přihlašovací údaje v Nastavení.")
    def norm(value):
        value = unicodedata.normalize("NFKC", str(value or "")).casefold()
        return re.sub(r"[ ._-]+", " ", value).strip()
    target = norm(name)
    stem = re.sub(r"\.(mkv|mp4|avi|mov|wmv|ts|m2ts)$", "", name or "", flags=re.I)
    terms = list(dict.fromkeys(t.strip() for t in (name, query, stem, re.sub(r"[._]+", " ", stem)) if t and t.strip()))
    for term in terms:
        results = fastshare_search(term, username, password)
        exact = {r["url"] for r in results if target and norm(r.get("name")) == target and r.get("url")}
        if len(exact) == 1:
            return next(iter(exact))
        if len(exact) > 1:
            raise RuntimeError("FastShare našel více souborů se stejným názvem. Vyber soubor znovu ručně.")
    raise RuntimeError("FastShare nevrátil jednoznačný odkaz ani podle původního dotazu. Pozice zůstala uložena.")


def _log_provider_failure(provider, exc):
    """Log the failure category without leaking tokens, URLs or credentials."""
    category = type(exc).__name__
    xbmc.log("Hlemist.kino provider [%s]: %s" % (provider, category), xbmc.LOGWARNING)


def play_item(params, child=False):
    # A long-running request or an obsolete Kodi directory must not act in a different profile.
    try:
        state = profiles.load(_profile_root())
        if state["active"] != ACTIVE_PROFILE or profiles.is_child(state, ACTIVE_PROFILE) != child:
            raise ValueError("Profile changed")
    except (OSError, ValueError):
        xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
        return
    orig = params.get("src", "")
    src = orig
    if params.get("refresh_fs") == "1":
        try:
            src = _refresh_fastshare_history_url(params.get("name", ""), strict=params.get("recovery") == "1", query=params.get("q", ""))
        except Exception as exc:
            _log_provider_failure("FastShare", exc)
            xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
            # Keep the resume record intact. An expired or missing FastShare
            # link should offer a manual source selection, not lose progress.
            dialog = xbmcgui.Dialog()
            if dialog.yesno(
                "FastShare – obnovení odkazu",
                (safe_error(exc) if isinstance(exc, FastShareLoginError) else "Odkaz se nepodařilo obnovit.") + " Vyhledat dostupné zdroje znovu? Uložená pozice zůstane zachována.",
                nolabel="Zavřít", yeslabel="Vyhledat"):
                search_query = params.get("q") or params.get("name") or ""
                if search_query.strip():
                    search_params = dict(action="search", q=search_query,
                                         section=params.get("section") or "movies",
                                         name=params.get("name") or search_query)
                    search_params.update(_episode_identity(params))
                    if params.get("tmdb_id") and search_params["section"] == "movies":
                        search_params["tmdb_id"] = params["tmdb_id"]
                    xbmc.executebuiltin("ActivateWindow(Videos,%s,return)" % url_for(**search_params))
            return
    if not src:
        xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
        return
    if "fastshare.cz/free/" in src:
        xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
        xbmcgui.Dialog().ok("Hlemist.kino", "Tento výsledek nemá přímý odkaz ke stažení (FastShare ho dává jen přihlášeným s kreditem).")
        return
    try:
        if src.startswith("webshare://"):
            src = _webshare_link(src.split("://", 1)[1])
        elif src.startswith("hellspy://"):
            src = hellspy_resolve(src)
        else:
            src = _with_fastshare_cookie(src)
        if not isinstance(src, str) or not src.strip():
            raise ValueError("Empty provider response")
    except Exception as exc:
        xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
        # Do not discard the saved resume position when a provider fails.
        provider = "WebShare" if orig.startswith("webshare://") else ("HellSpy" if orig.startswith("hellspy://") else "Zdroj")
        detail = "Přehrávací odkaz není dostupný."
        if isinstance(exc, FastShareLoginError):
            provider, detail = "FastShare", safe_error(exc)
        _log_provider_failure(provider, exc)
        if child:
            xbmcgui.Dialog().ok("Dětské kino", "Schválený soubor není dostupný. Požádej rodiče o kontrolu.")
            return
        dialog = xbmcgui.Dialog()
        if dialog.yesno(
                "%s – přehrávání není dostupné" % provider,
                detail + " Vyhledat jiný zdroj? Uložená pozice zůstane zachována.",
                nolabel="Zavřít", yeslabel="Vyhledat"):
            search_query = params.get("q") or params.get("name") or ""
            if search_query.strip():
                search_params = dict(action="search", q=search_query,
                                     section=params.get("section") or "movies",
                                     name=params.get("name") or search_query)
                search_params.update(_episode_identity(params))
                if params.get("tmdb_id") and search_params["section"] == "movies":
                    search_params["tmdb_id"] = params["tmdb_id"]
                xbmc.executebuiltin("ActivateWindow(Videos,%s,return)" % url_for(**search_params))
        return
    try:
        if profiles.active(_profile_root()) != ACTIVE_PROFILE:
            raise ValueError("Profile changed")
        if child:
            # Recheck the approval after provider resolution; no search or replacement fallback.
            approved = profiles.approved_play(_profile_root(), ACTIVE_PROFILE, params["_approval_id"])
            if approved["src"] != orig:
                raise ValueError("Approval changed")
    except (OSError, ValueError, KeyError):
        xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
        return
    title = params.get("name", "")
    stable_src = orig.split("|", 1)[0]
    progress = load_progress()
    previous = playback.find_progress(progress, params, stable_src, same_source_only=child)
    section = params.get("section") or previous.get("section") or "other"
    identity = {} if child else _episode_identity(previous)
    if not child:
        identity.update(_episode_identity(params))
    params = dict(params, **identity)
    tmdb_id = params.get("tmdb_id") or (previous.get("tmdb_id") if section != "series" else "") or ""
    if tmdb_id:
        params["tmdb_id"] = tmdb_id
    resume = params.get("restart") != "1" and (
        params.get("resume") == "1" or (not child and _safe_history_seconds(previous.get("position", 0)) > 5))
    resume_position = _safe_history_seconds(previous.get("position", 0)) if resume else 0
    add_watched(section, title, stable_src, params.get("q", ""), tmdb_id, identity)
    entry = {
        "section": section, "name": title, "src": stable_src,
        "play_key": playback.media_key(src), "q": params.get("q", ""),
        "tmdb_id": tmdb_id, "position": resume_position,
        "total": _safe_history_seconds(previous.get("total", 0)) if resume else 0, "updated": time.time()
    }
    entry.update(identity)
    def start_playback(rows):
        latest = playback.find_progress(rows, params, stable_src, same_source_only=child)
        if latest != previous:
            return None
        return [entry] + [i for i in rows if not playback.same_progress_item(i, entry, same_source_only=child)]
    try:
        saved = profile_rows.edit(_progress_path(), start_playback, 150)
    except (OSError, ValueError, RecursionError):
        saved = False
    if not saved:
        xbmcgui.Dialog().notification("Hlemist.kino", "Pozici nelze bezpečně uložit. Zkontroluj rozkoukané položky.", xbmcgui.NOTIFICATION_WARNING, 5000)

    # Give Kodi a proper video ListItem instead of a bare path. Kodi's native
    # player then exposes the audio-track and subtitle menus for tracks present
    # in the media stream; the add-on does not try to replace Kodi's player.
    play_li = xbmcgui.ListItem(label=title or src, path=src)
    # Pass the container type to Kodi. This helps the native player identify
    # direct provider streams while keeping audio/subtitle track selection in Kodi.
    try:
        if resume and resume_position > 5:
            play_li.setProperty("StartOffset", str(resume_position))
            play_li.setProperty("ResumeTime", str(resume_position))
            play_li.setProperty("TotalTime", str(entry["total"]))
        play_li.setMimeType(_video_mime_type(src))
    except Exception as exc:
        xbmc.log("Hlemist.kino: nelze nastavit MIME typ: %s" % safe_error(exc), xbmc.LOGDEBUG)
    try:
        external_subtitle = None if child else _prepared_subtitle_path(params.get("subtitle_file", ""))
        if external_subtitle:
            play_li.setSubtitles([external_subtitle])
    except Exception as exc:
        xbmc.log("Hlemist.kino: nelze připojit externí titulky: %s" % safe_error(exc), xbmc.LOGWARNING)
    try:
        play_li.setInfo("video", {
            "title": title or "Video",
            "mediatype": "video",
            "plot": "Přehráváno přes Hlemist.kino",
        })
    except Exception as exc:
        xbmc.log("Hlemist.kino: nelze nastavit informace přehrávání: %s" % safe_error(exc), xbmc.LOGDEBUG)
    try:
        play_li.setProperty("IsPlayable", "true")
        play_li.setContentLookup(False)
    except Exception:
        pass
    try:
        if profiles.active(_profile_root()) != ACTIVE_PROFILE:
            raise ValueError("Profile changed")
    except (OSError, ValueError):
        xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
        return
    playback.arm_language_selection(src, entry, ACTIVE_PROFILE)
    xbmcplugin.setResolvedUrl(HANDLE, True, play_li)


def show_watched(section, completed=False):
    progress = load_progress()
    items = [i for i in (load_completed() if completed else load_watched()) if i.get("section") == section or (section == "all" and i.get("section") in ("movies", "series"))]
    if not items:
        xbmcgui.Dialog().notification("Hlemist.kino", "Historie přehrávání je zatím prázdná.", xbmcgui.NOTIFICATION_INFO)
    for i in items:
        when = time.strftime("%d.%m.%Y %H:%M", time.localtime(i.get("t", 0)))
        if i.get("manual"):
            when = "Ručně označeno · " + when
        li = xbmcgui.ListItem(label=_marked(i.get("name") or i.get("src") or "Titul", i), label2=when)
        set_info(li, {"title": i.get("name", ""), "plot": when if i.get("manual") else "Přehráno: %s" % when})
        li.setProperty("IsPlayable", "true")
        menu = []
        if i.get("q"):
            again = dict(action="search", q=i["q"], section=i.get("section",section), name=i.get("name",""))
            again.update(_episode_identity(i))
            if again["section"] == "movies" and i.get("tmdb_id"):
                again["tmdb_id"] = i["tmdb_id"]
            menu.extend([("Hledat znovu", "Container.Update(%s)" % url_for(**again))])
        rating_title = rating_offer.title_query(i) if completed and i.get("section", section) == "movies" else ""
        if rating_title and ADDON.getSetting("show_csfd") != "false":
            menu.extend([("Ohodnotit na ČSFD (QR)", "RunPlugin(%s)" %
                                    url_for(action="csfd_qr", name=rating_title))])
        progress_item = next((p for p in progress
                              if playback.same_progress_item(p,i)
                              and _safe_history_seconds(p.get("position", 0)) > 5), None)
        replay_item = dict(i)
        if progress_item:
            replay_item.update(progress_item)
            li.setLabel2("Pokračovat · %s" % fmt_duration(_safe_history_seconds(progress_item.get("position", 0))))
            menu.extend([("Přehrát od začátku", "PlayMedia(%s)" % url_for(
                **_replay_params(replay_item, restart="1")))])

        viewing_menu(li, i, existing=menu)
        if not replay_item.get("src"):
            li.setProperty("IsPlayable", "false")
            route = dict(action="search", section=i.get("section",section), q=i.get("q") or i.get("name",""),
                         name=i.get("name",""))
            if route["section"] == "series":
                route.update(_episode_identity(i))
            elif i.get("tmdb_id"):
                route.update(tmdb_id=i["tmdb_id"], strict="1", title=i.get("name",""),
                             year=i.get("year",""), original_title=i.get("original_title",""))
            xbmcplugin.addDirectoryItem(HANDLE, url_for(**route), li, True)
        else:
            replay_params = _replay_params(replay_item, **({"resume": "1"} if progress_item else {}))
            xbmcplugin.addDirectoryItem(HANDLE, url_for(**replay_params), li, False)
    xbmcplugin.setContent(HANDLE, "songs" if section == "music" else "videos")


def show_fastshare_top():
    """Display FastShare's official top/currently-downloading listing."""
    if ADDON.getSetting("fastshare_enabled") == "false":
        xbmcgui.Dialog().ok("Právě se stahuje", "FastShare je v Nastavení zdrojů vypnutý. Pro zobrazení této nabídky ho nejprve zapni.")
        return False
    try:
        items = fastshare_top(ADDON.getSetting("fastshare_user"), ADDON.getSetting("fastshare_pass"))
    except Exception as exc:
        xbmcgui.Dialog().ok("Právě se stahuje", "Seznam FastShare se nepodařilo načíst.\\n\\n%s" % safe_error(exc))
        return False
    if not items:
        xbmcgui.Dialog().notification("FastShare", "Seznam je momentálně prázdný.", xbmcgui.NOTIFICATION_INFO, 4000)
        return True
    xbmcplugin.setPluginCategory(HANDLE, "Právě se stahuje – FastShare")
    xbmcplugin.setContent(HANDLE, "videos")
    for item in items:
        size_text = fmt_size(item.get("size"))
        label = "[F] " + item["name"] + (("  ·  " + size_text) if size_text else "")
        rank = ("Pořadí: #%s" % item["position"]) if item.get("position") else ""
        duration = fmt_duration(item.get("duration"))
        details = [x for x in (rank, duration, item.get("uploaded_date", "")) if x]
        li = xbmcgui.ListItem(label=_marked(label,item), label2=" · ".join(details))
        plot = ["Zdroj: FastShare"]
        if rank:
            plot.append(rank)
        if size_text:
            plot.append("Velikost: " + size_text)
        if duration:
            plot.append("Délka: " + duration)
        bitrate = estimated_bitrate(item.get("size"), item.get("duration"))
        if bitrate:
            plot.append("Celkový datový tok (odhad): " + bitrate)
        if item.get("resolution") and item["resolution"] != "x px":
            plot.append("Rozlišení: " + item["resolution"])
        if item.get("uploaded_date"):
            plot.append("Nahráno: " + item["uploaded_date"])
        set_info(li, {"title": item["name"], "plot": "\\n".join(plot), "mediatype": "video"})
        if item.get("thumbnail"):
            li.setArt({"thumb": item["thumbnail"], "icon": item["thumbnail"], "poster": item["thumbnail"]})
        li.setProperty("IsPlayable", "true")
        xbmcplugin.addDirectoryItem(
            HANDLE,
            url_for(action="play", src=item["url"], name=item["name"], section="other"),
            li, False
        )
    xbmcplugin.addSortMethod(HANDLE, xbmcplugin.SORT_METHOD_NONE)
    return True


def show_csfd_qr(params):
    name, url = params.get("name", ""), params.get("csfd_url", "")
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in ("www.csfd.cz", "csfd.cz") or not re.fullmatch(r"/film/\d+(?:-[^/]+)?/", parsed.path):
        url = rating_offer.search_url(name)
    try:
        d = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))
        if not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        path = qr_mod.write_png(url, os.path.join(profiles.directory(d, ACTIVE_PROFILE), "csfd_qr.png"))
    except Exception as exc:
        xbmcgui.Dialog().ok("Hlemist.kino", "QR kód se nepodařilo vytvořit: %s" % safe_error(exc))
        return
    xbmcgui.Dialog().notification("ČSFD", "QR kód: %s" % name[:40], xbmcgui.NOTIFICATION_INFO, 3000)
    xbmc.executebuiltin("ShowPicture(%s)" % path)


def load_history():
    try:
        return profile_rows.read(_hist_path())
    except (OSError,ValueError,RecursionError) as exc:
        xbmc.log("HK history: " + type(exc).__name__, xbmc.LOGWARNING)
        return []


def add_history(q, section, name, episode_meta=None):
    record = {"q": q, "section": section, "name": name}
    if section == "series" and isinstance(episode_meta,dict):
        record.update(_episode_identity(dict(episode_meta,section=section)))
    try:
        profile_rows.edit(_hist_path(), lambda rows:[record]+[i for i in rows if i.get("q") != q or i.get("section") != section],40)
    except Exception as exc:
        xbmc.log("Hlemist.kino historie: %s" % safe_error(exc), xbmc.LOGWARNING)


def load_completed():
    try:
        return profile_rows.read(_personal_path("completed.json"))
    except (OSError,ValueError,RecursionError) as exc:
        xbmc.log("HK completed: " + type(exc).__name__, xbmc.LOGWARNING)
        return []


def viewing_key(section, tmdb_id, season=None, episode=None):
    if not tmdb_id or str(tmdb_id) == "0":
        return None
    if section == "movies":
        return (section, str(tmdb_id))
    if section == "series" and season is not None and episode is not None:
        try:
            return (section, str(tmdb_id), int(season), int(episode))
        except (ValueError, TypeError):
            pass
    return None


def viewing_index(completed, progress):
    result = {}
    for records, done in ((completed, True), (progress, False)):
        for item in records:
            if not isinstance(item, dict):
                continue
            section = item.get("section")
            ident = item.get("show_tmdb_id") or item.get("tmdb_id") if section == "series" else item.get("tmdb_id")
            key = viewing_key(section, ident, item.get("season"), item.get("episode"))
            if key is None:
                continue
            if done:
                result[key] = (True, 100)
                continue
            try:
                pos, total = float(item.get("position", 0)), float(item.get("total", 0))
                if pos <= 5 or total <= 0:
                    continue
                pct = max(0, min(99, int(100 * pos / total)))
            except (ValueError, TypeError, OverflowError):
                continue
            if key not in result or (not result[key][0] and pct > result[key][1]):
                result[key] = (False, pct)
    return result


def viewing_label(label, state):
    if not state:
        return label
    return label + ("  [COLOR yellow]✓ Zhlédnuto[/COLOR]" if state[0] else "  ▶ Rozkoukáno %d %%" % state[1])


def search_menu(section):
    add_folder("Nové vyhledávání", action="search_prompt", section=section)
    if section in ("movies", "series"):
        add_folder("Pokročilý filtr katalogu", action="filter_prompt", section=section)
    show_history(section)
    add_folder("Vymazat historii hledání", action="clear_search_history", section=section)


def show_history(section):
    for i in load_history():
        if i.get("section") == section or (section == "all" and i.get("section") in ("movies", "series")):
            action = "movie_search" if i["section"] == "movies" else "search"
            route = dict(action=action,q=i["q"],section=i["section"],hist="1",name=i.get("name",""))
            if i["section"] == "series":
                route.update(_episode_identity(i))
            add_folder(i.get("name") or i["q"], **route)


def _advanced_preset(scope, section):
    if scope in ("catalog", "files") and section in ("movies", "series"):
        return _personal_path("filter-%s-%s.json" % (scope, section))
    return None


def filter_prompt(section, params=None):
    from resources.lib import advanced_filter as af
    if section not in ("movies", "series"):
        return
    params = params or {}
    fields = af.catalog_fields(SECTIONS[section]["genres"])
    result = af.edit(xbmcgui.Dialog(), fields, params, "Pokročilý filtr · " + SECTIONS[section]["label"],
                     _advanced_preset("catalog", section))
    if result is None:
        return
    target = url_for(action="catalog_notice", section=section, period="filter", **result)
    xbmc.executebuiltin("Container.Update(%s%s)" % (target, ",replace" if params.get("from_filter")=="1" else ""))


def show_new_genres(section, news_filter=False):
    for genre in SECTIONS[section]["genres"]:
        if genre != "Kids":
            add_folder(genre, action="catalog_notice", section=section, period="month", genre=genre,
                       **({"news_filter": "1"} if news_filter else {}))


def _mylist_path():
    return _personal_path("mylist.json")


def load_mylist():
    try:
        return profile_rows.read(_mylist_path())
    except (OSError,ValueError,RecursionError) as exc:
        xbmc.log("HK mylist: " + type(exc).__name__, xbmc.LOGWARNING)
        return []


def _list_identity(item):
    section = item.get("section", "movies")
    ident = str(item.get("tmdb_id") or "")
    if section in ("movies", "series") and ident.isdigit() and int(ident) > 0:
        return (section, "tmdb", ident)
    return (section, "legacy", item.get("name", ""), item.get("year", ""))


def mylist_add(params):
    section, name = params.get("section", "movies"), params.get("name", "")
    entry = {"section": section, "name": name, "q": params.get("q", name),
             "poster": params.get("poster", ""), "plot": params.get("plot", "")[:300]}
    for field in ("tmdb_id", "year", "original_title"):
        if params.get(field):
            entry[field] = str(params[field])
    # Legacy rows without an ID are retained; never guess a remake identity.
    try:
        profile_rows.edit(_mylist_path(), lambda rows: [entry]+[
            i for i in rows if _list_identity(i) != _list_identity(entry)])
        xbmcgui.Dialog().notification("Hlemist.kino", "Přidáno do Mého seznamu: %s" % name[:40], xbmcgui.NOTIFICATION_INFO, 2500)
    except Exception as exc:
        xbmcgui.Dialog().ok("Hlemist.kino", "Seznam se nepodařilo uložit: %s" % safe_error(exc))


def mylist_remove(params):
    try:
        profile_rows.edit(_mylist_path(),lambda rows:[
            i for i in rows if _list_identity(i) != _list_identity(params)])
    except Exception as exc:
        xbmcgui.Dialog().ok("Hlemist.kino", "Seznam se nepodařilo uložit: %s" % safe_error(exc))
    xbmc.executebuiltin("Container.Refresh")


def show_mylist(section):
    items = [i for i in load_mylist() if i.get("section") == section or (section == "all" and i.get("section") in ("movies", "series"))]
    if not items:
        xbmcgui.Dialog().notification("Hlemist.kino", "Můj seznam je prázdný. Titul přidáte v katalogu přes kontextovou nabídku.", xbmcgui.NOTIFICATION_INFO, 5000)
    for i in items:
        name, kind = i.get("name", ""), i.get("section", "movies")
        year, ident = i.get("year", ""), i.get("tmdb_id", "")
        li = xbmcgui.ListItem(label=_marked(name + (" (%s)" % year if year else ""), i))
        set_info(li, {"title": name, "plot": i.get("plot", "")})
        if i.get("poster"):
            li.setArt({"poster": i["poster"], "thumb": i["poster"]})
        viewing_menu(li, i, add_list=False, existing=[("Odebrat z Mého seznamu", "RunPlugin(%s)" % url_for(
            action="mylist_remove", section=kind, name=name, year=year, tmdb_id=ident))])
        if kind == "series" and ident:
            route = dict(action="tv_seasons", tmdb_id=ident, name=name, search_name=i.get("original_title") or name, year=year)
        else:
            route = dict(action="search", q=i.get("q") or name, section=kind, hist="1", name=name)
            if kind == "movies" and ident:
                route.update(strict="1", title=name, original_title=i.get("original_title", ""), tmdb_id=ident,
                             year=year, poster=i.get("poster", ""), plot=i.get("plot", ""))
        xbmcplugin.addDirectoryItem(HANDLE, url_for(**route), li, True)
    xbmcplugin.setContent(HANDLE, {"movies": "movies", "series": "tvshows"}.get(section, "videos" if section == "all" else "albums"))


def check_sources():
    dlg = xbmcgui.Dialog()
    xbmcgui.Dialog().notification("Hlemist.kino", "Ověřuji zdroje…", xbmcgui.NOTIFICATION_INFO, 2000)
    settings = {k: ADDON.getSetting(k) for k in ("fastshare_enabled", "webshare_enabled", "hellspy_enabled", "fastshare_user", "fastshare_pass", "webshare_user", "webshare_pass", "omdb_api_key", "opensubtitles_api_key")}
    settings["tmdb_api_key"] = tmdb_key()
    try:
        report = checks_mod.format_report(checks_mod.run_checks(settings))
    except Exception as exc:
        dlg.ok("Hlemist.kino", "Ověření selhalo: %s" % type(exc).__name__)
        return
    for line in report.splitlines():
        xbmc.log("Hlemist.kino ověření: " + line, xbmc.LOGINFO if hasattr(xbmc, "LOGINFO") else 1)
    dlg.textviewer("Stav zdrojů – HK " + ADDON.getAddonInfo("version"), report)


def featured_menu():
    """Menu requested by the user, excluding TV guide and live TV."""
    add_folder("Seriály", action="section", section="series")
    add_folder("Vánoční filmy – české a slovenské", action="featured", mode="christmas_cz", section="movies")
    add_folder("Vánoční filmy – zahraniční", action="featured", mode="christmas_foreign", section="movies")
    add_folder("Top 10 týdne – filmy", action="featured", mode="weekly_movies", section="movies")
    add_folder("Top 10 týdne – seriály", action="featured", mode="weekly_series", section="series")
    add_folder("České a slovenské pohádky", action="featured", mode="fairy_cz", section="movies")
    add_folder("České filmy", action="featured", mode="cz_movies", section="movies")
    add_folder("Slovenské filmy", action="featured", mode="sk_movies", section="movies")
    add_folder("České seriály", action="featured", mode="cz_series", section="series")
    add_folder("Slovenské seriály", action="featured", mode="sk_series", section="series")
    add_folder("České a slovenské filmy (TMDb výběr)", action="featured", mode="best_cz_movies", section="movies")
    add_folder("České a slovenské seriály (TMDb výběr)", action="featured", mode="best_cz_series", section="series")
    add_folder("České divadlo", action="theatre")


def christmas_menu():
    add_folder("Všechny vánoční filmy", action="era_menu", mode="christmas_all", section="movies")
    add_folder("Vánoční filmy – české a slovenské", action="era_menu", mode="christmas_cz", section="movies")
    add_folder("Vánoční filmy – zahraniční", action="era_menu", mode="christmas_foreign", section="movies")


def _news_path(viewer):
    return os.path.join(profiles.directory(_profile_root(), viewer), "news-cache-v1.sqlite")


def _news_settings():
    return {k: ADDON.getSetting(k) for k in (
        "fastshare_enabled","webshare_enabled","hellspy_enabled","fastshare_user",
        "fastshare_pass","webshare_user","webshare_pass","webshare_token")}


def _movie_cache(params, settings, rows, errors, background=False, scan=False, viewer=None, started=None):
    try:
        from resources.lib.news_db import reconcile, identity, availability
        key = identity(params)
        if not key:
            return rows
        path = _news_path(viewer or (profiles.active(_profile_root()) if background else ACTIVE_PROFILE))
        if scan or params.get("discovery") == "1":
            availability(path,settings,params["section"],params,rows,errors,started)
        return reconcile(path,key,settings,rows,errors,started)
    except Exception as exc:
        xbmc.log("HK news cache unavailable: " + type(exc).__name__, xbmc.LOGWARNING)
        return rows


def available_news(section, refresh=False, news_filter=False):
    if news_filter:
        news_filter_header(section, "Nalezené zdroje za 24 hodin")
    if refresh:
        scan_language_news(section)
    add_folder("Prověřit další tituly", action="available_news", section=section, refresh="1",
               **({"news_filter": "1"} if news_filter else {}))
    try:
        from resources.lib.news_db import availability
        hits = availability(_news_path(ACTIVE_PROFILE),_news_settings(),section)
    except Exception:
        add_info("Přehled zdrojů nelze načíst", "Zkus otevřít celý katalog.")
    else:
        if not hits:
            add_info("Zatím žádný nález za 24 hodin", "Zkontroluj zapnuté zdroje a zvol Prověřit další tituly.")
        for hit in hits:
            p = hit["params"]
            groups = {}
            for source, stamp in hit["stamps"].items():
                when = time.strftime("%d.%m. %H:%M",time.localtime(stamp))
                groups.setdefault(when, []).append(source)
            details = [", ".join(names) + " · " + when for when, names in groups.items()]
            label = (p.get("name") or p["q"]) + " · " + " · ".join(details)
            add_folder(label,action="search",files="1",discovery="1",**p)
    add_folder("Celý katalog za poslední měsíc",action="catalog_notice",section=section,period="month",
               **({"news_filter": "1"} if news_filter else {}))


def recheck_news(section, cancelled):
    from resources.lib.news_db import availability
    root = _profile_root()
    viewer = profiles.active(root)
    # Providers may replace a token in their working settings. Keep the
    # original owner separate throughout both the SQL and JSON writes.
    initial = dict(_news_settings())
    settings = initial.copy()

    def stale():
        return cancelled() or profiles.active(root) != viewer or _news_settings() != initial

    hits = availability(_news_path(viewer), initial, section)
    due = sorted((h for h in hits if time.time()-h["stamp"] >= 6*3600),key=lambda h:h["stamp"])
    if not due:
        return
    # Rotate through stale hits even if the oldest provider remains offline.
    start = (int(time.time()//900)*2) % len(due)
    for hit in (due[start:]+due[:start])[:2]:
        if stale():
            return
        p = hit["params"]
        if section == "movies":
            opts = dict(strict_titles=[p.get("title") or p["q"],p.get("original_title") or p["q"]],
                        strict_year=p.get("year",""))
        else:
            opts = dict(series_titles=[p.get("show_name"),p.get("search_name")],
                        episode_title=p.get("episode_title",""),absolute_episode=p.get("absolute_episode",0),
                        region=p.get("region",""))
        started = time.time()
        rows, errors, _ = search_all(p["q"],settings,**opts)
        if stale():
            return
        _movie_cache(p,initial,rows,errors,True,True,viewer,started)
        if rows and not stale():
            remember_language_news(p,rows,(viewer,initial))


def _news_files(section, period="", lang=""):
    # Reuse the initial provider response instead of querying again on folder entry.
    return "1" if section == "movies" and (lang or period in ("week", "month", "genre")) else "0"


def news_filter_header(section, label):
    add_folder("Filtr: " + label, action="news_menu", section=section, filters="1")


def news_menu(section):
    """The seven original news categories are now the filter chooser."""
    add_folder("Nalezené zdroje za 24 hodin", action="available_news", section=section, news_filter="1")
    for label, lang in (("Novinky s českým dabingem", "cz_audio"), ("Novinky se slovenským dabingem", "sk_audio"), ("Novinky s českými titulky", "cz_sub")):
        add_folder(label, action="language_news", section=section, lang=lang, news_filter="1")
    add_folder("Poslední týden", action="catalog_notice", section=section, period="week", news_filter="1")
    add_folder("Poslední měsíc", action="catalog_notice", section=section, period="month", news_filter="1")
    add_folder("Novinky podle žánru", action="newgenres", section=section, news_filter="1")


def news_catalog(params):
    """Render the filter before the catalogue; preserve it on pagination."""
    section = params.get("section", "movies")
    period = params.get("period", "month")
    if section not in ("movies", "series") or period not in ("week", "month"):
        return False
    genre = params.get("genre", "")
    label = ("Poslední týden" if period == "week" else "Poslední měsíc")
    if genre:
        label += " · " + genre
    news_filter_header(section, label)
    query = dict(params, action="catalog_notice", section=section, period=period, news_filter="1")
    query.pop("filters", None)
    if show_catalog(query) is False:
        # Keep the filter usable even when the catalogue provider is unavailable.
        add_info("Novinky se nepodařilo načíst", "Zkus jiný filtr nebo později obnov seznam.")
    return True


def section_menu(section):
    if section not in ("movies", "series"):
        add_folder("Hledat hudbu", action="search_prompt", section="music")
        add_folder("Podle žánru a typu", action="genres", section="music")
        return
    movie = section == "movies"
    add_folder("Hledat film" if movie else "Hledat seriál", action="search_menu", section=section)
    add_folder("Podle sledování", action="explore", mode="personal", section=section)
    add_folder("Tematické seznamy", action="themes", section=section)
    add_folder("Pokračovat ve sledování", action="continue", section=section)
    add_folder("Můj seznam", action="mylist", section=section)
    add_folder("Novinky", action="news_menu", section=section)
    add_folder("Top 10 týdne", action="featured", mode="weekly_movies" if movie else "weekly_series", section=section)
    add_folder("Top 30 měsíce (odhad)", action="featured", mode="monthly_movies" if movie else "monthly_series", section=section)
    add_folder("Nejlépe hodnocené (TMDb / IMDb)", action="catalog_notice", section=section, period="best_rated")
    add_folder("České a slovenské filmy" if movie else "České a slovenské seriály", action="local_catalog", section=section)
    if movie:
        add_folder("České a slovenské pohádky", action="era_menu", mode="fairy_cz", section=section)
        add_folder("Vánoční filmy", action="christmas_menu")
    else:
        add_folder("Reality show", action="reality_menu", section="series")
    add_folder("A–Z · moje knihovna Kodi", action="az", section=section)
    add_folder("Podle žánru", action="genres", section=section)
    add_folder("Pokročilý filtr katalogu", action="filter_prompt", section=section)
    add_folder("Stažené filmy" if movie else "Stažené seriály", action="offline_list", kind=section)
    add_folder("Nedávno spuštěné", action="watched", section=section)
    add_folder("Nedávno hledané", action="history", section=section)
    add_folder("Zhlédnuté filmy" if movie else "Zhlédnuté seriály a epizody", action="completed", section=section)


def era_menu(mode, section="movies"):
    for label, era in (("Všechny", ""), ("2011 – současnost", "2011"),
                       ("2001 – 2010", "2001"), ("1981 – 2000", "1981"),
                       ("Do roku 1980", "1980")):
        add_folder(label, action="featured", mode=mode, section=section, era=era)


def local_catalog(section):
    if section == "movies":
        for label, mode in (("České a slovenské společně", "czsk_movies"), ("České filmy", "cz_movies"), ("Slovenské filmy", "sk_movies")):
            add_folder(label, action="era_menu", mode=mode, section=section)
        add_folder("České a slovenské filmy (TMDb výběr)", action="featured", mode="best_cz_movies", section=section)
        return
    for label, prefix in (("České", "cz"), ("Slovenské", "sk")):
        add_folder(label, action="featured", mode=prefix + "_" + section, section=section)
    add_folder("České a slovenské seriály (TMDb výběr)", action="featured", mode="best_cz_series", section=section)


def my_cinema():
    for label, action in (("Pokračovat ve sledování", "continue"), ("Můj seznam", "mylist"), ("Nedávno spuštěné", "watched"), ("Nedávno hledané", "history")):
        add_folder(label, action=action, section="all")


    add_folder("Zhlédnuté filmy", action="completed", section="movies")
    add_folder("Zhlédnuté seriály a epizody", action="completed", section="series")


def setup_path():
    return _shared_path("setup_state.json")


def setup_seen():
    try:
        with open(setup_path(), encoding="utf-8") as f:
            return json.load(f).get("seen") is True
    except (OSError, ValueError, AttributeError):
        return False


def setup_wizard():
    dlg = xbmcgui.Dialog()
    choice = dlg.select("Hlemist.kino – první kroky", [
        "Nastavit účty a jazyk", "Ověřit dostupnost služeb",
        "Rodinné profily – vybrat nebo přidat profil",
        "Jak používat doplněk", "Dokončit / přeskočit průvodce",
        "Značky intra a rychlý skok – nápověda"])
    if choice == 0:
        ADDON.openSettings()
    elif choice == 1:
        check_sources()
    elif choice == 2:
        if manage_profiles_dialog():
            return "profile_changed"
    elif choice == 3:
        show_help()
    elif choice == 4:
        try:
            atomic_json(setup_path(), {"seen": True})
        except OSError:
            dlg.ok("Hlemist.kino", "Nastavení průvodce se nepodařilo uložit.")
    elif choice == 5:
        show_help()
    return choice


def check_addon_update():
    from resources.lib.updates import check_version
    current = ADDON.getAddonInfo("version")
    try:
        latest, newer = check_version(current)
        message = "Nainstalováno: %s\nNejnovější verze v repozitáři Kodi: %s\n" % (current, latest)
        message += ("Nová verze je dostupná. Kodi ji nainstaluje podle nastavení aktualizací." if newer else "Novější balíček nebyl nalezen.")
    except Exception:
        message = "Kontrola aktualizací se nezdařila. Zkuste to později."
    xbmcgui.Dialog().ok("Hlemist.kino – aktualizace", message)


def show_help():
    path = os.path.join(os.path.dirname(__file__), "resources", "help_cs.txt")
    try:
        with open(path, encoding="utf-8") as f:
            message = f.read()
    except OSError:
        message = "Nápovědu se nepodařilo načíst."
    xbmcgui.Dialog().textviewer("Hlemist.kino – nápověda", message)


def show_support():
    from resources.lib.update_dialog import SUPPORT_URL as url
    path = os.path.join(os.path.dirname(__file__), "resources", "kofi.png")
    if xbmcgui.Dialog().yesno("Pozvi autora na kávu", "Podpora je dobrovolná. Všechny funkce zůstávají zdarma.\n" + url, yeslabel="Zobrazit QR kód", nolabel="Zavřít"):
        if os.path.isfile(path):
            xbmc.executebuiltin('ShowPicture("%s")' % path)
        else:
            xbmcgui.Dialog().ok("Ko-fi", url)


def show_version_lifetime():
    from resources.lib.version_lifetime import remaining_days, RELEASE_DATE, EXPIRY_DATE
    days = remaining_days()
    message = "Verze: %s\nVydání: %s\nKonec platnosti: %s\nZbývá: %d dní\n" % (ADDON.getAddonInfo("version"), RELEASE_DATE.strftime("%d.%m.%Y"), EXPIRY_DATE.strftime("%d.%m.%Y"), days)
    if days <= 30:
        message += "Doporučujeme aktualizaci.\n"
    message += "Zatím pouze informativní kontrola. Přehrávání není blokováno."
    if xbmcgui.Dialog().yesno("Platnost verze", message, yeslabel="Aktualizace", nolabel="Zavřít"):
        check_addon_update()


def diagnostics_menu():
    from resources.lib.version_lifetime import remaining_days
    lifetime = xbmcgui.ListItem(label="Platnost verze – zbývá %d dní" % remaining_days())
    menu_art.apply(lifetime, "", {"action": "version_lifetime"})
    xbmcplugin.addDirectoryItem(HANDLE, url_for(action="version_lifetime"), lifetime, False)
    add_folder("Nastavení doplňku", action="settings")
    add_folder("Rodinné profily", action="profiles")
    add_folder("Průvodce nastavením", action="setup_menu")
    help_item = xbmcgui.ListItem(label="Nápověda a řešení problémů")
    menu_art.apply(help_item, "", {"action": "show_help"})
    xbmcplugin.addDirectoryItem(HANDLE, url_for(action="show_help"), help_item, False)
    update_item = xbmcgui.ListItem(label="Zkontrolovat aktualizace")
    menu_art.apply(update_item, "", {"action": "check_addon_update"})
    xbmcplugin.addDirectoryItem(HANDLE, url_for(action="check_addon_update"), update_item, False)
    support = xbmcgui.ListItem(label="Pozvi autora na kávu (Ko-fi)")
    menu_art.apply(support, "", {"action": "show_support"})
    xbmcplugin.addDirectoryItem(HANDLE, url_for(action="show_support"), support, False)
    li = xbmcgui.ListItem(label="Ověřit zdroje a kredit")
    menu_art.apply(li, "", {"action": "check_sources"})
    xbmcplugin.addDirectoryItem(HANDLE, url_for(action="check_sources"), li, False)


def language_news_path(owner=None):
    root = _profile_root()
    viewer, settings = owner if owner is not None else (profiles.active(root), None)
    if not isinstance(viewer, str):
        return _shared_path("language_news.json")
    from resources.lib.news_db import scopes
    import hashlib
    folder = profiles.directory(root, viewer)
    scope = hashlib.sha256(json.dumps(list(scopes(_news_settings() if settings is None else settings))).encode()).hexdigest()
    return os.path.join(folder, "language-news-" + scope + ".json")


def load_language_news(path=None):
    # This legacy cache feeds Kodi URLs too. Validate every stored route rather
    # than letting a malformed value abort the entire listing.
    def valid(row):
        if not isinstance(row, dict):
            return False
        params = row.get("params")
        if (not isinstance(params, dict) or {"action", "label"}.intersection(params)
                or not isinstance(params.get("q"), str) or not params["q"].strip()
                or type(row.get("first")) not in (float, int)
                or not 0 < row["first"] <= time.time()+300):
            return False
        for key, value in params.items():
            if not isinstance(key, str) or type(value) not in (str, int, float, bool):
                return False
            try:
                key.encode("utf-8")
                str(value).encode("utf-8")
            except UnicodeError:
                return False
            if "\x00" in key or isinstance(value, str) and "\x00" in value:
                return False
        return True

    try:
        with open(path or language_news_path(), encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {}
        return {k:r for k,r in data.items() if valid(r)}
    except (OSError, ValueError, RecursionError):
        return {}


def remember_language_news(params, items, owner):
    from resources.lib.news_lock import locked
    viewer, initial = owner
    if viewer is None:
        viewer = ACTIVE_PROFILE

    def current():
        return profiles.active(_profile_root()) == viewer and _news_settings() == initial

    if not current():
        return
    path = language_news_path((viewer, initial))
    with locked(path + ".write.lock") as acquired:
        if acquired and current():
            _remember_language_news(params, items, path, current)


def _remember_language_news(params, items, path=None, current=None):
    # Only identified catalogue films or episodes; never arbitrary search results.
    section = params.get("section")
    if not ((section == "movies" and params.get("strict") == "1" and params.get("tmdb_id")) or
            (section == "series" and params.get("show_tmdb_id") and params.get("episode"))):
        return
    data = load_language_news(path) if path is not None else load_language_news()
    path = path or language_news_path()
    now = time.time()
    changed = False
    for item in items:
        if not is_playable(item):
            continue
        verified = item.get("verified") or {}
        tags = item.get("tags", [])
        for lang, code, track, tag in (("cz_audio", "CZ", "audio", "CZ dabing"), ("sk_audio", "SK", "audio", "SK dabing"), ("cz_sub", "CZ", "subs", "CZ tit.")):
            confirmed = code in _track_codes(verified.get(track))
            if not confirmed and (track in verified or tag not in tags):
                continue
            identity = (section, params.get("tmdb_id") if section == "movies" else params.get("show_tmdb_id"), params.get("season", ""), params.get("episode", ""), lang)
            key = ":".join(str(x or "") for x in identity)
            old = data.get(key, {})
            if old and (old.get("verified") or not confirmed):
                continue
            safe = {k: params[k] for k in ("section", "q", "title", "original_title", "name", "tmdb_id", "year", "strict", "show_tmdb_id", "show_name", "search_name", "show_year", "season", "episode", "episode_title", "region", "absolute_episode", "next_season", "next_episode", "next_q", "next_name", "poster", "plot") if k in params}
            # A malformed optional route must not abort an otherwise successful search.
            if (not isinstance(safe.get("q"), str) or not safe["q"].strip()
                    or any(type(v) not in (str, int, float, bool)
                           or isinstance(v, str) and "\x00" in v for v in safe.values())):
                continue
            try:
                for value in safe.values():
                    if isinstance(value, str):
                        value.encode("utf-8")
            except UnicodeError:
                continue
            data[key] = {"first": old.get("first", now), "verified": confirmed, "lang": lang, "params": safe}
            changed = True
    if changed and (current is None or current()):
        tmp = path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            if current is None or current():
                os.replace(tmp, path)
        except (OSError, ValueError, RecursionError):
            pass
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def load_language_scan_state(path=None):
    try:
        with open(path or language_news_path() + ".scan", encoding="utf-8") as f:
            state = json.load(f)
        if not isinstance(state, dict):
            return {}
        return {k:v for k,v in state.items() if
                (k in ("movies","series") and type(v) is int and 0 <= v < 2**31) or
                (state.get("scoped") == 1 and k.endswith(("_last","_success")) and type(v) in (float,int) and 0 <= v <= time.time()+300)}
    except (OSError, ValueError, RecursionError):
        return {}


def language_scan_due(section, now=None):
    now = time.time() if now is None else now
    last = load_language_scan_state().get(section + "_last", 0)
    return now - float(last or 0) >= 6 * 3600


def scan_language_news(section, background=False, cancelled=None):
    from resources.lib.news_lock import locked
    viewer = profiles.active(_profile_root()) if background else ACTIVE_PROFILE
    owner = (viewer, dict(_news_settings()))
    path = language_news_path(owner)

    def stale():
        return ((cancelled and cancelled()) or profiles.active(_profile_root()) != viewer
                or _news_settings() != owner[1])

    with locked(path + ".scan.lock") as acquired:
        if not acquired or stale():
            return 0, 0
        return _scan_language_news(section, background, stale, owner)


def _scan_language_news(section, background=False, cancelled=None, owner=None):
    """Bounded, cancellable catalogue scan; no downloads or playback."""
    settings = owner[1].copy() if owner else {k: ADDON.getSetting(k) for k in (
        "fastshare_enabled", "webshare_enabled", "hellspy_enabled",
        "fastshare_user", "fastshare_pass", "webshare_user", "webshare_pass", "webshare_token")}
    original_token = settings.get("webshare_token", "")
    enabled = sum(settings.get(k) == "true" for k in (
        "fastshare_enabled", "webshare_enabled", "hellspy_enabled"))
    path = (language_news_path(owner) if owner else language_news_path()) + ".scan"
    state = load_language_scan_state(path) if owner else load_language_scan_state()
    scan_viewer = owner[0] if owner else None
    cursor = int(state.get(section, 0))
    # Alternate recent releases and popular older titles; rotate through pages.
    period = "month" if cursor % 2 == 0 else "filter"
    page = 1 + (cursor // 2 // 4) % 10
    offset = (cursor // 2 % 4) * 5
    class SilentProgress:
        def iscanceled(self):
            return bool(cancelled and cancelled())
        def update(self, *args):
            pass
        def close(self):
            pass
    dialog = SilentProgress() if background else xbmcgui.DialogProgress()

    def stopped():
        return dialog.iscanceled() or (not background and cancelled and cancelled())
    if not background:
        dialog.create("Jazykové novinky", "Načítám kandidáty z TMDb…")
    errors = 0
    completed = 0
    try:
        if dialog.iscanceled():
            return 0, 0
        if not enabled:
            return 0, 0
        candidates, more = get_catalog(section, period, "", page, tmdb_key(), sort="popular")
        batch = candidates[offset:offset+5]
        # Backup rows lack TMDb identities. Retry the same batch after recovery.
        if getattr(candidates, "notice", "") or (not candidates and page == 1):
            return 0, 1
        for i, item in enumerate(batch):
            if stopped():
                return completed, errors
            name = item.get("name", "")
            original = item.get("original_name") or name
            year = item.get("year", "")
            ident = item.get("tmdb_id")
            if not name or not ident:
                continue
            dialog.update(int(100*i/max(1,len(batch))), name)
            try:
                started = time.time()
                if section == "movies":
                    params = dict(section=section, q=name + (" " + year if year else ""), name=name, title=name, original_title=original, tmdb_id=ident, year=year, strict="1", poster=item.get("poster", ""), plot=item.get("plot", ""))
                    rows, errs, _ = search_all(params["q"], settings, strict_titles=[name, original], strict_year=year)
                else:
                    show = get_tv_show(ident, tmdb_key())
                    ep = show.get("last_episode_to_air") or {}
                    season, episode = int(ep.get("season_number") or 0), int(ep.get("episode_number") or 0)
                    if not season or not episode:
                        continue
                    code = "S%02dE%02d" % (season, episode)
                    params = dict(section=section, q=original+" "+code, name=name+" "+code, show_tmdb_id=ident, show_name=name, search_name=original, show_year=year, season=season, episode=episode)
                    from resources.lib.providers import episode_offset
                    prior = episode_offset(show.get("seasons"),season)
                    countries = show.get("origin_country")
                    params.update(episode_title=ep.get("name") or "",
                                  absolute_episode=prior+episode if prior else 0,
                                  region=str(countries[0]).lower() if isinstance(countries,list) and len(countries)==1 else "")
                    rows, errs, _ = search_all(params["q"], settings, series_titles=[name,original],
                        episode_title=params["episode_title"], absolute_episode=params["absolute_episode"],
                        region=params["region"])
                if stopped():
                    return completed, errors
                if owner:
                    _movie_cache(params, owner[1], rows, errs, background, True, scan_viewer, started)
                errors += len(errs)
                if len(errs) >= enabled:
                    continue
                cache = load_probe_cache()
                for row in rows:
                    row["verified"] = cache.get(_probe_cache_key(row.get("url", ""))) or cache.get(row.get("name", ""))
                if stopped():
                    return completed, errors
                remember_language_news(params, rows, owner)
                completed += 1
            except Exception:
                errors += 1
        if not stopped():
            if completed or not errors:
                # At least one successful query (including an empty response)
                # advances the rotation even if another provider failed.
                state[section] = cursor + 1
                state[section + "_last"] = time.time()
                if completed:
                    state[section + "_success"] = state[section + "_last"]
            else:
                # Retry failed batches, but avoid repeated requests on every menu entry.
                state[section + "_last"] = time.time() - 5 * 3600
            state["scoped"] = 1
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(state, f)
            os.replace(path + ".tmp", path)
    except Exception:
        errors += 1
    finally:
        dialog.close()
        token = settings.get("webshare_token", "")
        if token and token != original_token and not (cancelled and cancelled()) and original_token == ADDON.getSetting("webshare_token"):
            ADDON.setSetting("webshare_token", token)
    return completed, errors


def show_language_news(section, lang, refresh=False, news_filter=False):
    if news_filter:
        label = {"cz_audio": "Český dabing", "sk_audio": "Slovenský dabing", "cz_sub": "České titulky"}.get(lang, "Jazyk")
        news_filter_header(section, label)
    add_folder("Aktualizovat jazykové novinky (další dávka)", action="language_news", section=section, lang=lang, refresh="1",
               **({"news_filter": "1"} if news_filter else {}))
    enabled = [src for src in ("fastshare","webshare","hellspy") if ADDON.getSetting(src+"_enabled") == "true"]
    if not enabled:
        add_info("Všechny zdroje jsou vypnuté", "Zapni alespoň jeden zdroj v nastavení.")
        add_folder("Nastavení zdrojů", action="settings")
        add_folder("⌂ Návrat do menu", action="home")
        return
    if "webshare" in enabled and not (ADDON.getSetting("webshare_token") or
            (ADDON.getSetting("webshare_user") and ADDON.getSetting("webshare_pass"))):
        add_folder("Webshare · doplnit přihlášení", action="settings")
    if refresh or language_scan_due(section):
        count, errors = scan_language_news(section)
        add_info("Prověřeno: %d titulů; chyby zdrojů: %d" % (count, errors), "Výběrové hledání, nikoli úplný seznam nových dabingů.")
    last = load_language_scan_state().get(section + "_success", 0)
    add_info("Poslední úspěšná aktualizace: " + (time.strftime("%d.%m.%Y %H:%M", time.localtime(last)) if last else "dosud neproběhla"), "Datum místního vyhledávání.")
    rows = [r for r in load_language_news().values() if r.get("lang") == lang and r.get("params", {}).get("section") == section and r.get("first", 0) >= time.time() - 30 * 86400]
    if not rows:
        add_info("Zatím žádné potvrzené jazykové novinky", "Doplněk kontroluje postupně jen část titulů a služeb. Prázdný seznam neznamená, že dabing neexistuje. Můžete zkusit další dávku, procházet všechny nové tituly nebo hledat konkrétní film či seriál.")
    # Offer actual recent catalogue independently of the local audio discovery cache;
    # never claim a candidate is dubbed before an audio track is confirmed.
    add_folder("Procházet novinky (dabing neověřen)", action="catalog_notice", section=section, period="month", page="1",
               **({"news_filter": "1"} if news_filter else {}))
    add_folder("⌂ Návrat do menu", action="home")
    for row in sorted(rows, key=lambda r: r["first"], reverse=True):
        params = dict(row["params"])
        label = params.get("q") or params.get("name") or params.get("title") or "Video"
        params["news_lang"] = lang
        params["files"] = _news_files(section, lang=lang)
        add_folder(label + (" [ověřeno]" if row.get("verified") else " [dle názvu]"), action="search", **params)


def show_genres(section):
    if section in ("movies", "series"):
        add_folder("Anime", action="catalog_notice", section=section, period="anime")
    for genre in SECTIONS[section]["genres"]:
        add_folder(genre, action="catalog_notice", section=section, period="genre", genre=genre)


_QRANK = {"4K": 4, "1080p": 3, "720p": 2, "SD": 1}
_FILTER_LANG = {"czsk": "CZ nebo SK (zvuk či titulky)", "dub": "Dabing CZ/SK", "sub": "Titulky CZ/SK"}

def _filename_year(name):
    """Return an unambiguous 19xx/20xx year found in a release filename."""
    years = re.findall(r"(?<!\d)(?:19|20)\d{2}(?!\d)", str(name or ""))
    return years[0] if len(set(years)) == 1 else ""


def _track_codes(value):
    if isinstance(value, str):
        value = value.split(",")
    if not isinstance(value, (tuple,list,set)):
        return set()
    return {str(x).strip().upper() for x in value}


def language_badge(item):
    verified = item.get("verified")
    tags = item.get("tags", [])
    verified = verified if isinstance(verified,dict) else {}
    audio = (_track_codes(verified["audio"]) if "audio" in verified else
             {code for code in ("CZ","SK") if code+" dabing" in tags})
    subs = (_track_codes(verified["subs"]) if "subs" in verified else
            {code for code in ("CZ","SK") if code+" tit." in tags})
    estimated = ("audio" not in verified and audio) or ("subs" not in verified and subs)
    labels = []
    if "CZ" in audio:
        labels.append("🇨🇿 CZ" + (" + 💬" if "CZ" in subs else ""))
    elif "CZ" in subs:
        labels.append("💬 CZ TIT")
    if "SK" in audio:
        labels.append("🇸🇰 SK")
    if "SK" in subs:
        labels.append("SK TIT")
    if not labels and not verified:
        import re
        hints = re.findall(r"(?<![A-Z0-9])(CZ|SK|CZSK)(?![A-Z0-9])", str(item.get("name") or "").upper())
        if hints:
            return " / ".join(dict.fromkeys(hints)) + " (odhad)"
    if not labels:
        labels.append("❔ Jazyk neověřen" if not verified else "Jiné / nezjištěné stopy")
    return " / ".join(labels) + (" (odhad)" if estimated else " (ověřeno)" if verified and (audio or subs) else "")


_NEWS_LANG = {"cz_audio": ("CZ", "audio", "CZ dabing", "CZ dabing"),
              "sk_audio": ("SK", "audio", "SK dabing", "SK dabing"),
              "cz_sub": ("CZ", "subs", "CZ tit.", "CZ titulky")}


def _matches_news_language(item, lang):
    """Confirmed track information takes precedence over filename estimates."""
    if lang not in _NEWS_LANG:
        return True
    code, track, tag, _ = _NEWS_LANG[lang]
    verified = item.get("verified")
    if verified and track in verified:
        return code in _track_codes(verified.get(track))
    return tag in item.get("tags", [])


def _lang_classes(item):
    c = item.get("verified")
    tags = item.get("tags", [])
    out = set()
    if (bool(_track_codes(c.get("audio")) & {"CZ", "SK"}) if c and "audio" in c else any(x in ("CZ dabing", "SK dabing") for x in tags)):
        out.add("dub")
    if (bool(_track_codes(c.get("subs")) & {"CZ", "SK"}) if c and "subs" in c else any(x in ("CZ tit.", "SK tit.") for x in tags)):
        out.add("sub")
    if item.get("czsk"):
        out.add("czsk")
    return out


def _search_cache_path():
    return _personal_path("lastsearch.json")


def result_filter(params):
    from resources.lib import advanced_filter as af
    try:
        with open(_search_cache_path(), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError,ValueError,TypeError):
        data = {}
    if not isinstance(data, dict) or data.get("q") != params.get("q"):
        data = {}
    items = data.get("items") or []
    items = [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []
    preset = _advanced_preset("files", params.get("section"))
    fields = af.file_fields(items, params, af.read_preset(preset))
    result = af.edit(xbmcgui.Dialog(), fields, params, "Pokročilý filtr souborů",preset)
    if result is None:
        return
    next_params = dict(params, **result)
    next_params["action"] = "search"
    xbmc.executebuiltin("Container.Update(%s,replace)" % url_for(**next_params))


def _episode_play_metadata(params):
    """Return current episode identity and its successor for progress tracking."""
    meta = {
        "show_tmdb_id": params.get("show_tmdb_id", ""),
        "show_name": params.get("show_name", ""),
        "search_name": params.get("search_name", ""),
        "show_year": params.get("show_year", ""),
        "season": params.get("season", "0"),
        "episode": params.get("episode", "0"),
        # Keep the successor supplied by the episode browser as a fallback.
        # If TMDb is temporarily unavailable during a later search, the
        # completed episode can still offer the correct next episode.
        "next_season": params.get("next_season", "0"),
        "next_episode": params.get("next_episode", "0"),
        "next_q": params.get("next_q", ""),
        "next_name": params.get("next_name", ""),
        "next_status": params.get("next_status") if params.get("next_status") in ("known","none","unknown") else
                       ("known" if params.get("next_q") else "unknown"),
    }
    if meta["next_status"] == "none":
        meta.update(next_q="",next_name="",next_season="0",next_episode="0")
    tmdb_id = meta["show_tmdb_id"]
    try:
        season_no = int(meta["season"] or 0)
        episode_no = int(meta["episode"] or 0)
    except (TypeError, ValueError):
        return meta
    if not tmdb_id or season_no <= 0 or episode_no <= 0:
        return meta
    try:
        season_data = get_tv_season(tmdb_id, season_no, tmdb_key())
        eps = sorted(season_data.get("episodes") or [], key=lambda e: int(e.get("episode_number") or 0))
        current_index = next((i for i, e in enumerate(eps) if int(e.get("episode_number") or 0) == episode_no), -1)
        next_season = season_no
        next_episode = 0
        next_title = "Další díl"
        if current_index < 0:
            return meta
        if current_index + 1 < len(eps):
            following = eps[current_index + 1]
            next_episode = int(following.get("episode_number") or 0)
            next_title = following.get("name") or next_title
        else:
            show_data = get_tv_show(tmdb_id, tmdb_key())
            seasons = show_data.get("seasons")
            if not isinstance(seasons,list):
                return meta
            season_numbers = [int(x.get("season_number") or 0) for x in seasons if isinstance(x,dict)]
            later = sorted(int(x.get("season_number") or 0) for x in seasons if isinstance(x,dict)
                           and int(x.get("season_number") or 0) > season_no
                           and (x.get("episode_count") is None or int(x["episode_count"]) > 0))
            if not later and season_no not in season_numbers:
                return meta
            if later:
                next_season, next_episode = later[0], 1
                next_title = "Řada %d – 1. díl" % next_season
        if next_episode:
            show_name = params.get("show_name") or params.get("name") or "Seriál"
            search_name = params.get("search_name") or show_name
            meta["next_q"] = "%s S%02dE%02d" % (search_name, next_season, next_episode)
            meta["next_name"] = "%s – %02d×%02d %s" % (show_name, next_season, next_episode, next_title)
            meta["next_season"] = str(next_season)
            meta["next_episode"] = str(next_episode)
            meta["next_status"] = "known"
        else:
            meta.update(next_status="none",next_q="",next_name="",next_season="0",next_episode="0")
    except Exception as exc:
        xbmc.log("Hlemist.kino episode metadata: %s" % safe_error(exc), xbmc.LOGDEBUG)
    return meta


def _sport_name_matches(name, kind, number):
    from resources.lib import sport_results
    return (kind in ("ufc","oktagon") and str(number).isdigit() and
            0 < int(number) == sport_results.number(name or "",kind))


def episode_choices(params):
    add_info(params.get("lookup_reason") or ("Žádný dostupný zdroj pro tento díl" if params.get("episode") else "Žádné dostupné soubory"), params.get("name") or params.get("q", ""))
    from resources.lib.advanced_filter import FIELDS
    retry = dict(params, action="search", files="1")
    retry.update({k: "" for k in FIELDS})
    retry.pop("news_lang", None)
    add_folder("Hledat znovu bez filtrů", **retry)
    if params.get("show_tmdb_id") and params.get("season"):
        add_folder("Zpět na seznam epizod", action="tv_episodes", tmdb_id=params["show_tmdb_id"],
                   season=params["season"], show_name=params.get("show_name", ""),
                   search_name=params.get("search_name", ""), show_year=params.get("show_year", ""))


def movie_empty_info(total, note, hidden):
    if total:
        add_info("Filtry skryly všechny soubory", "Otevři Filtr výsledků a zruš omezení.")
    elif note:
        add_info("Hledání bez výsledků", str(note))
    elif hidden:
        add_info("Soubory nelze přehrát", "U nalezených souborů chybí přímý odkaz.")
    else:
        add_info("Žádný odpovídající soubor", "Zapnuté zdroje pro tento film nic nevrátily. Zkus ruční hledání.")


def show_search(params):
    import time
    play_meta = _episode_play_metadata(params)
    if params.get("section") == "series":
        # Preserve resolved episode metadata in the file list, filter and
        # retry routes even when the catalogue API is temporarily unavailable.
        params = dict(params, **play_meta)
    if params.get("section") in ("movies", "series"):
        # The selected film/episode already identifies the directory.
        # Mark the existing file-list route before building filter links so
        # applying a filter never reintroduces the redundant folder.
        params = dict(params, files="1")
    if params.get("hist") == "1":
        if params.get("section") == "series" and play_meta.get("show_tmdb_id") and play_meta.get("episode"):
            add_history(params.get("q", ""), "series", params.get("name",""), play_meta)
        else:
            add_history(params.get("q", ""), params.get("section", "movies"), params.get("name", ""))
    # WebShare reuses its saved token and refreshes it only if the API rejects it.
    strict_titles = []
    if params.get("strict") == "1" and params.get("section") == "movies":
        fallback_titles = [params.get("title", ""), params.get("original_title", "")]
        strict_titles = get_movie_search_titles(params.get("tmdb_id", ""), tmdb_key(), fallback_titles)
    provider_settings = {k: ADDON.getSetting(k) for k in (
        "fastshare_enabled", "webshare_enabled", "hellspy_enabled",
        "fastshare_user", "fastshare_pass", "webshare_user", "webshare_pass", "webshare_token")}
    from resources.lib.catalogs import series_aliases
    started = time.time()
    initial_settings = provider_settings.copy()
    original_token = provider_settings.get("webshare_token", "")
    sport_search = params.get("sport_kind") in ("ufc", "oktagon")
    feed = sport_search and params.get("sport_feed") == "1"
    sport_diag = {}
    diagnostics = sport_search and ADDON.getSetting("sport_diagnostics") == "true"
    if sport_search:
        from resources.lib import sport_results
    if feed:
        kind = params["sport_kind"]
        add_folder("Vyhledat turnaj",action="sport_prompt",kind=kind)
        force = params.pop("refresh_sport","") == "1"
        index = _page_number(params.get("sport_page","0"),0)
        if index:
            items, errors, note = sport_results.page(kind, provider_settings, search_all, sport_diag,
                params.get("sport_source"), params.get("sport_term"), index)
        else:
            path = os.path.join(profiles.directory(_profile_root(), ACTIVE_PROFILE), "sport11_" + kind + ".json")
            items, errors, note = sport_results.fetch(path, kind, provider_settings, search_all, sport_diag, force)
        add_folder("Obnovit výsledky", **dict(params, refresh_sport="1"))
        counts = sport_diag.get("counts",{})
        summary = []
        for source in ("FastShare","WebShare","HellSpy"):
            if index and params.get("sport_source") != source:
                continue
            enabled = provider_settings.get(source.lower()+"_enabled") == "true"
            value = str(counts.get(source,0)) if enabled else "vypnuto"
            if any(source.lower() in str(e).lower() for e in errors):
                value = "chyba"
            summary.append(source + " " + value)
        if diagnostics:
            add_info(" · ".join(summary), "Počty před odstraněním duplicit a chráněných souborů. " +
                     ("Použita mezipaměť." if sport_diag.get("cached") else "Nové hledání."))
        if not any(provider_settings.get(k+"_enabled")=="true" for k in ("fastshare","webshare","hellspy")):
            add_folder("Zapnout zdroje v nastavení",action="settings")
    else:
        items, errors, note = search_all(
            params.get("q", ""), provider_settings,
            episode_title=params.get("episode_title", ""),
            absolute_episode=params.get("absolute_episode", 0), region=params.get("region", ""),
            alias_loader=lambda: series_aliases(
                params.get("show_tmdb_id"), tmdb_key()),
            series_titles=[params.get("show_name"), params.get("search_name")] if params.get("section") == "series" else None,
            strict_titles=strict_titles or None,
            include_uncertain=bool(strict_titles),
            strict_year=params.get("year", ""),
            **({"diagnostics": sport_diag} if sport_search else {}),
        )
    if "_movie_cache" in globals():
        if profiles.active(_profile_root()) != ACTIVE_PROFILE or _news_settings() != initial_settings:
            add_info("Účet nebo profil se změnil", "Otevři titul znovu.")
            return
        if not sport_search:
            items = _movie_cache(params, initial_settings, items, errors, started=started)
    sport_received = len(items)
    sport_protected = sport_diag.get("protected", 0)
    sport_reported = sport_diag.get("returned", sport_received)
    if feed:
        other = "ufc" if kind=="oktagon" else "oktagon"
        items = [i for i in items if sport_results.related(i["name"],kind) and not sport_results.related(i["name"],other)]
        for row in items:
            row.pop("sport_uncertain", None)
            if not is_playable(row):
                row["url"] = ""
    elif sport_search and not str(params.get("sport_number", "")).isdigit():
        items = [i for i in items if sport_results.number(i.get("name") or "", params["sport_kind"]) >= 0]
    elif sport_search:
        items = [item for item in items if _sport_name_matches(
            item.get("name", ""), params["sport_kind"], params["sport_number"])]
    if sport_search and not feed:
        other_kind = "ufc" if params["sport_kind"] == "oktagon" else "oktagon"
        items = [item for item in items if not sport_results.related(item.get("name",""),other_kind)]
    sport_matched = len(items)
    hidden = 0
    for candidate in items:
        if not is_playable(candidate):
            candidate["url"] = ""
    if not feed and (sport_search or ADDON.getSetting("show_unplayable") != "true"):
        playable = [i for i in items if is_playable(i)]
        hidden = len(items) - len(playable)
        items = playable
    if params.get("theatre_play") == "1":
        from resources.lib.providers import theatre_results
        items = theatre_results(items, params.get("q", ""))
    cache = load_probe_cache()
    for item in items:
        c = cache.get(_probe_cache_key(item.get("url", ""))) or cache.get(item["name"])
        item["verified"] = c
        item["czsk"] = bool((_track_codes(c.get("audio")) | _track_codes(c.get("subs"))) & {"CZ", "SK"}) if c else any(x.startswith(("CZ", "SK")) for x in item.get("tags", []))
        item["classes"] = sorted(_lang_classes(item))
        if "czsk" not in item["classes"] and ("dub" in item["classes"] or "sub" in item["classes"]):
            item["classes"].append("czsk")
            item["czsk"] = True
    remember_language_news(params, [i for i in items if not i.get("uncertain_movie") and not i.get("cached_at")], (None, initial_settings))
    refreshed_token = provider_settings.get("webshare_token", "")
    if (refreshed_token and refreshed_token != original_token
            and profiles.active(_profile_root()) == ACTIVE_PROFILE
            and _news_settings() == initial_settings):
        ADDON.setSetting("webshare_token", refreshed_token)
    news_lang = params.get("news_lang", "")
    if news_lang in _NEWS_LANG:
        had_files = bool(items)
        items = [i for i in items if _matches_news_language(i, news_lang)]
        fallback = dict(params)
        fallback.pop("news_lang", None)
        fallback.update(action="search", fq="", fl="", fy="")
        add_folder("Zobrazit všechny jazyky", **fallback)
        if not had_files:
            reason = "Některé zdroje neodpověděly. Zkus hledání později." if errors else (
                note or ("Nalezené soubory nemají přímý odkaz." if hidden else "Zkontroluj zapnuté zdroje a přihlášení."))
            add_info("Žádný dostupný soubor před filtrem jazyka", reason)
        elif not items:
            add_info("Požadovaná jazyková varianta nebyla nalezena",
                     "Dostupnost se může změnit; výsledky lze zobrazit bez jazykového filtru.")
    try:
        atomic_json(_search_cache_path(), {"q": params.get("q", ""), "items": [{"quality": i.get("quality", ""), "classes": i["classes"], "year": _filename_year(i.get("name", ""))} for i in items]})
    except Exception:
        pass
    from resources.lib import advanced_filter as af
    fq, fl, fy = params.get("fq", ""), params.get("fl", ""), params.get("fy", "")
    total = len(items)
    if fq:
        items = [i for i in items if i.get("quality") == fq]
    if fl:
        items = [i for i in items if fl in i["classes"]]
    if fy:
        items = [i for i in items if _filename_year(i.get("name", "")) == fy]
    items = [i for i in items if af.matches_technical(i,params)]
    # Sorting only changes the order; it never starts playback automatically.
    from resources.lib.providers import size_bytes
    sort_mode = params.get("sort", "recommended") or "recommended"
    prefer_czsk = ADDON.getSetting("prefer_czsk") != "false"
    def _sort_key(item):
        meta = item.get("release_meta") or {}
        verified = item.get("verified") or {}
        if not isinstance(meta, dict):
            meta = {}
        if not isinstance(verified, dict):
            verified = {}
        size = size_bytes(item.get("size"))
        qrank = _QRANK.get(item.get("quality", ""), 0)
        audio_text = " ".join(str(meta.get(k, "")) for k in ("audio_codec", "audio_feature")).upper()
        audio_rank = (9 if "TRUEHD" in audio_text else 8 if "DTS-HD MA" in audio_text else
                      7 if "ATMOS" in audio_text else 6 if "DTS-HD" in audio_text else
                      5 if "DTS" in audio_text else 4 if "E-AC-3" in audio_text else
                      3 if "AC-3" in audio_text else 2 if "AAC" in audio_text else 0)
        hdr_rank = 3 if meta.get("hdr") == "Dolby Vision" else 2 if meta.get("hdr") == "HDR10+" else 1 if meta.get("hdr") else 0
        def _dimension(value):
            try:
                number = int(value or 0)
                return number if 0 < number <= 16384 else 0
            except (ValueError, TypeError, OverflowError):
                return 0
        width = _dimension(verified.get("width"))
        height = _dimension(verified.get("height"))
        if width > 0 and height > 0:
            qrank = 4 if width >= 3800 or height >= 2000 else 3 if width >= 1900 or height >= 1000 else 2 if width >= 1250 or height >= 700 else 1
        actual_pixels = width * height if width > 0 and height > 0 else 0
        classes = item["classes"]
        cz_rank = (0 if "dub" in classes else 1 if "sub" in classes else 2 if "czsk" in classes else 3) if prefer_czsk else 0
        if sort_mode == "resolution":
            return (-qrank, -actual_pixels, cz_rank, -size)
        if sort_mode == "audio":
            return (-audio_rank, -qrank, -hdr_rank, -size, cz_rank)
        if sort_mode == "smallest":
            return (size if size else 10**30, -qrank, cz_rank)
        if sort_mode == "largest":
            return (-size, -qrank, cz_rank)
        # Recommended: Czech/Slovak availability first, then resolution, HDR and audio.
        return (-item.get("stage_score", 0), cz_rank, -qrank, -actual_pixels, -hdr_rank, -audio_rank, -size)
    items = sorted(items, key=lambda item: (bool(item.get("uncertain_movie")), _sort_key(item), str(item.get("name") or "").casefold()))
    if sport_search:
        xbmcplugin.addSortMethod(HANDLE, xbmcplugin.SORT_METHOD_NONE)
    if sport_search and sort_mode == "recommended":
        items.sort(key=lambda i: sport_results.number(i["name"], params["sport_kind"]), reverse=True)
    if total:
        sort_labels = {"recommended": "Doporučené", "resolution": "Nejvyšší rozlišení",
                       "audio": "Nejlepší zvuk", "smallest": "Nejmenší soubor", "largest": "Největší soubor"}
        active = " | ".join(x for x in (_NEWS_LANG.get(news_lang, ("", "", "", ""))[3], fq, _FILTER_LANG.get(fl, ""), ("Rok " + fy) if fy else "", sort_labels.get(sort_mode, "Doporučené"), *af.tech_description(params)) if x)
        label = "Filtr výsledků: " + active
        filter_params = dict(params)
        filter_params.update({"action": "result_filter"})
        filter_item = xbmcgui.ListItem(label="[COLOR FF01B4E4]" + label + "[/COLOR]")
        menu_art.apply(filter_item, label, filter_params)
        xbmcplugin.addDirectoryItem(HANDLE, url_for(**filter_params), filter_item, True)
    if errors:
        xbmcgui.Dialog().notification("Hlemist.kino", errors[0][:100], xbmcgui.NOTIFICATION_WARNING, 6000)
        for error in errors:
            xbmc.log("Hlemist.kino: " + error, xbmc.LOGWARNING)
    if params.get("theatre_play") == "1" and not items and not total and not errors:
        add_info("Představení se nepodařilo najít", "Zkus jiný název nebo příjmení herce.")
    elif errors and not items and not total:
        add_info("Vyhledávání není úplné", " | ".join(errors))
    elif not items and params.get("section") == "movies" and not params.get("sport_kind") and (total or news_lang not in _NEWS_LANG):
        movie_empty_info(total, note, hidden)
    if strict_titles and not params.get("sport_kind"):
        add_folder("Hledat bez filtru názvu a roku", action="search", section="movies",
                   files="1", q=params.get("title") or params.get("q",""), strict="0")
        if errors:
            add_folder("Nastavení zdrojů", action="settings")
    if not items and params.get("section") == "series":
        reason = ("Neúplné hledání · chyba zdroje" if errors else
                  "Nalezeny jen nepřehratelné soubory" if hidden else
                  "Soubory skryl filtr" if total else "V odpovědi chybí shoda pro díl")
        episode_choices(dict(params, lookup_reason=reason))
    if sport_search:
        # Report counts only, without file titles, source URLs, credentials or
        # retrying the providers. Do not equate a bounded search with inventory.
        filtered = max(0, total - len(items))
        if diagnostics:
            add_info("Sport · vráceno %d / shoda %d / zobrazeno %d" % (sport_reported, sport_matched, len(items)),
                     "Heslem chráněné: %d; neshoda názvu/čísla: %d; nepřehratelné: %d; uživatelský filtr: %d; chyba zdrojů: %s. Počty platí pro tuto omezenou odpověď, nikoli celý katalog." % (
                         sport_protected, sport_received - sport_matched, hidden, filtered, "ano" if errors else "ne"))
        if not items:
            if errors:
                reason = "Odpověď zdrojů je neúplná. Zkontroluj diagnostiku připojení."
            elif filtered:
                reason = "Aktivní filtry skryly výsledky."
            elif hidden:
                reason = "Nalezené položky nemají přehratelný odkaz."
            elif sport_protected:
                reason = "Část odpovědi obsahovala chráněné položky; dostupný odpovídající výsledek nebyl potvrzen."
            elif sport_received:
                reason = "Vrácené názvy neodpovídají organizaci a číslu turnaje."
            else:
                reason = "V této omezené odpovědi nebyly vráceny žádné soubory."
            add_info("Žádný odpovídající záznam", reason + " Neprokazuje to celkovou dostupnost ani existenci turnaje.")
    elif params.get("sport_kind") and not items:
        add_info("Žádný odpovídající záznam", "Zkontroluj číslo turnaje a zapnuté zdroje.")
    if note:
        xbmcgui.Dialog().notification("Hlemist.kino", note, xbmcgui.NOTIFICATION_INFO, 5000)
    elif hidden:
        xbmcgui.Dialog().notification("Hlemist.kino", "Skryto %d výsledků, které nejde přehrát (bez přímého odkazu)." % hidden, xbmcgui.NOTIFICATION_INFO, 4000)
    # Retain legacy grouping only for other sections (e.g. music).
    # Film/episode searches already render the source list directly.
    if items and params.get("files") != "1":
        title = params.get("title") or params.get("name") or params.get("q", "Výsledky hledání")
        label = "%s  ·  Dostupné soubory (%d)" % (title, len(items))
        li = xbmcgui.ListItem(label=label, label2="Otevřít dostupné verze")
        if params.get("poster"):
            li.setArt({"poster": params["poster"], "thumb": params["poster"], "icon": params["poster"]})
        folder_plot = params.get("plot", "")
        folder_plot = (folder_plot + "\n\n") if folder_plot else ""
        folder_plot += "Dostupné soubory od zapnutých poskytovatelů. Otevři tuto složku pro výběr zdroje, kvality a jazykové varianty."
        set_info(li, {"title": title, "plot": folder_plot, "mediatype": "video"})
        next_params = dict(params)
        next_params.update({"action": "search", "files": "1"})
        xbmcplugin.addDirectoryItem(HANDLE, url_for(**next_params), li, True)
        xbmcplugin.setContent(HANDLE, "videos")
        return
    from resources.lib import menu_art as stream_art
    for item in items:
        tags = item.get("tags", [])
        c = item.get("verified")
        compact = params.get("section") in ("movies","series") and not params.get("sport_kind") and params.get("theatre_play") != "1"
        badge = ["Možná shoda"] if item.get("uncertain_movie") else []
        if item.get("sport_uncertain"):
            badge.append("Neověřená shoda")
        if feed and not item.get("url"):
            badge.append("Bez odkazu")
        cached_label = ""
        if item.get("cached_at"):
            cached_label = "Dříve nalezeno " + time.strftime("%d.%m. %H:%M", time.localtime(item["cached_at"]))
            badge.append("Dříve" if compact else cached_label)
        quality = stream_art.quality_badge(item.get("quality"))
        if quality:
            badge.append(quality)
        elif item.get("quality"):
            badge.append("Kvalita ?")
        release_meta = item.get("release_meta") or {}
        resolution = str(item.get("resolution") or "").strip()
        full_language = language_badge(item)
        if not compact:
            for key in ("video_codec", "hdr", "source_type"):
                value = release_meta.get(key)
                if value and value not in badge:
                    badge.append(value)
            if resolution and resolution.lower() not in ("x px", "0x0", "0"):
                badge.append(resolution)
        badge.append(stream_art.compact_language(full_language) if compact else full_language)
        size_text = fmt_size(item.get("size"))
        source_names = item.get("sources") or [item.get("source", "")]
        source_codes = []
        for source_name in source_names:
            normalized = str(source_name).strip().lower()
            code = "F" if "fastshare" in normalized else ("W" if "webshare" in normalized else ("H" if "hellspy" in normalized else ""))
            if code and code not in source_codes:
                source_codes.append(code)
        source_mark = "/".join(source_codes)
        if compact:
            # Put decision-relevant information before the shortened display name.
            # The full source identity and filename remain untouched below.
            badge.extend(x for x in (size_text,source_mark) if x)
            label = "[%s] " % " | ".join(badge) + stream_art.compact_filename(item["name"])
        else:
            label = "[%s] " % " | ".join(badge) + item["name"]
            if size_text:
                label += "  ·  " + ((source_mark + " · ") if source_mark else "") + size_text
        if sport_search:
            label = sport_results.display(item, params["sport_kind"], quality or item.get("quality",""),
                                           stream_art.compact_language(full_language), size_text, source_mark)
        elif item.get("count", 1) > 1:
            label += "  ×%d" % item["count"]
        source = " + ".join(item.get("sources") or [item.get("source", "")])
        # Size is shown directly in the filename row so it remains visible in Kodi skins
        # that hide ListItem.label2. Keep source and duration on the secondary line.
        extra = " · ".join(x for x in (source, fmt_duration(item.get("duration"))) if x)
        li = xbmcgui.ListItem(label=_marked(label,dict(params, **play_meta, src=item.get("url",""))), label2=extra)
        if item.get("thumbnail"):
            li.setArt({"thumb": item["thumbnail"], "icon": item["thumbnail"], "poster": item["thumbnail"]})
        plot_lines = ["Soubor: %s" % item["name"], "Zdroj: %s" % extra,
                      "Jazyk: " + full_language]
        if cached_label:
            plot_lines.append(cached_label)
        if item.get("quality"):
            plot_lines.append("Kvalita: " + str(item["quality"]))
        if resolution:
            plot_lines.append("Rozlišení podle poskytovatele: %s" % resolution)
        if item.get("size"):
            plot_lines.append("Velikost: %s" % size_text)
        bitrate = estimated_bitrate(item.get("size"), item.get("duration"))
        if bitrate:
            plot_lines.append("Celkový datový tok (odhad): " + bitrate)
        if tags:
            plot_lines.append("Jazyk (odhad z názvu souboru): " + ", ".join(tags))
        if release_meta:
            meta_labels = []
            for key, label in (("video_codec", "Video"), ("hdr", "HDR"), ("source_type", "Zdroj"),
                               ("audio_codec", "Zvuk"), ("audio_feature", "Zvuková funkce"),
                               ("audio_channels", "Kanály")):
                if release_meta.get(key):
                    meta_labels.append("%s: %s" % (label, release_meta[key]))
            if meta_labels:
                plot_lines.append("Parametry odhadnuté z názvu souboru: " + "; ".join(meta_labels))
        if c:
            plot_lines.append("Ověřené stopy: zvuk %s; titulky %s" % (c.get("audio", "?"), c.get("subs", "?")))
            plot_lines.append("Kontejner: %s; zvukových stop: %s; stop titulků: %s" % (c.get("container", "?"), c.get("audio_tracks", "?"), c.get("subtitle_tracks", "?")))
            if c.get("width") and c.get("height"):
                plot_lines.append("Rozlišení ověřené ze souboru: %s × %s px" % (c["width"], c["height"]))
            if c.get("audio_detail"):
                plot_lines.append("Zvukové stopy: " + c["audio_detail"])
            if c.get("subtitle_detail"):
                plot_lines.append("Titulkové stopy: " + c["subtitle_detail"])
        info = {"title": label, "mediatype": "video", "plot": "\n".join(plot_lines)}
        if duration_seconds(item.get("duration")):
            info["duration"] = duration_seconds(item["duration"])
        set_info(li, info)
        if item.get("url"):
            li.setProperty("IsPlayable", "true")
            context = [("Zjistit technické informace souboru", "RunPlugin(%s)" % url_for(action="probe", name=item["name"], src=item["url"]))]
            if parental.source_allowed(item["url"]):
                context.append(("Schválit soubor pro dětské kino", "RunPlugin(%s)" %
                                url_for(action="kids_approve", name=item["name"], src=item["url"])))
            play_query = dict(
                action="play", src=item["url"], name=item["name"],
                section=params.get("section", "other"), q=params.get("q", ""),
                tmdb_id=params.get("tmdb_id", ""), show_tmdb_id=play_meta.get("show_tmdb_id", ""),
                show_name=play_meta.get("show_name", ""), search_name=play_meta.get("search_name", ""),
                show_year=play_meta.get("show_year", ""), year=params.get("year", ""), original_title=params.get("original_title", ""),
                season=play_meta.get("season", "0"), episode=play_meta.get("episode", "0"),
                next_season=play_meta.get("next_season", "0"), next_episode=play_meta.get("next_episode", "0"),
                next_q=play_meta.get("next_q", ""), next_name=play_meta.get("next_name", ""),
                next_status=play_meta.get("next_status","unknown"))
            if ADDON.getSetting("offer_external_subtitles") != "false" and _offer_subtitles_for_film(item["name"], play_query):
                context.append(("Přehrát s externími titulky", "RunPlugin(%s)" %
                                url_for(**dict(play_query, action="subtitle_play"))))
            context.append(("Přehrát od začátku", "PlayMedia(%s)" % url_for(**dict(play_query, restart="1"))))
            viewing_menu(li, dict(play_query, name=params.get("title") or params.get("name") or item["name"]), existing=context)
            xbmcplugin.addDirectoryItem(HANDLE, url_for(**play_query), li, False)
        else:
            li.setProperty("Hlemist.ident", item.get("ident", ""))
            xbmcplugin.addDirectoryItem(HANDLE, url_for(action="unavailable", source=source), li, False)
    if feed:
        for provider,term in sport_diag.get("more",[]):
            add_folder("Další výsledky · %s · %s · strana %d" % (provider,term,index+2),
                       **dict(params,sport_page=str(index+1),sport_source=provider,sport_term=term))
    xbmcplugin.setContent(HANDLE, "songs" if params.get("section") == "music" else "videos")



def _episode_file_cache_path():
    return os.path.join(profiles.directory(_profile_root(), ACTIVE_PROFILE), "episode_files_v5.json")


def _episode_file_cache_load():
    try:
        with open(_episode_file_cache_path(), encoding="utf-8") as f:
            data = json.load(f)
        return prune(data, 12 * 3600, 300)
    except Exception:
        return {}


def _episode_file_cache_save(data):
    try:
        atomic_json(_episode_file_cache_path(), prune(data, 12 * 3600, 300))
    except Exception as exc:
        xbmc.log("Hlemist.kino cache dílů: %s" % safe_error(exc), xbmc.LOGWARNING)


def _season_episode_file_counts(show_name, season_number, tmdb_id="", local_name="", *, lookup=True, state=None):
    """Only explicit checks contact providers. Store aggregates, never provider links."""
    import hashlib
    import json
    from resources.lib.providers import is_playable
    if state is None:
        state = {}
    from resources.lib.episode_status import scope_id, confirmed
    viewer = ACTIVE_PROFILE
    titles = [show_name]
    if local_name and local_name.strip().casefold() != show_name.strip().casefold():
        titles.append(local_name.strip())
    settings = {k: ADDON.getSetting(k) for k in (
        "fastshare_enabled", "webshare_enabled", "hellspy_enabled", "fastshare_user", "fastshare_pass",
        "webshare_user", "webshare_pass", "webshare_token")}
    original = settings.copy()
    def scope():
        data = [scope_id(viewer, settings), str(tmdb_id), titles, int(season_number)]
        return "v5:" + hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    if not any(settings[k] == "true" for k in settings if k.endswith("_enabled")):
        state["disabled"] = True
        return {}
    cache = _episode_file_cache_load()
    cache = cache if isinstance(cache, dict) else {}
    entry = cache.get(scope())
    if isinstance(entry, dict):
        saved, blocked, links = entry.get("counts"), entry.get("blocked"), entry.get("links")
        if (isinstance(links, dict) and isinstance(saved,dict) and saved and set(saved)==set(links)
                and all(isinstance(v,list) and len(v)==saved[k] and all(isinstance(x,str) for x in v)
                        for k,v in links.items())
                and all(isinstance(part, dict) and all(isinstance(k,str) and re.fullmatch("[0-9]{1,4}",k)
               and type(v) is int and v > 0 for k,v in part.items()) for part in (saved,blocked))):
            if isinstance(links, dict):
                state["verified"] = confirmed(links, load_probe_cache(), scope_id(viewer,settings))
            state["blocked"] = {int(k):v for k,v in blocked.items()}
            return {int(k):v for k,v in saved.items()}
    if not lookup:
        return {}
    progress = None
    try:
        progress = xbmcgui.DialogProgressBG()
        progress.create("Hlemist.kino", "Připravuji hledání souborů k dílům…")
        progress.update(10, "Kontroluji připojení ke zdrojům…")
    except Exception:
        progress = None
    try:
        if progress is not None:
            progress.update(45, "Vyhledávám soubory (až 3 stránky WebShare)…")
        original_token = settings.get("webshare_token", "")
        files, errors, seen = [], [], set()
        for title in titles:
            query = "%s S%02d" % (title, int(season_number))
            diagnostics = {}
            batch, issues, _ = search_all(query, settings, pages=3, series_titles=titles, diagnostics=diagnostics)
            errors.extend(issues)
            for item in batch + diagnostics.get("blocked", []):
                ref = item.get("ident") or item.get("url") or item.get("id")
                if ref:
                    identity = (item.get("source"), str(ref))
                    if identity in seen:
                        continue
                    seen.add(identity)
                files.append(item)
            # Do not retry a failing or rate-limited provider for the alias.
            if issues:
                break
        refreshed_token = settings.get("webshare_token", "")
        if (any(ADDON.getSetting(k) != v for k,v in original.items())
                or ACTIVE_PROFILE != viewer or profiles.active(_profile_root()) != viewer):
            state["error"] = True
            return {}
        if refreshed_token and refreshed_token != original_token and original_token == ADDON.getSetting("webshare_token"):
            ADDON.setSetting("webshare_token", refreshed_token)
        if progress is not None:
            progress.update(85, "Vyhodnocuji nalezené díly…")
    finally:
        if progress is not None:
            try:
                progress.close()
            except Exception:
                pass
    counts = {}
    links = {}
    blocked = state["blocked"] = {}
    sn = int(season_number)
    patterns = [
        r"(?i)(?:^|[^A-Z0-9])S0?%d[\s._-]*E0?(\d{1,3})(?:[^0-9]|$)" % sn,
        r"(?i)(?:^|[^0-9])%d\s*[x×]\s*0?(\d{1,3})(?:[^0-9]|$)" % sn,
        r"(?i)(?:season|serie|series)\s*0?%d\D{0,8}(?:episode|ep)\s*0?(\d{1,3})" % sn,
    ]
    for item in files:
        filename = item.get("name", "")
        for pattern in patterns:
            match = re.search(pattern, filename)
            if match:
                no = int(match.group(1))
                bucket = counts if is_playable(item) else blocked
                bucket[no] = bucket.get(no, 0) + 1
                if bucket is counts:
                    links.setdefault(str(no), []).append(_probe_cache_key(item["url"]))
                break
    state["verified"] = confirmed(links, load_probe_cache(), scope_id(viewer,settings))
    if errors:
        state["error"] = True
        xbmc.log("Hlemist.kino počítání souborů dílů: " + " | ".join(errors), xbmc.LOGWARNING)
        # A partial result is useful to display now, but must never become a 12-hour cache entry.
        message = "Částečné výsledky – některý zdroj neodpověděl: " + errors[0]
        xbmcgui.Dialog().notification("Hlemist.kino", message[:180], xbmcgui.NOTIFICATION_WARNING, 7000)
    elif counts:
        # Cache only complete, successful searches with at least one match.
        cache[scope()] = {"t": time.time(), "links": links, "counts": {str(k):v for k,v in counts.items()},
                          "blocked": {str(k):v for k,v in blocked.items()}}
        _episode_file_cache_save(cache)
    # Empty successful searches are deliberately not cached: a later login or upload
    # may make files visible without waiting for the cache TTL.
    return counts


def show_movie_search(params):
    """Movie metadata first; selection preserves the catalogue identity."""
    query = (params.get("q") or "").strip()
    if not query:
        add_info("Zadej název filmu", "Vyhledávání zobrazuje jednotlivé filmy.")
        add_folder("⌂ Návrat do menu", action="home")
        return True
    if params.get("hist") == "1":
        add_history(query, "movies", query)
    page = _page_number(params.get("page"))
    try:
        from_tv = params.get("from_tv") == "1"
        year_hint = params.get("tv_year", "") if from_tv else ""
        lookup = query + (" (%s)" % year_hint if year_hint else "")
        if from_tv:
            from resources.lib.tv_stations import part_title
            base, part = part_title(query)
            if part:
                lookup = base + (" (%s)" % year_hint if year_hint else "")
        items, more = search_movies(lookup, tmdb_key(), page)
    except Exception as exc:
        xbmcgui.Dialog().ok("Hlemist.kino", "Filmy se nepodařilo vyhledat: %s" % safe_error(exc))
        return False
    if from_tv:
        from resources.lib.tv_stations import exact_movies
        items = exact_movies(items, query, year_hint)
        if year_hint and page == 1 and len(items) == 1 and not more:
            match = items[0]
            title = match["name"]
            show_search(dict(section="movies", files="1", strict="1", title=title,
                             q=title+" "+year_hint, name=title, year=year_hint,
                             tmdb_id=str(match["tmdb_id"]), original_title=match.get("original_name",""),
                             poster=match.get("poster",""), plot=match.get("plot","")))
            add_folder("Hledat ručně v katalogu", action="movie_search", q=query, section="movies")
            return True
        if not items:
            add_info("Přesná shoda nenalezena", "Zkus ruční hledání bez omezení roku.")
    if not items and not from_tv:
        add_info("Film nenalezen", "Zkus český či originální název, případně rok vydání v závorce.")
    for item in items:
        title = item["name"]
        year = item.get("year", "")
        label = title + (" (%s)" % year if year else "")
        li = xbmcgui.ListItem(label=_marked(label,dict(item,section="movies")))
        if item.get("poster"):
            li.setArt({"poster": item["poster"], "thumb": item["poster"]})
        set_info(li, {"title": title, "plot": item.get("plot", ""), "mediatype": "movie",
                      "year": year})
        viewing_menu(li, dict(item, section="movies", original_title=item.get("original_name",""), q=title + (" " + year if year else "")))
        xbmcplugin.addDirectoryItem(HANDLE, url_for(
            action="search", q=title + (" " + year if year else ""), section="movies",
            name=label, strict="1", files="1" if from_tv else "0", title=title, original_title=item.get("original_name", ""),
            tmdb_id=item["tmdb_id"], year=year, poster=item.get("poster", ""),
            plot=item.get("plot", "")), li, True)
    nav = dict(action="movie_search", q=query, section="movies")
    if from_tv:
        add_folder("Hledat ručně v katalogu", **nav)
        nav.update(from_tv="1", tv_year=year_hint)
    add_pagination_navigation(nav, page, more)
    xbmcplugin.setContent(HANDLE, "movies")
    return True


def series_recovery(params, message):
    add_info("Katalog seriálů", message)
    title = (params.get("show_name") or params.get("name") or params.get("q")
             or params.get("search_name") or "").strip()
    if title:
        add_folder("Hledat soubory celého seriálu ve zdrojích", action="search",
                   section="series", q=title, files="1", show_name=title,
                   search_name=params.get("search_name") or title)
    else:
        add_folder("Návrat do menu", action="home")
    return True


def show_series_search(params):
    """Show matching TV series first; the next screen is seasons, then episodes."""
    query = (params.get("q") or "").strip()
    if not query:
        add_info("Zadej název seriálu", "Vyhledávání zobrazí seriály, jejich řady a následně jednotlivé díly.")
        add_folder("⌂ Návrat do menu", action="home")
        return True
    if params.get("hist") == "1":
        add_history(query, "series", query)
    page = _page_number(params.get("page", "1"))
    try:
        year_hint = params.get("az_year", "")
        if year_hint:
            items, more = search_tv_shows(query, tmdb_key(), page, year=year_hint)
        else:
            items, more = search_tv_shows(query, tmdb_key(), page)
    except Exception as exc:
        if params.get("az_year"):
            add_info("Seriál se nepodařilo ověřit", safe_error(exc))
            add_folder("Hledat ručně bez roku", action="series_search", q=query)
            return True
        return series_recovery(params, "Seriály se nepodařilo vyhledat: %s" % safe_error(exc))
    if not items:
        if year_hint:
            add_info("Seriál v daném roce nenalezen", "Zkus ruční hledání bez omezení roku.")
            add_folder("Hledat ručně bez roku", action="series_search", q=query)
        else:
            series_recovery(params, "Seriál nenalezen. Zkus také originální název.")
    for item in items:
        label = item["name"] + (" (%s)" % item["year"] if item.get("year") else "")
        li = xbmcgui.ListItem(label=_marked(label,dict(item,section="series")))
        art = {}
        if item.get("poster"):
            art.update({"poster": item["poster"], "thumb": item["poster"]})
        if item.get("backdrop"):
            art["fanart"] = str(menu_art.MEDIA.parent / "background" / "neutral.jpg")
        if art:
            li.setArt(art)
        plot = item.get("plot") or ""
        if item.get("original_name") and item["original_name"].casefold() != item["name"].casefold():
            plot = "Originální název: %s\n\n%s" % (item["original_name"], plot)
        set_info(li, {"title": item["name"], "plot": plot, "mediatype": "tvshow"})
        viewing_menu(li, dict(item, section="series", original_title=item.get("original_name","")))
        xbmcplugin.addDirectoryItem(
            HANDLE,
            url_for(action="tv_seasons", tmdb_id=item["tmdb_id"], name=item["name"],
                    search_name=item.get("original_name") or item["name"], year=item.get("year", "")),
            li, True)
    nav = {"action": "series_search", "q": query}
    if year_hint:
        nav["az_year"] = year_hint
    add_pagination_navigation(nav, page, more)
    xbmcplugin.setContent(HANDLE, "tvshows")
    return True

def season_completion(states, tmdb_id, season, count):
    if count <= 0:
        return None
    # Episode numbers need not be contiguous. Count distinct completed
    # catalogue identities, including e.g. episodes 1 and 3.
    episodes = {key[3] for key, state in states.items()
                if len(key) == 4 and key[:3] == ("series", str(tmdb_id), season)
                and isinstance(key[3], int) and key[3] > 0 and state[0]}
    return 100 * min(len(episodes), count) // count


def series_completion(states, tmdb_id, seasons):
    counts = {}
    for season in seasons:
        try:
            number = int(season.get("season_number", 0))
            count = int(season.get("episode_count") or 0)
        except (ValueError, TypeError):
            continue
        if number > 0 and count > 0:
            counts[number] = count
    total = sum(counts.values())
    if not total:
        return None
    done = sum(min(sum(1 for key, state in states.items()
                       if len(key) == 4 and key[:3] == ("series", str(tmdb_id), number)
                       and isinstance(key[3], int) and key[3] > 0 and state[0]), count)
               for number, count in counts.items())
    return done, total, 100 * done // total


def add_intro_setup(li, label, tmdb_id, number):
    if number > 0:
        try:
            marker = intro_markers.lookup(_personal_path("intro-markers.json"), tmdb_id, number)
        except (OSError, ValueError):
            marker = None
        if marker:
            li.setLabel(label + " · intro " + intro_markers.format_time(marker["start"]) + "–" + intro_markers.format_time(marker["end"]))
        li.addContextMenuItems([("Nastavit přeskočení intra", "RunPlugin(%s)" %
                                 url_for(action="intro_edit", tmdb_id=tmdb_id, season=number))])


def show_tv_seasons(params):
    tmdb_id = params.get("tmdb_id", "")
    try:
        show = get_tv_show(tmdb_id, tmdb_key())
    except Exception as exc:
        return series_recovery(params, "Řady seriálu se nepodařilo načíst: %s" % safe_error(exc))
    show_name = show.get("name") or params.get("name", "Seriál")
    original_name = show.get("original_name") or ""
    search_name = params.get("search_name") or original_name or show_name
    from resources.lib.catalogs import _has_asian_script
    if _has_asian_script(search_name) and not _has_asian_script(show_name):
        search_name = show_name
    seasons = show.get("seasons") or []
    seasons = sorted(seasons, key=lambda x: int(x.get("season_number", 0)))
    if not seasons:
        return series_recovery(dict(params, show_name=show_name), "TMDb nevrátilo žádné řady.")
    states = viewing_index(load_completed(), [])
    summary = series_completion(states, tmdb_id, seasons)
    if summary:
        done, total, pct = summary
        add_info("Celkem zhlédnuto %d %% (%d/%d dílů)" % (pct, done, total),
                 "Započítány jsou běžné řady bez speciálních dílů.")
    for season in seasons:
        number = int(season.get("season_number", 0))
        count = int(season.get("episode_count") or 0)
        label = "Speciální díly" if number == 0 else "Řada %d" % number
        label += "  (%d %s)" % (count, cz_plural(count, "díl", "díly", "dílů"))
        pct = season_completion(states, tmdb_id, number, count)
        if pct is not None:
            label += "  [COLOR yellow]✓ Zhlédnuto 100 %[/COLOR]" if pct == 100 else "  %d %%" % pct
        li = xbmcgui.ListItem(label=label)
        poster = season.get("poster_path") or show.get("poster_path")
        if poster:
            art = {"poster": "https://image.tmdb.org/t/p/w500" + poster,
                   "thumb": "https://image.tmdb.org/t/p/w500" + poster}
            if show.get("backdrop_path"):
                art["fanart"] = str(menu_art.MEDIA.parent / "background" / "neutral.jpg")
            li.setArt(art)
        plot = season.get("overview") or show.get("overview") or ""
        if original_name and original_name.casefold() != show_name.casefold():
            plot = "Originální název seriálu: %s\n\n%s" % (original_name, plot)
        genres = show.get("genres_cz") or []
        if genres:
            plot += "\n\nŽánry: " + ", ".join(genres)
        set_info(li, {"title": label, "plot": plot, "mediatype": "season"})
        add_intro_setup(li, label, tmdb_id, number)
        xbmcplugin.addDirectoryItem(
            HANDLE,
            url_for(action="tv_episodes", tmdb_id=tmdb_id, season=number,
                    show_name=show_name, search_name=search_name, show_year=(show.get("first_air_date") or "")[:4] or params.get("year", "")),
            li, True)
    xbmcplugin.setContent(HANDLE, "seasons")
    return True


def skip_marked_intro():
    """Called by an explicit key binding or skin button, never by the service."""
    try:
        if ADDON.getSetting("skip_intro_prompt") == "false":
            return
        state = profiles.load(_profile_root())
        if state["active"] != ACTIVE_PROFILE or profiles.is_child(state, ACTIVE_PROFILE):
            return
        player = xbmc.Player()
        if not player.isPlayingVideo():
            return
        record = intro_osd.read(xbmcgui.Window(intro_osd.WINDOW))
        key = playback.media_key(player.getPlayingFile())
        target = intro_osd.target(record, ACTIVE_PROFILE, key, player.getTime(), player.getTotalTime())
        if target is not None and profiles.active(_profile_root()) == ACTIVE_PROFILE and playback.media_key(player.getPlayingFile()) == key:
            # Final live position check prevents an obsolete command after a seek.
            target = intro_osd.target(record, ACTIVE_PROFILE, key, player.getTime(), player.getTotalTime())
            if target is not None:
                player.seekTime(target)
    except (OSError, ValueError, RuntimeError, TypeError):
        pass


def edit_intro_marker(params):
    dlg = xbmcgui.Dialog()
    root = _profile_root()
    if xbmc.Player().isPlaying():
        dlg.ok("Přeskočit intro", "Nejprve ukonči přehrávání.")
        return
    try:
        tmdb, season = params.get("tmdb_id"), params.get("season")
        path = _personal_path("intro-markers.json")
        current = intro_markers.lookup(path, tmdb, season)
        choices = ["Nastavit začátek a konec intra"]
        if current:
            choices.append("Odstranit nastavení intra")
        choice = dlg.select("Intro této řady", choices)
        if choice < 0:
            return
        start = end = None
        if choice == 0:
            values = []
            for label, default in (("Začátek intra (MM:SS nebo sekundy)", current["start"] if current else 0),
                                   ("Konec intra (MM:SS nebo sekundy)", current["end"] if current else 60)):
                keyboard = xbmc.Keyboard(intro_markers.format_time(default), label)
                keyboard.doModal()
                if not keyboard.isConfirmed():
                    return
                values.append(intro_markers.seconds(keyboard.getText()))
            start, end = values
            intro_markers.validate(start, end)
            if not dlg.yesno("Intro této řady", "Použít ručně zadaný čas %s – %s pro tuto řadu? Různé epizody či verze mohou mít intro jinde. Přeskočení je pouze na výslovný povel tlačítkem, z kompatibilní lišty nebo klávesovou zkratkou." %
                            (intro_markers.format_time(start), intro_markers.format_time(end))):
                return
        elif choice != 1 or not current:
            return
        with _parent_lock(root) as got:
            if not got or profiles.active(root) != ACTIVE_PROFILE or xbmc.Player().isPlaying():
                return
            intro_markers.edit(path, tmdb, season, start, end)
        dlg.notification("Přeskočit intro", "Nastavení uloženo.")
        xbmc.executebuiltin("Container.Refresh")
    except (OSError, ValueError):
        dlg.ok("Přeskočit intro", "Neplatný čas nebo řada. Začátek nejvýše 10 minut, délka intra 3 až 180 sekund.")


def show_tv_episodes(params):
    tmdb_id = params.get("tmdb_id", "")
    try:
        season_number = int(params.get("season", "1") or 1)
        if season_number < 0:
            raise ValueError
    except (ValueError, TypeError):
        return series_recovery(params, "Odkaz obsahuje neplatné číslo řady.")
    show_name = params.get("show_name", "Seriál")
    search_name = params.get("search_name") or show_name
    try:
        season = get_tv_season(tmdb_id, season_number, tmdb_key())
    except Exception as exc:
        return series_recovery(params, "Díly řady se nepodařilo načíst: %s" % safe_error(exc))
    episodes = sorted(season.get("episodes") or [], key=lambda e: int(e.get("episode_number") or 0))
    if not episodes:
        return series_recovery(params, "TMDb nevrátilo žádné díly.")
    # Determine the next episode from TMDb metadata. At the end of a season,
    # move to episode 1 of the next regular season (specials are skipped).
    next_season_number = None
    seasons_known = False
    show_meta = {}
    try:
        show_meta = get_tv_show(tmdb_id, tmdb_key())
        later = sorted(int(x.get("season_number") or 0) for x in (show_meta.get("seasons") or [])
                       if isinstance(x,dict) and int(x.get("season_number") or 0) > season_number
                       and (x.get("episode_count") is None or int(x["episode_count"]) > 0))
        seasons_known = isinstance(show_meta.get("seasons"),list) and any(
            int(x.get("season_number") or 0) == season_number for x in show_meta["seasons"])
        if later:
            next_season_number = later[0]
    except Exception as exc:
        xbmc.log("Hlemist.kino: nelze zjistit následující řadu: %s" % safe_error(exc), xbmc.LOGDEBUG)
    cz_titles = {}
    try:
        cz_titles = serialzone_mod.episode_titles(show_meta, get_imdb_id("tv", tmdb_id, tmdb_key()), xbmcvfs.translatePath(ADDON.getAddonInfo("profile")))
    except Exception:
        pass
    from resources.lib.providers import episode_offset
    show_meta = show_meta if isinstance(show_meta, dict) else {}
    countries = show_meta.get("origin_country") or []
    region = str(countries[0]).lower() if isinstance(countries, list) and len(countries) == 1 else ""
    offset = episode_offset(show_meta.get("seasons"), season_number)
    availability = {}
    counts = _season_episode_file_counts(search_name, season_number, tmdb_id, show_name,
                                          lookup=params.get("check_files") == "1", state=availability)
    states = viewing_index(load_completed(), load_progress())
    for episode_index, episode in enumerate(episodes):
        number = int(episode.get("episode_number") or 0)
        title = cz_titles.get("%d:%d" % (season_number, number)) or episode.get("name") or ("Díl %02d" % number)
        try:
            rating = float(episode.get("vote_average") or 0)
        except (TypeError, ValueError):
            rating = 0.0
        file_count = int(counts.get(number, 0))
        rating_text = ("TMDb %.1f/10" % rating) if rating > 0 else "TMDb bez hodnocení"
        files_text = "%d %s" % (file_count, cz_plural(file_count, "soubor", "soubory", "souborů"))
        if file_count:
            verified_count = availability.get("verified", {}).get(number, 0)
            files_text += " s odkazem"
            if verified_count:
                files_text += " · ověřeno čtením %d" % verified_count
            if file_count > verified_count:
                files_text += " · neověřeno %d" % (file_count - verified_count)
        else:
            files_text = "Ověřit po otevření"
        if availability.get("blocked", {}).get(number):
            files_text += " · nepřehratelné %d" % availability["blocked"][number]
        if availability.get("error"):
            files_text += " · chyba zdroje, neúplné"
        if availability.get("disabled"):
            files_text = "Zdroje vypnuté"
        air_date = (episode.get("air_date") or "").strip()
        date_text = " · " + air_date if air_date else ""
        label = "%02d. %s  (%s · %s%s)" % (number, title, rating_text, files_text, date_text)
        label = viewing_label(label, states.get(viewing_key("series", tmdb_id, season_number, number)))
        li = xbmcgui.ListItem(label=label)
        still = episode.get("still_path")
        if still:
            li.setArt({"thumb": "https://image.tmdb.org/t/p/w500" + still,
                       "icon": "https://image.tmdb.org/t/p/w500" + still})
        plot = episode.get("overview") or "Popis epizody není v TMDb dostupný."
        original_title = episode.get("original_name") or episode.get("original_title") or ""
        if original_title and original_title != title:
            plot = "Originální název: %s\n\n%s" % (original_title, plot)
        info = {"title": title, "plot": plot, "mediatype": "episode",
                "duration": int(episode.get("runtime") or 0) * 60}
        if air_date:
            info["premiered"] = air_date
            try:
                info["year"] = int(air_date[:4])
            except (TypeError, ValueError):
                pass
        set_info(li, info)
        try:
            tag = li.getVideoInfoTag()
            if rating > 0:
                tag.setRating(rating, int(episode.get("vote_count") or 0), "tmdb", True)
        except Exception:
            pass
        query = "%s S%02dE%02d" % (search_name, season_number, number)
        viewing_menu(li, dict(section="series", show_tmdb_id=tmdb_id, season=season_number, episode=number,
                              name="%s – %02d×%02d %s" % (show_name,season_number,number,title),
                              show_name=show_name, search_name=search_name, show_year=params.get("show_year",""), q=query))
        next_season = season_number
        next_episode = number + 1
        next_title = "Další díl"
        if episode_index + 1 < len(episodes):
            following = episodes[episode_index + 1]
            next_episode = int(following.get("episode_number") or (number + 1))
            next_title = following.get("name") or next_title
        elif next_season_number is not None:
            next_season = next_season_number
            next_episode = 1
            next_title = "Řada %d – 1. díl" % next_season
        else:
            next_season = 0
            next_episode = 0
            next_title = ""
        next_q = ("%s S%02dE%02d" % (search_name, next_season, next_episode)) if next_season else ""
        next_name = ("%s – %02d×%02d %s" % (show_name, next_season, next_episode, next_title)) if next_q else ""
        xbmcplugin.addDirectoryItem(
            HANDLE,
            url_for(action="search", q=query, section="series",
                    name="%s – %02d×%02d %s" % (show_name, season_number, number, title),
                    show_tmdb_id=tmdb_id, show_name=show_name, search_name=search_name, show_year=params.get("show_year", ""),
                    season=season_number, episode=number, episode_title=title,
                    region=region, absolute_episode=offset + number if offset and number > 0 else 0,
                    next_season=next_season, next_episode=next_episode,
                    next_q=next_q, next_name=next_name,
                    next_status="known" if next_q else ("none" if seasons_known else "unknown")),
            li, True)
    if not availability.get("disabled") and (not counts or availability.get("error")):
        target = dict(params, action="tv_episodes", check_files="1")
        xbmcplugin.addDirectoryItem(HANDLE, url_for(**target),
            xbmcgui.ListItem(label="Zjistit počty souborů pro celou řadu"), True)
    xbmcplugin.setContent(HANDLE, "episodes")
    return True

def show_catalog(params):
    params = dict(params)
    if params.get("period") == "csfd":
        params["period"] = "best_rated"
    params.pop("sort_csfd", None)
    params.pop("retry_csfd", None)
    section = params.get("section", "movies")
    period = params.get("period", "")
    genre = params.get("genre", "")
    page = _page_number(params.get("page", "1"))
    if period == "filter" and section in ("movies","series"):
        order={"popular":"Nejpopulárnější","rating":"Nejlépe hodnocené","newest":"Nejnovější"}
        label="Pokročilý filtr: " + " | ".join(x for x in (genre,params.get("year",""),order.get(params.get("sort"),"Nejpopulárnější")) if x)
        add_folder(label,action="filter_prompt",section=section,genre=genre,year=params.get("year",""),
                   sort=params.get("sort","popular"),from_filter="1")
    try:
        if params.get("action") == "explore":
            items, more = explore.fetch(params, tmdb_key(), page,
                                        load_watched() if params.get("mode") == "personal" else [])
            if not items:
                add_info("Bez výsledků", "TMDb pro tento výběr nemá žádné položky.")
            if params.get("mode") == "cast":
                for person, pid in items:
                    add_folder(person, action="explore", mode="filmography", section=section, source_id=pid)
                return True
        elif params.get("featured"):
            items, more = get_featured_catalog(params.get("featured"), page, tmdb_key(), load_watched(), params.get("era", ""))
        elif section == "music":
            items, more = get_music_catalog(period, genre, page)
        else:
            items, more = get_catalog(section, period, genre, page, tmdb_key(), params.get("year", ""), params.get("sort", ""))
    except Exception as exc:
        version = ADDON.getAddonInfo("version")
        if isinstance(exc, CatalogError):
            message = str(exc)
        elif getattr(exc, "code", None) in (401, 403) and section != "music":
            message = "TMDb HTTP %d – ověřte klíč v Nastavení → Katalogy. Tento výběr vyžaduje TMDb." % exc.code
        else:
            message = "Katalog se nepodařilo načíst: " + safe_error(exc)
        xbmc.log("Hlemist.kino %s katalog: %s" % (version, safe_error(exc)), xbmc.LOGWARNING)
        xbmcgui.Dialog().ok("Hlemist.kino " + version, message)
        return False
    if getattr(items, "notice", ""):
        add_info(items.notice, "Názvy a pořadí se mohou lišit. Seriály bez ID TMDb se otevírají vyhledáváním.")
    if not items and (params.get("featured") in ("cz_series", "sk_series") or genre or params.get("news_filter") == "1"):
        add_info("Na této stránce nejsou odpovídající tituly", "Zkuste další stranu." if more else "Zkuste jiný filtr nebo ověřte zdroje.")
    fast_chart = params.get("featured") in ("weekly_movies", "weekly_series", "monthly_movies", "monthly_series")
    local_tmdb = params.get("featured") in ("best_cz_movies", "best_cz_series")
    # Legacy sort_csfd/retry_csfd URLs use the normal TMDb selection; no scraping.
    if local_tmdb:
        items = sorted(items, key=lambda row: row.get("tmdb") or 0, reverse=True)
        add_info("TMDb · české a slovenské tituly" if items else "TMDb nevrátilo žádné tituly",
                 "Řazení podle hodnocení TMDb na této stránce.")
    if not local_tmdb and section in ("movies", "series") and ADDON.getSetting("show_ratings") != "false" and items and not fast_chart:
        try:
            items = ratings_mod.enrich(items, section, tmdb_key(), ADDON.getSetting("omdb_api_key"),
                                       False, _shared_path("ratings.json"))
            for err in ratings_mod.ERRORS:
                xbmc.log("Hlemist.kino hodnocení: " + err, xbmc.LOGWARNING)
        except Exception as exc:
            xbmc.log("Hlemist.kino hodnocení: %s" % safe_error(exc), xbmc.LOGWARNING)
    if section in ("movies", "series") and period == "best_rated":
        add_info("Nejlépe hodnocené · " + ("IMDb (Cinemeta)" if getattr(items, "notice", "") else "TMDb"),
                 "Pořadí katalogu, nikoli ověřená dostupnost videa.")
    if params.get("featured") == "for_you" and not items:
        xbmcgui.Dialog().notification("Pro tebe", "Momentálně nejsou dostupné žádné tipy. Zkus to později.", xbmcgui.NOTIFICATION_INFO, 5000)
    if params.get("featured") in ("reality_cz", "reality_other") and not items and not more:
        add_info("Žádné další reality show", "V této kategorii už nejsou další pořady.")
    if fast_chart and not items:
        add_info("Žebříček je nyní prázdný", "Katalog nevrátil odpovídající tituly. Zkus později.")
    states = viewing_index(load_completed(), load_progress())
    for item in items:
        label = item["name"] + (" (%s)" % item["year"] if item["year"] else "")
        rtext = ratings_mod.label_text(item) if (section in ("movies", "series") and (ADDON.getSetting("show_ratings") != "false" or local_tmdb or period == "best_rated")) else ""
        if (local_tmdb or period == "best_rated") and item.get("tmdb"):
            rtext = "TMDb %.1f" % float(item["tmdb"])
        if fast_chart and not rtext and ADDON.getSetting("show_ratings") != "false" and item.get("tmdb"):
            try:
                rtext = "TMDb %.1f" % float(item["tmdb"])
            except (TypeError, ValueError):
                pass
        if rtext:
            label += "  [" + rtext + "]"
        if section == "movies":
            label = viewing_label(label, states.get(viewing_key(section, item.get("tmdb_id"))))
        elif section == "series":
            label = _marked(label,dict(item,section="series"))
        li = xbmcgui.ListItem(label=label)
        plot = (ratings_mod.detail_text(item) + "\n\n" if rtext or item.get("tmdb") else "") + (item.get("plot") or "")
        original_name = item.get("original_name") or ""
        if original_name and original_name.casefold() != item["name"].casefold():
            plot = "Originální název: %s\n\n%s" % (original_name, plot)
        if item.get("genres"):
            plot += "\n\nŽánry: " + ", ".join(item["genres"])
        info = {"title": item["name"], "originaltitle": original_name, "plot": plot,
                "genres": item.get("genres") or [],
                "mediatype": {"movies": "movie", "series": "tvshow"}.get(section, "album")}
        if item["year"].isdigit():
            info["year"] = int(item["year"])
        raw_date = str(item.get("release_date") or "")
        if len(raw_date) == 10:
            try:
                info["premiered"] = datetime.date.fromisoformat(raw_date).isoformat()
            except ValueError:
                pass
        set_info(li, info)
        if section in ("movies", "series"):
            try:
                tag = li.getVideoInfoTag()
                ratings = {}
                if item.get("imdb"):
                    ratings["imdb"] = (float(item["imdb"]), int(item.get("imdb_votes") or 0))
                if item.get("tmdb"):
                    ratings["tmdb"] = (float(item["tmdb"]), int(item.get("tmdb_votes") or 0))
                if ratings:
                    tag.setRatings(ratings, "imdb" if "imdb" in ratings else next(iter(ratings)))
            except Exception as exc:
                xbmc.log("Hlemist.kino setRatings: %s" % safe_error(exc), xbmc.LOGDEBUG)
        art = {}
        if item.get("poster"):
            art.update({"poster": item["poster"], "thumb": item["poster"]})
        if item.get("backdrop"):
            art["fanart"] = str(menu_art.MEDIA.parent / "background" / "neutral.jpg")
        if art:
            li.setArt(art)
        q = item.get("q") or item["name"] + (" " + item["year"] if item["year"] and section == "movies" else "")
        cm = [("Přidat do Mého seznamu", "RunPlugin(%s)" % url_for(action="mylist_add", section=section, name=item["name"], q=q, poster=item.get("poster", ""), plot=item.get("plot", ""),
            tmdb_id=item.get("tmdb_id", ""), year=item.get("year", ""), original_title=item.get("original_name", "")))]
        if section == "movies" and ADDON.getSetting("show_csfd") != "false":
            cm.append(("QR kód na ČSFD", "RunPlugin(%s)" % url_for(action="csfd_qr", name=rating_offer.title_query(dict(item, section="movies", q=q, original_title=original_name)) or item["name"])))
        if section in ("movies", "series") and explore.valid(item.get("tmdb_id")):
            target = url_for(action="related", section=section, source_id=item["tmdb_id"])
            cm.append(("Prozkoumat titul", "Container.Update(%s)" % target))
        viewing_menu(li, dict(item, section=section, q=q, original_title=original_name), add_list=False, existing=cm)
        if section == "series" and item.get("tmdb_id"):
            xbmcplugin.addDirectoryItem(HANDLE, url_for(action="tv_seasons", tmdb_id=item["tmdb_id"],
                name=item["name"], search_name=item.get("original_name") or item["name"], year=item.get("year", "")), li, True)
        else:
            if section == "movies" and item.get("tmdb_id"):
                xbmcplugin.addDirectoryItem(HANDLE, url_for(
                    action="search", q=q, section=section, hist="1", name=label, files=_news_files(section, period),
                    strict="1", title=item.get("name", ""),
                    original_title=item.get("original_name", ""), tmdb_id=item.get("tmdb_id", ""),
                    year=item.get("year", ""), poster=item.get("poster", ""), plot=item.get("plot", "")), li, True)
            else:
                xbmcplugin.addDirectoryItem(HANDLE, url_for(action="search", q=q, section=section, hist="1", name=label, files=_news_files(section, period)), li, True)
    if params.get("featured"):
        navigation = {"action": "featured", "mode": params["featured"],
                      "section": section, "era": params.get("era", "")}
    else:
        navigation = dict(params)
        navigation.setdefault("action", "catalog_notice")
    add_pagination_navigation(navigation, page, more)
    xbmcplugin.setContent(HANDLE, {"movies": "movies", "series": "tvshows"}.get(section, "albums"))
    return True




def sport_menu():
    for kind in ("ufc","oktagon"):
        add_folder(kind.upper(), action="search", section="movies", files="1",
                   q=kind.upper(), sport_kind=kind, sport_feed="1")
    add_folder("Box – hledat záznam", action="sport_prompt", kind="box")


def sport_numbers(params):
    # Old bookmarks still enter the correct organization.
    kind = "oktagon" if params.get("kind") == "oktagon" else "ufc"
    add_folder("Vyhledat turnaj", action="sport_prompt", kind=kind)
    add_folder("Nalezené dostupné záznamy", action="search", section="movies",
               files="1", sport_kind=kind, q=kind.upper(), sport_feed="1")


def sport_prompt(kind):
    names = {"ufc": ("UFC", "UFC"), "oktagon": ("OKTAGON", "OKTAGON"), "box": ("Box", "Box")}
    label, prefix = names.get(kind, names["ufc"])
    keyboard = xbmc.Keyboard("", "Hledat " + label)
    keyboard.doModal()
    if keyboard.isConfirmed():
        query = keyboard.getText().strip()
        if query:
            if not query.lower().startswith(prefix.lower()):
                query = prefix + " " + query
            options = {}
            if kind in ("ufc", "oktagon"):
                options.update(files="1", sport_kind=kind)
                suffix = query[len(prefix):].strip()
                if suffix.isdigit():
                    options["sport_number"] = str(int(suffix))
            xbmc.executebuiltin("Container.Update(%s)" % url_for(action="search", q=query, section="movies", **options))


def show_profiles():
    state = profiles.load(_profile_root())
    for row in state["profiles"]:
        name = row["name"] + (" (dětský)" if row.get("child") else "")
        label = ("[COLOR FFFFD54F]" + name + " ●[/COLOR]"
                 if row["id"] == ACTIVE_PROFILE else name)
        add_folder(label, action="profile_switch", viewer=row["id"])
    if len(state["profiles"]) < profiles.MAX_PROFILES:
        add_folder("Přidat profil", action="profile_create")
        add_folder("Přidat dětský profil", action="kids_create")
    add_folder("Správa profilů a PINu", action="profile_admin")
    if any(row.get("child") for row in state["profiles"]):
        add_folder("Správa schválených souborů", action="kids_manage")
    add_info("Rodinné profily", "Běžné profily mají vlastní historii. Dětský profil zobrazí jen rodičem schválené soubory. Návrat vyžaduje PIN.")


def change_profile(params, create=False, navigate=True):
    if xbmc.Player().isPlaying():
        xbmcgui.Dialog().ok("Profily", "Nejprve ukonči přehrávání.")
        return False
    root = _profile_root()
    if create:
        keyboard = xbmc.Keyboard("", "Název nového profilu (max. 24 znaků)")
        keyboard.doModal()
        if not keyboard.isConfirmed():
            return False
        if xbmc.Player().isPlaying():
            return False
    try:
        from resources.lib.news_lock import locked
        with locked(os.path.join(root, ".profile-change.lock")) as acquired:
            if not acquired:
                raise ValueError("Profile change busy")
            target = profiles.create(root, keyboard.getText(), ACTIVE_PROFILE) if create else params.get("viewer")
            profiles.switch(root, target, ACTIVE_PROFILE)
    except (OSError, ValueError):
        xbmcgui.Dialog().ok("Profily", "Profil nelze změnit. Zkontroluj název nebo obnov nabídku.")
        return False
    if navigate:
        open_profile_home()
    return True


def open_profile_home():
    url = "plugin://plugin.video.hlemistkino/?action=home"
    if xbmc.getCondVisibility("Window.IsActive(videos)"):
        xbmc.executebuiltin("Container.Update(%s,replace)" % url)
    else:
        xbmc.executebuiltin("ActivateWindow(Videos,%s,return)" % url)


def manage_profiles_dialog():
    """Choose from the current local profile list, also from native Kodi Settings."""
    dlg = xbmcgui.Dialog()
    try:
        state = profiles.load(_profile_root())
        if state["active"] != ACTIVE_PROFILE:
            dlg.ok("Profily", "Aktivní profil se změnil. Otevři nastavení znovu.")
            return False
    except (OSError, ValueError):
        dlg.ok("Profily", "Nastavení profilů se nepodařilo načíst.")
        return False
    rows = state["profiles"]
    labels = [r["name"] + (" (dětský)" if r.get("child") else "") +
              (" (aktivní)" if r["id"] == ACTIVE_PROFILE else "") for r in rows]
    can_create = len(rows) < profiles.MAX_PROFILES
    if can_create:
        labels.extend(("Přidat nový profil", "Přidat dětský profil"))
    admin_index = len(labels)
    labels.append("Správa profilů a PINu")
    selection = dlg.select("Rodinné profily", labels,
                           preselect=next(i for i, r in enumerate(rows) if r["id"] == ACTIVE_PROFILE))
    if selection < 0:
        return False
    if selection == admin_index:
        profile_admin_dialog()
        return False
    if selection < len(rows):
        if rows[selection]["id"] == ACTIVE_PROFILE:
            return False
        return change_profile({"viewer": rows[selection]["id"]}, navigate=False)
    if can_create and selection == len(rows):
        return change_profile({}, create=True, navigate=False)
    if can_create and selection == len(rows) + 1:
        return create_child_dialog()
    return False


def _pin_prompt(title="Rodičovský PIN"):
    keyboard = xbmc.Keyboard("", title, True)
    keyboard.doModal()
    return keyboard.getText() if keyboard.isConfirmed() else None


def profile_admin_dialog():
    dlg = xbmcgui.Dialog()
    root = _profile_root()
    if xbmc.Player().isPlaying():
        dlg.ok("Profily", "Nejprve ukonči přehrávání.")
        return
    try:
        state = profiles.load(root)
        if state["active"] != ACTIVE_PROFILE or profiles.is_child(state, ACTIVE_PROFILE):
            return
        actions = ["rename", "archive", "restore", "backup"]
        labels = ["Přejmenovat profil", "Archivovat profil (data zůstanou)", "Obnovit archivovaný profil", "Vytvořit soukromou zálohu profilů"]
        if "parent_pin" in state:
            actions.append("pin")
            labels.append("Změnit rodičovský PIN")
        pick = dlg.select("Správa profilů a PINu", labels)
        if not 0 <= pick < len(actions):
            return
        action = actions[pick]
        if action == "backup":
            backup_profiles_dialog()
            return
        if action == "pin":
            pin = _pin_prompt("Současný rodičovský PIN")
            if pin is None:
                return
            new = _pin_prompt("Nový rodičovský PIN (6 číslic)")
            if new is None:
                return
            if not parental.valid_pin(new) or _pin_prompt("Zopakuj nový PIN") != new:
                dlg.ok("Profily", "PINy se musí shodovat a obsahovat šest číslic.")
                return
            with _parent_lock(root) as got:
                if not got or xbmc.Player().isPlaying():
                    return
                profiles.change_pin(root, ACTIVE_PROFILE, pin, new)
            dlg.ok("Profily", "Rodičovský PIN změněn.")
            return
        rows = (state.get("archived", []) if action == "restore" else
                [r for r in state["profiles"] if action != "archive" or r["id"] not in (profiles.MAIN, ACTIVE_PROFILE)])
        if not rows:
            dlg.ok("Profily", "Žádné vhodné profily.")
            return
        choice = dlg.select("Vyber profil", [r["name"] + (" (dětský)" if r.get("child") else "") for r in rows])
        if not 0 <= choice < len(rows):
            return
        row = rows[choice]
        if action == "rename":
            keyboard = xbmc.Keyboard(row["name"], "Nový název profilu")
            keyboard.doModal()
            if not keyboard.isConfirmed():
                return
            name = keyboard.getText()
        elif action == "archive" and not dlg.yesno("Archivovat profil", "Skrýt profil %s? Historie i schválené soubory zůstanou zachovány." % row["name"]):
            return
        pin = _pin_prompt() if "parent_pin" in state else None
        if "parent_pin" in state and pin is None:
            return
        with _parent_lock(root) as got:
            if not got or xbmc.Player().isPlaying():
                return
            if action == "rename":
                profiles.rename(root, ACTIVE_PROFILE, row["id"], name, pin)
            elif action == "archive":
                profiles.archive(root, ACTIVE_PROFILE, row["id"], pin)
            else:
                profiles.restore(root, ACTIVE_PROFILE, row["id"], pin)
        dlg.notification("Profily", "Změna uložena.")
    except (OSError, ValueError):
        dlg.ok("Profily", "Změnu nelze provést. Zkontroluj název, PIN nebo počet profilů.")


def backup_profiles_dialog():
    from resources.lib import profile_backup
    dlg = xbmcgui.Dialog()
    root = _profile_root()
    if xbmc.Player().isPlaying():
        dlg.ok("Záloha profilů", "Nejprve ukonči přehrávání.")
        return
    try:
        state = profiles.load(root)
        if state["active"] != ACTIVE_PROFILE or profiles.is_child(state, ACTIVE_PROFILE):
            return
        pin = _pin_prompt() if "parent_pin" in state else None
        if "parent_pin" in state and pin is None:
            return
        with _parent_lock(root) as got:
            if not got or xbmc.Player().isPlaying():
                return
            profiles._admin_state(root, ACTIVE_PROFILE, pin)
            path = profile_backup.create(root, ADDON.getAddonInfo("version"))
        dlg.ok("Záloha profilů", "Záloha uložena do profile-backups:\n" + os.path.basename(path) +
               "\nObsahuje soukromou historii a ověřovací údaje PINu. Nesdílej ji. Obnova je ruční při vypnutém Kodi; viz nápověda.")
    except (OSError, ValueError):
        dlg.ok("Záloha profilů", "Zálohu nelze vytvořit. Zkontroluj PIN, data a volné místo. Původní data zůstala zachována.")


def _choose_child(state):
    rows = [r for r in state["profiles"] if r.get("child")]
    if not rows:
        xbmcgui.Dialog().ok("Dětské kino", "Nejprve vytvoř dětský profil v Rodinných profilech.")
        return None
    choice = xbmcgui.Dialog().select("Dětský profil", [r["name"] for r in rows])
    return rows[choice]["id"] if 0 <= choice < len(rows) else None


def _parent_lock(root):
    from resources.lib.news_lock import locked
    return locked(os.path.join(root, ".profile-change.lock"))


def create_child_dialog():
    dlg = xbmcgui.Dialog()
    if xbmc.Player().isPlaying():
        dlg.ok("Dětské kino", "Nejprve ukonči přehrávání.")
        return False
    root = _profile_root()
    try:
        state = profiles.load(root)
        if state["active"] != ACTIVE_PROFILE or profiles.is_child(state, ACTIVE_PROFILE):
            return False
        keyboard = xbmc.Keyboard("", "Jméno dětského profilu")
        keyboard.doModal()
        if not keyboard.isConfirmed():
            return False
        pin = _pin_prompt("Zadej rodičovský PIN (6 číslic)" if "parent_pin" in state
                          else "Vytvoř rodičovský PIN (6 číslic)")
        if pin is None:
            return False
        if "parent_pin" not in state:
            if not parental.valid_pin(pin) or _pin_prompt("Zopakuj PIN (6 číslic)") != pin:
                dlg.ok("Dětské kino", "PINy se musí shodovat a obsahovat šest číslic.")
                return False
        with _parent_lock(root) as got:
            if not got or xbmc.Player().isPlaying():
                return False
            profiles.create(root, keyboard.getText(), ACTIVE_PROFILE, child=True, pin=pin)
        dlg.ok("Dětské kino", "Profil vytvořen. V dospělém profilu nejprve schval konkrétní zkontrolované soubory pomocí kontextové nabídky výsledků.")
        # Stay in the adult profile so that it can fill the new child's library.
        return False
    except (OSError, ValueError):
        dlg.ok("Dětské kino", "Profil nelze vytvořit. Zkontroluj název a PIN.")
        return False


def approve_child_file(params):
    dlg = xbmcgui.Dialog()
    root = _profile_root()
    try:
        if not parental.source_allowed(params.get("src")):
            raise ValueError("Unsupported source")
        state = profiles.load(root)
        child = _choose_child(state)
        if child is None:
            return
        if not dlg.yesno("Schválení konkrétního souboru",
                         "Potvrď, že jsi tento soubor osobně zkontroloval a je vhodný pro dítě. Název ani katalogový rating obsah souboru nezaručují.\n\n" + params.get("name", "")[:250]):
            return
        pin = _pin_prompt()
        if pin is None:
            return
        with _parent_lock(root) as got:
            if not got:
                raise ValueError("Busy")
            profiles.add_approval(root, ACTIVE_PROFILE, child, params.get("name", ""), params["src"], pin)
        dlg.notification("Dětské kino", "Soubor schválen.")
    except (OSError, ValueError, KeyError):
        dlg.ok("Dětské kino", "Soubor nelze schválit. Ověř PIN a aktivní profil.")


def manage_child_files():
    dlg = xbmcgui.Dialog()
    root = _profile_root()
    try:
        child = _choose_child(profiles.load(root))
        if child is None:
            return
        rows = profiles.approvals(root, child)
        if not rows:
            dlg.ok("Dětské kino", "Profil zatím nemá schválené soubory.")
            return
        choice = dlg.select("Odebrat schválený soubor", [r["name"] for r in rows])
        if not 0 <= choice < len(rows) or not dlg.yesno("Dětské kino", "Odebrat vybraný soubor?"):
            return
        pin = _pin_prompt()
        if pin is None:
            return
        with _parent_lock(root) as got:
            if not got:
                raise ValueError("Busy")
            profiles.remove_approval(root, ACTIVE_PROFILE, child, rows[choice]["id"], pin)
        dlg.notification("Dětské kino", "Soubor odebrán.")
    except (OSError, ValueError):
        dlg.ok("Dětské kino", "Změnu nelze uložit. Ověř PIN.")


def show_child_home():
    try:
        rows = profiles.approvals(_profile_root(), ACTIVE_PROFILE)
    except (OSError, ValueError):
        rows = []
    progress = {r.get("src"): r for r in load_progress() if isinstance(r, dict)}
    if not rows:
        add_folder("Zatím žádné schválené pořady – požádej rodiče", action="home")
    for row in rows:
        position = _safe_history_seconds(progress.get(row["src"], {}).get("position", 0))
        label = row["name"] + (" [COLOR FFFFD54F]· Pokračovat[/COLOR]" if position > 5 else "")
        li = xbmcgui.ListItem(label=_marked(label,row))
        li.setProperty("IsPlayable", "true")
        xbmcplugin.addDirectoryItem(HANDLE, url_for(action="kids_play", approved=row["id"]), li, False)
    add_folder("Rodičovský režim – zadat PIN", action="kids_exit")
    xbmcplugin.setContent(HANDLE, "videos")


def exit_child():
    dlg = xbmcgui.Dialog()
    root = _profile_root()
    if xbmc.Player().isPlaying():
        dlg.ok("Dětské kino", "Nejprve ukonči přehrávání.")
        return False
    try:
        state = profiles.load(root)
        rows = [r for r in state["profiles"] if not r.get("child")]
        choice = dlg.select("Rodičovský profil", [r["name"] for r in rows])
        if not 0 <= choice < len(rows):
            return False
        pin = _pin_prompt()
        if pin is None:
            return False
        with _parent_lock(root) as got:
            if not got or xbmc.Player().isPlaying():
                return False
            profiles.switch(root, rows[choice]["id"], ACTIVE_PROFILE, pin=pin)
        return True
    except (OSError, ValueError):
        dlg.ok("Dětské kino", "PIN je nesprávný nebo je přístup dočasně uzamčen.")
        return False


def offline_dispatch(action, params):
    # This route accepts no path or source URL from the plugin query.
    # Require explicit viewer even for the original profile; never allow children.
    root = _profile_root()
    viewer = ACTIVE_PROFILE
    def current():
        try:
            state = profiles.load(root)
            return state["active"] == viewer and not profiles.is_child(state, viewer)
        except (OSError, ValueError):
            return False
    if params.get("_viewer") != viewer or not current():
        if action == "offline_play":
            xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
            return None
        return False
    try:
        from resources.lib.offline_ui import OfflineUI, OfflineStore, OfflineQueue, OfflineLibrary
        directory = profiles.directory(root, viewer)
        store = OfflineStore(os.path.join(directory, "offline-index.json"), root)
        queue = OfflineQueue(os.path.join(os.path.dirname(store.manifest_path), "offline-queue.json"), store)
        library = OfflineLibrary(os.path.join(os.path.dirname(store.manifest_path), "offline-library.json"), store, profile_id=viewer)
        return OfflineUI(HANDLE, url_for, add_folder, add_info, set_info, store, root, current, queue, library).dispatch(action, params)
    except Exception as exc:
        xbmc.log("Hlemist.kino offline init: " + type(exc).__name__, xbmc.LOGWARNING)
        xbmcgui.Dialog().ok("Offline", "Offline knihovnu se nepodařilo načíst. Data nebyla změněna.")
        if action == "offline_play":
            xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
            return None
        return False


def child_dispatch(params):
    action = params.get("action", "")
    # Explicit allowlist is checked before all normal routes, including direct play.
    if not parental.child_route(action) or not profiles.route_allowed(ACTIVE_PROFILE, params.get("_viewer"), action):
        if action in ("play", "kids_play", "offline_play", "radio_play", "ambient_play"):
            xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
        elif HANDLE >= 0:
            xbmcplugin.endOfDirectory(HANDLE, succeeded=False, cacheToDisc=False)
        return
    if action == "kids_play":
        try:
            approved = profiles.approved_play(_profile_root(), ACTIVE_PROFILE, params.get("approved"))
            approved["_approval_id"] = params.get("approved")
        except (OSError, ValueError):
            xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
            return
        play_item(approved, child=True)
    elif action == "kids_exit":
        xbmcplugin.endOfDirectory(HANDLE, cacheToDisc=False)
        if exit_child():
            open_profile_home()
    else:
        show_child_home()
        xbmcplugin.endOfDirectory(HANDLE, cacheToDisc=False)


def _return_after_action(action, params):
    section = params.get("section", "movies")
    if action == "clear_search_history":
        return dict(action="search_menu", section=section)
    if action == "az" and params.get("mode") in ("refresh", "pause"):
        return dict(action="az", section=section)
    if action in ("available_news", "language_news") and params.get("refresh") == "1":
        return dict(action=action, section=section,
                    **{k:params[k] for k in ("lang", "news_filter") if k in params})


def main():
    global ACTIVE_PROFILE, _view_snapshot
    _view_snapshot = None
    ok = True
    params = dict(urllib.parse.parse_qsl(sys.argv[2][1:]))
    action = params.get("action", "")
    try:
        state = profiles.load(_profile_root())
        ACTIVE_PROFILE = state["active"]
        child = profiles.is_child(state, ACTIVE_PROFILE)
    except (OSError, ValueError):
        xbmcgui.Dialog().ok("Profily", "Nastavení profilů nelze načíst. Osobní data nebyla změněna.")
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
        return
    if child:
        child_dispatch(params)
        return
    if not profiles.route_allowed(ACTIVE_PROFILE, params.get("_viewer"), action):
        if action in ("play", "offline_play", "radio_play", "ambient_play"):
            xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
        else:
            xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
        xbmcgui.Dialog().notification("Profily", "Nabídka patří jinému profilu. Otevři hlavní menu.")
        return
    if action in ("offline_menu", "offline_export", "offline_auto", "offline_list", "offline_download", "offline_storage", "offline_space", "offline_play", "offline_remove", "offline_jobs", "offline_job", "offline_job_control", "offline_metadata"):
        result = offline_dispatch(action, params)
        if result is None:
            return
        ok = bool(result)
    elif action in ("radio", "radio_play", "relax", "ambient_play", "relax_loop"):
        from resources.lib import ambient
        result = ambient.dispatch(params, HANDLE, url_for, add_folder, ACTIVE_PROFILE, _profile_root())
        if result is None:
            return
        ok = result
    elif action == "kids_create":
        xbmcplugin.endOfDirectory(HANDLE, cacheToDisc=False)
        create_child_dialog()
        xbmc.executebuiltin("Container.Refresh")
        return
    elif action == "intro_edit":
        edit_intro_marker(params)
        return
    elif action == "intro_skip":
        skip_marked_intro()
        return
    elif action == "profile_admin":
        xbmcplugin.endOfDirectory(HANDLE, cacheToDisc=False)
        profile_admin_dialog()
        xbmc.executebuiltin("Container.Refresh")
        return
    elif action == "kids_approve":
        approve_child_file(params)
        return
    elif action == "kids_manage":
        xbmcplugin.endOfDirectory(HANDLE, cacheToDisc=False)
        manage_child_files()
        return
    elif action == "kids_play":
        xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
        return
    elif action == "profiles":
        show_profiles()
    elif action == "profile_manage":
        if manage_profiles_dialog():
            open_profile_home()
        return
    elif action in ("profile_switch", "profile_create"):
        xbmcplugin.endOfDirectory(HANDLE)
        change_profile(params, action == "profile_create")
        return
    elif action == "search":
        transition = params.get("next_transition") == "1"
        if transition:
            xbmc.log("Hlemist.kino next episode: selection route entered", xbmc.LOGINFO)
            ticket = params.pop("transition_id", "")
            if ticket:
                xbmcgui.Window(10000).setProperty("HK.NextEntered", ticket)
            params.pop("next_transition", None)
        if params.get("section") == "series" and params.get("files") != "1" and not params.get("season") and not params.get("episode") and not params.get("show_tmdb_id"):
            ok = show_series_search(params) is not False
        elif transition:
            try:
                show_search(params)
            except Exception as exc:
                xbmc.log("HK next search: " + type(exc).__name__, xbmc.LOGWARNING)
                episode_choices(params)
        else:
            show_search(params)
    elif action == "movie_search":
        ok = show_movie_search(params) is not False
    elif action == "series_search":
        ok = show_series_search(params) is not False
    elif action == "tv_seasons":
        ok = show_tv_seasons(params) is not False
    elif action == "tv_episodes":
        ok = show_tv_episodes(params) is not False
    elif action == "search_menu":
        search_menu(params.get("section", "movies"))
    elif action == "clear_search_history":
        section = params.get("section", "movies")
        if xbmcgui.Dialog().yesno("Historie", "Vymazat historii hledání v této sekci?"):
            try:
                profile_rows.edit(_hist_path(),lambda rows:[i for i in rows if i.get("section") != section])
            except (OSError,ValueError,RecursionError):
                xbmcgui.Dialog().ok("Historie", "Historii nelze bezpečně změnit.")
        search_menu(section)
    elif action == "completed":
        show_watched(params.get("section", "movies"), completed=True)
    elif action == "search_prompt":
        xbmcplugin.endOfDirectory(HANDLE)
        search_prompt(params.get("section", "movies"))
        return
    elif action == "mylist":
        show_mylist(params.get("section", "movies"))
    elif action == "mylist_add":
        mylist_add(params)
        return
    elif action == "mylist_remove":
        mylist_remove(params)
        return
    elif action == "result_filter":
        xbmcplugin.endOfDirectory(HANDLE)
        result_filter(params)
        return
    elif action == "check_sources":
        check_sources()
        return
    elif action == "csfd_qr":
        show_csfd_qr(params)
        return
    elif action == "probe":
        probe_file(params)
        return
    elif action == "fastshare_top":
        ok = show_fastshare_top() is not False
    elif action == "subtitle_play":
        prepare_subtitle_play(params)
        return
    elif action == "play":
        play_item(params)
        return
    elif action == "continue":
        show_continue(params.get("section", "movies"))
    elif action == "viewing_action":
        viewing_action(params)
        return
    elif action == "mark_watched":
        mark_progress_watched(params.get("src", ""))
        return
    elif action == "watched":
        show_watched(params.get("section", "movies"))
    elif action == "history":
        show_history(params.get("section", "movies"))
    elif action == "newgenres":
        show_new_genres(params.get("section", "movies"), params.get("news_filter") == "1")
    elif action == "filter_prompt":
        xbmcplugin.endOfDirectory(HANDLE)
        filter_prompt(params.get("section", "movies"),params)
        return
    elif action == "genres":
        show_genres(params.get("section", "movies"))
    elif action == "catalog_notice" and params.get("section") in ("movies", "series", "music"):
        ok = (news_catalog(params) if params.get("news_filter") == "1" else show_catalog(params)) is not False
    elif action == "catalog_notice":
        section = SECTIONS.get(params.get("section"), {}).get("label", "Katalog")
        period = params.get("period", "")
        if period in ("csfd", "best_rated"):
            msg = "Žebříček TMDb je dostupný v sekci Filmy nebo Seriály."
        elif period == "genre":
            msg = "Katalog podle žánru (%s) zatím není připojen. Společné vyhledávání souborů je dostupné v nabídce Vyhledávání." % params.get("genre", "")
        else:
            when = "posledního týdne" if period == "week" else "posledního měsíce"
            msg = "Katalog novinek %s za %s zatím není připojen. Tato položka je připravená v nabídce, ale data zatím nejsou dostupná." % (section.lower(), when)
        xbmcgui.Dialog().ok("Hlemist.kino", msg)
        ok = False
    elif action in ("tvguide", "tv_replay"):
        from resources.lib import tvguide
        def past_item(label, title, plot, bid, channel, day):
            li = xbmcgui.ListItem(label=label)
            set_info(li, {"title":title,"plot":plot})
            xbmcplugin.addDirectoryItem(HANDLE, url_for(action="tv_replay",bid=bid,channel=channel,day=day),li,False)
        try:
            if action == "tv_replay":
                if not tvguide.replay(xbmc, params):
                    xbmcgui.Dialog().ok("TV program", "Poskytovatel nenabízí přehrání tohoto pořadu.")
                return
            tvguide.show(params, xbmc, _profile_root(), add_folder, add_info, past_item)
        except Exception as exc:
            xbmc.log("HK TV guide: " + type(exc).__name__, xbmc.LOGWARNING)
            if action == "tv_replay":
                xbmcgui.Dialog().ok("TV program", "Archiv TV služby Kodi není dostupný.")
                return
            # Expose only the exception class and a known HK module/line, not
            # external service URLs, credentials or arbitrary exception text.
            import traceback
            frames = traceback.extract_tb(exc.__traceback__)
            location = next(("%s:%d" % (os.path.basename(frame.filename), frame.lineno)
                             for frame in reversed(frames)
                             if os.path.basename(frame.filename) in ("default.py", "tvguide.py", "tv_stations.py", "menu_art.py")), "TV")
            diagnostic = "%s (%s)" % (type(exc).__name__, location)
            add_info("TV program: " + diagnostic, "Pošli tento údaj vývojáři. Zkus veřejný program nebo jinou skupinu. Pro archiv je potřeba PVR.")
            add_folder("Veřejný TV program", action="tvguide", channel="films", day="today", view="groups")
    elif action == "info":
        xbmcgui.Dialog().ok("Hlemist.kino", params.get("message", ""))
        ok = False
    elif action == "unavailable":
        xbmcgui.Dialog().ok("Hlemist.kino", "Výsledek byl nalezen, ale přehrávací odkaz zatím není zapojen.")
        ok = False
    elif action == "available_news":
        available_news(params.get("section","movies"), params.get("refresh")=="1", params.get("news_filter")=="1")
    elif action == "news_menu":
        if params.get("filters") == "1":
            news_menu(params.get("section", "movies"))
        else:
            ok = news_catalog(dict(section=params.get("section", "movies"), period="month"))
    elif action == "language_news":
        show_language_news(params.get("section", "movies"), params.get("lang", ""), params.get("refresh") == "1", params.get("news_filter") == "1")
    elif action == "local_catalog":
        local_catalog(params.get("section", "movies"))
    elif action == "theatre":
        add_folder("Cimrman", action="featured", mode="cimrman", section="movies")
        add_folder("Ostatní divadlo (ve vývoji)", action="theatre_other")
    elif action == "theatre_other":
        add_folder("Hledat představení", action="search_prompt", section="movies")
        from resources.lib.theatre import catalogue
        for title, alias, stage, actors, year, minutes in catalogue(_shared_path("theatre-v1.sqlite")):
            add_folder(title, action="search", section="movies", q=title, theatre_play="1", files="1")
        for scene in ("Divadlo Na zábradlí", "Divadlo na Vinohradech", "Divadlo Bez zábradlí",
                      "Divadlo Sklep", "Divadlo Semafor", "Divadlo Husa na provázku",
                      "Dejvické divadlo"):
            add_folder(scene, action="search", section="movies", q=scene, files="1")
    elif action == "my_cinema":
        my_cinema()
    elif action == "show_support":
        show_support()
        ok = False
    elif action == "show_help":
        show_help()
        ok = False
    elif action == "version_lifetime":
        show_version_lifetime()
        ok = False
    elif action == "check_addon_update":
        check_addon_update()
        ok = False
    elif action == "diagnostics_menu":
        diagnostics_menu()
    elif action == "christmas_menu":
        christmas_menu()
    elif action == "reality_menu":
        add_folder("České", action="featured", mode="reality_cz", section="series")
        add_folder("Ostatní", action="featured", mode="reality_other", section="series")
    elif action == "era_menu":
        era_menu(params.get("mode", ""), params.get("section", "movies"))
    elif action == "related":
        section = params.get("section", "movies")
        options = [("Obsazení a filmografie", "cast"), ("Podobné tituly", "similar")]
        if section == "movies":
            options.append(("Filmová kolekce", "collection"))
        for title, mode in options:
            add_folder(title, action="explore", mode=mode, section=section, source_id=params.get("source_id"))
    elif action == "themes":
        section = params.get("section", "movies")
        for mode, (title, _) in explore.THEMES.items():
            if mode == "animation":
                title = "Animované seriály" if section == "series" else "Animované filmy"
            add_folder(title, action="explore", mode=mode, section=section)
    elif action == "explore":
        ok = show_catalog(params) is not False
    elif action == "featured":
        ok = show_catalog({"section": params.get("section", "movies"),
                           "featured": params.get("mode", ""),
                           "page": params.get("page", "1"), "era": params.get("era", "")}) is not False
    elif action == "sport_numbers":
        sport_numbers(params)
    elif action == "sport":
        sport_menu()
    elif action == "sport_prompt":
        xbmcplugin.endOfDirectory(HANDLE)
        sport_prompt(params.get("kind", "ufc"))
        return
    elif action == "az":
        import sqlite3
        from types import SimpleNamespace
        from resources.lib import az_menu
        try:
            az_menu.show(SimpleNamespace(**globals()), params)
        except (ValueError, KeyError, OSError, sqlite3.Error):
            add_info("Katalog A–Z není dostupný", "Znovu otevřete nabídku v aktivním profilu.")
            ok = False
    elif action == "section":
        section_menu(params.get("section", "movies"))
    elif action == "setup_menu":
        if setup_wizard() == "profile_changed":
            xbmcplugin.endOfDirectory(HANDLE, cacheToDisc=False)
            open_profile_home()
            return
        diagnostics_menu()
    elif action == "settings":
        xbmcplugin.endOfDirectory(HANDLE)
        ADDON.openSettings()
        return
    else:
        if not action:
            try:
                from resources.lib.update_dialog import show_pending
                show_pending(xbmcvfs.translatePath(ADDON.getAddonInfo("profile")),
                             ADDON.getAddonInfo("version"), ADDON.getAddonInfo("path"))
            except Exception:
                xbmc.log("Hlemist.kino: update notice unavailable", xbmc.LOGWARNING)
        if not action and not setup_seen():
            add_folder("Začínáme – průvodce nastavením", action="setup_menu")
        name = next(row["name"] for row in profiles.load(_profile_root())["profiles"] if row["id"] == ACTIVE_PROFILE)
        add_folder("Profil: " + name, action="profiles")
        add_folder("Filmy", action="section", section="movies")
        add_folder("Seriály", action="section", section="series")
        add_folder("A–Z", action="az")
        add_folder("SPORT – UFC, Oktagon, Box", action="sport")
        add_folder("Relax", action="relax")
        add_folder("České divadlo", action="theatre")
        add_folder("Moje kino", action="my_cinema")
        add_folder("Právě se stahuje", action="fastshare_top")
        add_folder("TV program · 5 dní zpět / 14 dní dopředu", action="tvguide", channel="films", day="today", view="groups")
        add_folder("Stažené filmy a seriály / Offline", action="offline_menu")
        add_folder("Nastavení a diagnostika", action="diagnostics_menu")
    xbmcplugin.endOfDirectory(HANDLE, succeeded=ok, cacheToDisc=False)
    if ok:
        target = _return_after_action(action, params)
        if target:
            xbmc.executebuiltin("Container.Update(%s,replace)" % url_for(**target))


if __name__ == "__main__":
    try:
        from resources.lib.lifecycle import prepare
        prepare(xbmcvfs.translatePath(ADDON.getAddonInfo("profile")), ADDON.getAddonInfo("version"))
    except Exception:
        xbmc.log("Hlemist.kino: lifecycle preparation failed", xbmc.LOGWARNING)
        if len(sys.argv) < 3 or sys.argv[2] in ("", "?"):
            xbmcgui.Dialog().notification("Hlemist.kino", "Automatickou zálohu se nepodařilo vytvořit. Zkontroluj zálohy profilů.", xbmcgui.NOTIFICATION_WARNING, 5000)
    from resources.lib.maintenance import is_paused
    entry_action = dict(urllib.parse.parse_qsl(sys.argv[2][1:] if len(sys.argv) > 2 else "")).get("action", "")
    if entry_action not in ("offline_menu", "offline_export", "offline_auto", "offline_list", "offline_download", "offline_storage", "offline_space", "offline_play", "offline_remove", "offline_jobs", "offline_job", "offline_job_control", "offline_metadata") and is_paused():
        xbmcgui.Dialog().ok("Hlemist.kino", "Provoz doplňku je dočasně pozastaven. Zkuste to později.")
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
    else:
        main()
