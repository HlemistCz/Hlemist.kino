"""Kodi front-end for private, user-authorised offline video copies.

No provider links, credentials, DRM, streaming manifests or media scraping.
Everything in the library is looked up by an ID within the active HK profile.
"""
import os
import urllib.parse
import xbmc
import xbmcgui
import xbmcplugin
import xbmcvfs

from .offline_store import OfflineStore, OfflineError, DownloadCancelled

ACTIONS = frozenset(("offline_menu", "offline_list", "offline_download",
                     "offline_storage", "offline_space", "offline_play", "offline_remove"))
TITLE = "Hlemist.kino | Offline"
VIDEO_MASK = ".mp4|.mkv|.avi|.mov|.webm|.m4v|.mpg|.mpeg|.ts"


def _clean(value):
    return "".join(c for c in str(value or "") if c.isprintable()).replace("[", "(").replace("]", ")").strip()


def _size(n):
    n = float(max(0, n))
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if n < 1024 or unit == "TiB":
            return "%.1f %s" % (n, unit)
        n /= 1024


class OfflineUI:
    def __init__(self, handle, url_for, add_folder, add_info, set_info, store, default_storage, is_current):
        self.handle = handle
        self.url_for = url_for
        self.add_folder = add_folder
        self.add_info = add_info
        self.set_info = set_info
        self.store = store
        self.default_storage = default_storage
        self.is_current = is_current
        self.dialog = xbmcgui.Dialog()

    def _item(self, label, action, **params):
        li = xbmcgui.ListItem(label=label)
        li.setProperty("IsPlayable", "false")
        xbmcplugin.addDirectoryItem(self.handle, self.url_for(action=action, **params), li, False)

    def menu(self):
        self.add_folder("Stažené filmy", action="offline_list", kind="movies")
        self.add_folder("Stažené seriály", action="offline_list", kind="series")
        self._item("Stáhnout oprávněné video z přímého odkazu", "offline_download", source="url")
        self._item("Zkopírovat vlastní video ze souboru", "offline_download", source="file")
        self._item("Vybrat úložiště (interní / USB)", "offline_storage")
        self._item("Aktuální úložiště a volné místo", "offline_space")
        self.add_info("Offline sledování: pouze vlastní nebo oprávněný obsah",
                      "Přímé video soubory bez DRM, nebo vlastní místní video. "
                      "Položky providerů se nestahují automaticky. Stahování probíhá v popředí a lze je zrušit.")
        self.add_folder("⌂ Návrat do menu", action="home")
        return True

    def list(self, params):
        kind = params.get("kind")
        if kind not in ("movies", "series"):
            return self.menu()
        rows = self.store.entries(kind)
        selected_show = params.get("show")
        selected_season = params.get("season")
        if kind == "series" and selected_show is None:
            for show in sorted({row.get("series_title") or row["title"] for row in rows}, key=str.casefold):
                self.add_folder(_clean(show), action="offline_list", kind="series", show=show)
            xbmcplugin.setContent(self.handle, "tvshows")
        elif kind == "series" and selected_season is None:
            for season in sorted({int(row.get("season", 0)) for row in rows
                                  if (row.get("series_title") or row["title"]) == selected_show}):
                self.add_folder("Řada %d" % season, action="offline_list", kind="series",
                                show=selected_show, season=str(season))
            self.add_folder("« Stažené seriály", action="offline_list", kind="series")
            xbmcplugin.setContent(self.handle, "seasons")
        else:
            if kind == "series":
                rows = [r for r in rows if (r.get("series_title") or r["title"]) == selected_show
                        and str(r.get("season", 0)) == selected_season]
                rows.sort(key=lambda r: (int(r.get("episode", 0)), r["title"].casefold()))
            else:
                rows.sort(key=lambda r: r["title"].casefold())
            for row in rows:
                self._video_item(row, kind)
            if kind == "series":
                self.add_folder("« Řady seriálu", action="offline_list", kind="series", show=selected_show)
            xbmcplugin.setContent(self.handle, "movies" if kind == "movies" else "episodes")
        if not rows:
            self.add_info("Zatím žádná stažená videa", "V nabídce Offline přidej vlastní video nebo oprávněný přímý odkaz.")
        self.add_folder("« Offline", action="offline_menu")
        return True

    def _video_item(self, row, kind):
        name = _clean(row["title"])
        if kind == "series":
            name = "%02d×%02d %s" % (int(row.get("season", 0)), int(row.get("episode", 0)), name)
        available = bool(row.get("available"))
        label = name + ("  ·  " + _size(row["size"]) if available else "  [úložiště nedostupné]")
        item = xbmcgui.ListItem(label=label)
        self.set_info(item, {"title": name, "mediatype": "movie" if kind == "movies" else "episode",
                             "plot": "Uložené video pro přehrávání offline."})
        item.setProperty("IsPlayable", "true" if available else "false")
        item.addContextMenuItems([("Odstranit stažené video",
                                   "RunPlugin(%s)" % self.url_for(action="offline_remove", id=row["id"]))])
        route = self.url_for(action="offline_play", id=row["id"])
        # Unavailable files are displayed, never attempted as direct paths.
        xbmcplugin.addDirectoryItem(self.handle, route, item, False)

    def storage(self):
        select = self.dialog.select(TITLE, ["Výchozí interní úložiště HK",
                                            "Vybrat existující místní složku / USB"])
        if select < 0:
            return
        if select == 0:
            target = self.default_storage
        elif select == 1:
            raw = self.dialog.browseSingle(0, "Vyber zapisovatelnou složku nebo USB", "")
            if not raw:
                return
            target = xbmcvfs.translatePath(raw)
        else:
            return
        if not self.is_current():
            return
        self.store.set_storage(target)
        self.dialog.ok(TITLE, "Úložiště nastaveno.\nVolné místo: " + _size(self.store.free_bytes()) +
                       "\nDříve stažená videa zůstávají na svém místě.")

    def space(self):
        self.dialog.ok(TITLE, "Úložiště: %s\nVolné místo: %s" %
                       (self.store.storage(), _size(self.store.free_bytes())))

    def download(self, source_kind):
        if source_kind not in ("file", "url") or not self.is_current():
            return
        if not self.dialog.yesno(TITLE, "Potvrzuješ, že máš právo video zkopírovat pro offline sledování? "
                                 "Stahují se pouze vlastní nebo výslovně povolené soubory bez DRM."):
            return
        if source_kind == "file":
            raw = self.dialog.browseSingle(1, "Vyber vlastní video", "", VIDEO_MASK)
            if not raw:
                return
            source = xbmcvfs.translatePath(raw)
            suggested = os.path.splitext(os.path.basename(source))[0]
        else:
            source = self.dialog.input("Přímý HTTP(S) odkaz na oprávněné video").strip()
            if not source:
                return
            try:
                suggested = os.path.splitext(os.path.basename(urllib.parse.unquote(urllib.parse.urlsplit(source).path)))[0]
            except ValueError:
                raise OfflineError("Neplatný přímý odkaz.")
        choice = self.dialog.select("Druh videa", ["Film", "Epizoda seriálu"])
        if choice not in (0, 1):
            return
        kind = "movies" if choice == 0 else "series"
        title = _clean(self.dialog.input("Název filmu" if choice == 0 else "Název epizody", _clean(suggested)[:120]))
        if not title:
            return
        metadata = {}
        if kind == "series":
            show = _clean(self.dialog.input("Název seriálu"))
            if not show:
                return
            season = self.dialog.numeric(0, "Číslo řady (0 = speciály)", "1")
            episode = self.dialog.numeric(0, "Číslo epizody", "1")
            if season == "" or episode == "":
                return
            try:
                season, episode = int(season), int(episode)
                if not 0 <= season <= 9999 or not 1 <= episode <= 9999:
                    raise ValueError()
            except ValueError:
                raise OfflineError("Neplatné číslo řady nebo epizody.")
            metadata = dict(series_title=show, season=season, episode=episode)
        if not self.is_current():
            return
        progress = xbmcgui.DialogProgress()
        monitor = xbmc.Monitor()
        try:
            progress.create(TITLE, "Připravuji kopírování videa…")
            def update(done, total):
                if progress.iscanceled() or monitor.abortRequested() or not self.is_current():
                    return False
                pct = min(100, max(0, done * 100 // total)) if total else 0
                progress.update(pct, "%s\n%s / %s" % (_clean(title), _size(done), _size(total)))
                return True
            if not update(0, 0):
                return
            self.store.download(source, title, kind, progress=update, **metadata)
        finally:
            progress.close()
        self.dialog.notification(TITLE, "Video je uloženo. Najdeš ho ve Stažených.")

    def play(self, identity):
        entry = self.store.get(identity) if self.is_current() else None
        if not entry or not entry.get("available"):
            xbmcplugin.setResolvedUrl(self.handle, False, xbmcgui.ListItem())
            self.dialog.ok(TITLE, "Video není dostupné. Zkontroluj připojení USB nebo soubor.")
            return
        li = xbmcgui.ListItem(path=entry["path"])
        xbmcplugin.setResolvedUrl(self.handle, True, li)

    def remove(self, identity):
        entry = self.store.get(identity) if self.is_current() else None
        if not entry:
            self.dialog.ok(TITLE, "Položka v tomto profilu neexistuje.")
            return
        if not entry.get("available"):
            self.dialog.ok(TITLE, "Připoj odpovídající úložiště. Soubor ani záznam nebyl odstraněn.")
            return
        if self.dialog.yesno(TITLE, "Opravdu odstranit uloženou kopii „%s“? Původní zdroj se nesmaže." % _clean(entry["title"])):
            if self.is_current() and self.store.remove(identity):
                xbmc.executebuiltin("Container.Refresh")

    def dispatch(self, action, params):
        """True/False = directory result; None = command or resolved URL."""
        try:
            if not self.is_current():
                if action == "offline_play":
                    xbmcplugin.setResolvedUrl(self.handle, False, xbmcgui.ListItem())
                    return None
                return False
            if action == "offline_menu":
                return self.menu()
            if action == "offline_list":
                return self.list(params)
            if action == "offline_storage":
                self.storage()
            elif action == "offline_space":
                self.space()
            elif action == "offline_download":
                self.download(params.get("source"))
            elif action == "offline_play":
                self.play(params.get("id"))
            elif action == "offline_remove":
                self.remove(params.get("id"))
            return None
        except DownloadCancelled:
            self.dialog.notification(TITLE, "Stahování bylo zrušeno. Neúplný soubor není v seznamu.")
            return None
        except OfflineError as exc:
            self.dialog.ok(TITLE, str(exc))
        except Exception as exc:
            # Paths, direct URLs and credentials must never reach the Kodi log.
            xbmc.log("Hlemist.kino offline: " + type(exc).__name__, xbmc.LOGWARNING)
            self.dialog.ok(TITLE, "Operaci se nepodařilo dokončit. Zkontroluj úložiště nebo video.")
        if action == "offline_play":
            xbmcplugin.setResolvedUrl(self.handle, False, xbmcgui.ListItem())
            return None
        return False if action in ("offline_menu", "offline_list") else None
