"""Kodi front-end for private, user-authorised offline video copies.

No provider links, credentials, DRM, streaming manifests or media scraping.
Everything in the library is looked up by an ID within the active HK profile.
"""
import os
import shutil
import urllib.parse
import xbmc
import xbmcgui
import xbmcplugin
import xbmcvfs

from .offline_store import OfflineStore, OfflineError, DownloadCancelled
from .offline_queue import OfflineQueue
from .offline_library import OfflineLibrary

ACTIONS = frozenset(("offline_menu", "offline_export", "offline_auto", "offline_list", "offline_download",
                     "offline_storage", "offline_space", "offline_play", "offline_remove",
                     "offline_jobs", "offline_job", "offline_job_control", "offline_metadata"))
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
    def __init__(self, handle, url_for, add_folder, add_info, set_info, store, default_storage, is_current, queue, library):
        self.handle = handle
        self.url_for = url_for
        self.add_folder = add_folder
        self.add_info = add_info
        self.set_info = set_info
        self.store = store
        self.default_storage = default_storage
        self.is_current = is_current
        self.queue = queue
        self.library = library
        self.dialog = xbmcgui.Dialog()

    def _item(self, label, action, **params):
        li = xbmcgui.ListItem(label=label)
        from . import menu_art
        menu_art.apply(li, label, {"action": action})
        li.setProperty("IsPlayable", "false")
        xbmcplugin.addDirectoryItem(self.handle, self.url_for(action=action, **params), li, False)

    def menu(self):
        self.add_folder("Stažené filmy", action="offline_list", kind="movies")
        self.add_folder("Stažené seriály", action="offline_list", kind="series")
        self.add_folder("Fronta stahování", action="offline_jobs")
        self._item("Stáhnout oprávněné video z přímého odkazu", "offline_download", source="url")
        self._item("Zkopírovat vlastní video ze souboru", "offline_download", source="file")
        self._item("Vybrat úložiště (interní / USB)", "offline_storage")
        self._item("Exportovat do knihovny Kodi", "offline_export")
        from . import auto_export
        active = auto_export.enabled(os.path.dirname(self.store.manifest_path))
        self._item(("Vypnout" if active else "Zapnout") + " automatické doplňování knihovny Kodi", "offline_auto")
        self._item("Aktuální úložiště a volné místo", "offline_space")
        self.add_info("Offline sledování: pouze vlastní nebo oprávněný obsah",
                      "Přímé video soubory bez DRM, nebo vlastní místní video. "
                      "Položky providerů se nestahují automaticky. Přenos probíhá na pozadí a lze jej spravovat ve frontě.")
        self.add_folder("⌂ Návrat do menu", action="home")
        return True

    def auto_library(self):
        from . import auto_export
        directory = os.path.dirname(self.store.manifest_path)
        if not auto_export.enabled(directory):
            if not self.dialog.yesno(TITLE, "Automaticky přidávat stažená videa tohoto profilu? "
                    "Nejdřív proveď ruční export a přidej obě složky do Kodi. "
                    "Názvy a popisy uvidí i děti ve stejném profilu Kodi."):
                return
        if self.is_current():
            on = auto_export.toggle(directory)
            self.dialog.ok(TITLE, "Zapnuto pro přidané zdroje HK. Při přehrávání doplňování počká."
                           if on else "Vypnuto. Dosavadní odkazy zůstávají.")
            xbmc.executebuiltin("Container.Refresh")

    def export_library(self):
        from . import kodi_export
        if not self.dialog.yesno(TITLE,
                "Exportovat dostupná videa tohoto profilu? Názvy a popisy uvidí všichni "
                "uživatelé stejného profilu Kodi, včetně dětí. Přehrání vyžaduje původní profil HK. "
                "Videa se nekopírují. Staré odkazy zůstanou."):
            return
        if not self.is_current():
            return
        root = xbmcvfs.translatePath("special://profile/")
        if not root or not os.path.isabs(root):
            raise OfflineError("Složka profilu Kodi není dostupná.")
        count, skipped = kodi_export.export(root, self.store.entries(), self.library, self.is_current)
        base = "special://profile/" + kodi_export.folder(self.library.profile_id) + "/"
        self.dialog.ok(TITLE, "Exportováno %d, nedostupných %d.\n"
                       "Ve Videa → Soubory přidej dva zdroje s místními informacemi.\n"
                       "%sFilmy/\n%sSerialy/\nPak aktualizuj knihovnu Kodi." % (count, skipped, base, base))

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
        meta = self.library.metadata(row["id"])
        name = _clean(meta.get("title") or row["title"])
        if kind == "series":
            name = "%02d×%02d %s" % (int(row.get("season", 0)), int(row.get("episode", 0)), name)
        available = bool(row.get("available"))
        pos, total = self.library.position(row["id"])
        resume = "  ▶ Rozkoukáno %d %%" % min(99, int(pos * 100 / total)) if total > 0 and pos > 0 else ""
        if self.library.finished(row["id"]) is True:
            resume = "  [COLOR yellow]✓ Zhlédnuto[/COLOR]"
        label = name + ("  ·  " + _size(row["size"]) if available else "  [úložiště nedostupné]") + resume
        item = xbmcgui.ListItem(label=label)
        info = {"title": name, "mediatype": "movie" if kind == "movies" else "episode",
                "plot": meta.get("plot") or "Uložené video pro přehrávání offline."}
        if meta.get("year"):
            info["year"] = meta["year"]
        if kind == "series":
            info.update(season=row.get("season",0), episode=row.get("episode",0))
        self.set_info(item, info)
        poster=meta.get("poster") or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))),"icon.png")
        item.setArt({"poster":poster,"thumb":poster})
        if kind=="series":
            try:
                tag=item.getVideoInfoTag()
                tag.setSeason(int(row.get("season",0)));tag.setEpisode(int(row.get("episode",0)))
                tag.setTvShowTitle(_clean(row.get("series_title")))
            except Exception:
                pass
        if pos > 0 and total > 0:
            try:
                item.getVideoInfoTag().setResumePoint(float(pos), float(total))
            except Exception:
                pass
        item.setProperty("IsPlayable", "true" if available else "false")
        item.addContextMenuItems([
            ("Upravit detail a vlastní plakát", "RunPlugin(%s)" % self.url_for(action="offline_metadata",id=row["id"])),
            ("Odstranit stažené video", "RunPlugin(%s)" % self.url_for(action="offline_remove", id=row["id"]))])
        route = self.url_for(action="offline_play", id=row["id"])
        xbmcplugin.addDirectoryItem(self.handle, route, item, False)

    @staticmethod
    def _job_text(job):
        state = {"queued":"Čeká", "retry":"Čeká na opakování", "paused":"Pozastaveno",
                 "running":"Stahování", "completed":"Hotovo", "failed":"Chyba",
                 "cancelled":"Zrušeno"}.get(job.get("state"),"Neznámý stav")
        done = max(0, job.get("done") or 0)
        total = max(0, job.get("total") or 0)
        speed = max(0, job.get("speed") or 0)
        eta = job.get("eta")
        pct = "%d %%" % min(100, int(done*100/total)) if total else "?"
        size = "%s / %s" % (_size(done), _size(total)) if total else _size(done)
        extra = (" · " + _size(speed) + "/s") if speed > 0 else ""
        if isinstance(eta,(int,float)) and eta >= 0 and speed > 0:
            m,sec=divmod(int(eta),60)
            extra+=" · zbývá %d:%02d" % (m,sec)
        if job.get("restart_only") and job.get("state") not in ("completed", "cancelled"):
            extra += " · Po přerušení se bude stahovat od začátku"
        return "%s · %s · %s%s" % (state,pct,size,extra)

    def jobs(self):
        rows = self.queue.jobs()
        self.add_folder("↻ Obnovit přehled fronty", action="offline_jobs")
        if not rows:
            self.add_info("Fronta je prázdná", "Přidej vlastní video nebo oprávněný přímý odkaz.")
        for job in rows:
            text = self._job_text(job)
            item = xbmcgui.ListItem(label=_clean(job["title"]) + "  |  " + text)
            item.setProperty("IsPlayable","false")
            self.set_info(item,{"title":_clean(job["title"]), "plot":text + ("\n" + _clean(job.get("error")) if job.get("error") else "")})
            actions = self._job_actions(job.get("state"))
            labels = {"pause":"Pozastavit", "resume":"Pokračovat", "cancel":"Zrušit přenos", "retry":"Opakovat"}
            item.addContextMenuItems([(labels[op], "RunPlugin(%s)" % self.url_for(action="offline_job_control",id=job["id"],op=op)) for op in actions])
            xbmcplugin.addDirectoryItem(self.handle,self.url_for(action="offline_job",id=job["id"]),item,False)
        self.add_folder("« Offline", action="offline_menu")
        return True

    @staticmethod
    def _job_actions(state):
        if state in ("queued","running"):
            return ("pause","cancel")
        if state == "retry":
            return ("retry","pause","cancel")
        if state == "paused":
            return ("resume","cancel")
        if state == "failed":
            return ("retry","cancel")
        return ()

    def job_control(self, identity, op):
        job = next((j for j in self.queue.jobs() if j["id"]==identity),None)
        if not job or op not in self._job_actions(job.get("state")):
            return
        if op == "cancel" and not self.dialog.yesno(TITLE,"Zrušit přenos a odstranit nedokončenou kopii?"):
            return
        if not self.is_current():
            return
        if getattr(self.queue,op)(identity):
            xbmc.executebuiltin("Container.Refresh")

    def job(self,identity):
        job = next((j for j in self.queue.jobs() if j["id"]==identity),None)
        if not job:
            return
        labels = {"pause":"Pozastavit","resume":"Pokračovat","cancel":"Zrušit přenos","retry":"Opakovat"}
        ops = self._job_actions(job.get("state"))
        options = ["Zobrazit živý průběh (zavřením stahování pokračuje)"] + [labels[x] for x in ops]
        choice = self.dialog.select(self._job_text(job),options)
        if choice == 0:
            self.monitor_job(identity)
        elif 1 <= choice <= len(ops):
            self.job_control(identity,ops[choice-1])

    def monitor_job(self,identity):
        progress=xbmcgui.DialogProgress()
        monitor=xbmc.Monitor()
        try:
            progress.create(TITLE,"Načítám stav fronty…")
            while self.is_current() and not progress.iscanceled() and not monitor.abortRequested():
                job=next((j for j in self.queue.jobs() if j["id"]==identity),None)
                if job is None: break
                total=job.get("total") or 0; done=job.get("done") or 0
                pct=min(100,max(0,int(done*100/total))) if total else 0
                progress.update(pct,_clean(job["title"])+"\n"+self._job_text(job)+
                                "\nZavřením okna přenos nezrušíš.")
                if job.get("state") in ("completed","failed","cancelled","paused"): break
                if monitor.waitForAbort(0.5): break
        finally:
            progress.close()
        if self.is_current():
            xbmc.executebuiltin("Container.Refresh")

    def metadata(self,identity):
        entry=self.store.get(identity)
        if not entry or not self.is_current():
            return
        current=self.library.metadata(identity)
        choice=self.dialog.select("Upravit offline detail",["Název","Rok","Popis","Vybrat vlastní plakát (JPEG/PNG)","Odstranit vlastní plakát"])
        if choice == 0:
            value=_clean(self.dialog.input("Název",_clean(current.get("title") or entry["title"])))
            if value and self.is_current(): self.library.set_metadata(identity,title=value)
        elif choice == 1:
            raw=self.dialog.numeric(0,"Rok (0 = odstranit)",str(current.get("year") or 0))
            if raw != "" and self.is_current():
                year=int(raw)
                if year and not 1800 <= year <= 2200: raise OfflineError("Neplatný rok.")
                self.library.set_metadata(identity,year=str(year) if year else "")
        elif choice == 2:
            text=self.dialog.input("Vlastní popis",str(current.get("plot") or ""))
            if text and self.is_current(): self.library.set_metadata(identity,plot=text)
        elif choice == 3:
            raw=self.dialog.browseSingle(2,"Vyber vlastní plakát JPEG/PNG","",".jpg|.jpeg|.png")
            if raw and self.is_current(): self.library.set_metadata(identity,poster_path=xbmcvfs.translatePath(raw))
        elif choice == 4 and self.is_current():
            self.library.set_metadata(identity,poster_path="")
        else:
            return
        xbmc.executebuiltin("Container.Refresh")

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
        path=self.store.storage()
        usage=shutil.disk_usage(path)
        self.dialog.ok(TITLE, "Úložiště: %s\nCelkem: %s\nObsazeno: %s\nVolné místo: %s" %
                       (path,_size(usage.total),_size(usage.used),_size(usage.free)))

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
        # Only enqueue here. The service worker performs network/file transfers;
        # this plugin invocation returns immediately, including while Kodi plays.
        job=self.queue.enqueue(source,title,kind,**metadata)
        self.dialog.notification(TITLE,"Video je ve frontě nebo knihovně. Kodi můžeš dál používat.")

    def play(self, identity):
        entry = self.store.get(identity) if self.is_current() else None
        if not entry or not entry.get("available"):
            xbmcplugin.setResolvedUrl(self.handle, False, xbmcgui.ListItem())
            self.dialog.ok(TITLE, "Video není dostupné. Zkontroluj připojení USB nebo soubor.")
            return
        pos,total=self.library.position(identity)
        resume=False
        if pos>0 and total>0:
            m,sec=divmod(int(pos),60)
            choice=self.dialog.select("Přehrávání",["Pokračovat od %d:%02d" % (m,sec),"Přehrát od začátku"])
            if choice not in (0,1):
                xbmcplugin.setResolvedUrl(self.handle,False,xbmcgui.ListItem())
                return
            resume=choice==0
        if not self.is_current():
            xbmcplugin.setResolvedUrl(self.handle,False,xbmcgui.ListItem())
            return
        path,offset=self.library.arm(identity,resume=resume)
        li = xbmcgui.ListItem(path=path)
        if offset>0:
            li.setProperty("StartOffset",str(float(offset)))
            try:
                li.getVideoInfoTag().setResumePoint(float(offset),float(total))
            except Exception:
                pass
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
                self.library.remove(identity)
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
            if action == "offline_jobs":
                return self.jobs()
            if action == "offline_auto":
                self.auto_library()
            elif action == "offline_export":
                self.export_library()
            elif action == "offline_storage":
                self.storage()
            elif action == "offline_space":
                self.space()
            elif action == "offline_download":
                if params.get("source") == "relax":
                    from .ambient import SCENES
                    scene = SCENES.get(params.get("scene"))
                    if scene and self.dialog.yesno("Relax", "Stáhnout " + scene[0] + " do Stažených filmů?\n" + scene[2]) and self.is_current():
                        self.queue.enqueue(scene[1], "Relax - " + scene[0], "movies")
                        self.dialog.notification("Relax", "Zkontroluj frontu v Offline.")
                else:
                    self.download(params.get("source"))
            elif action == "offline_play":
                self.play(params.get("id"))
            elif action == "offline_remove":
                self.remove(params.get("id"))
            elif action == "offline_job":
                self.job(params.get("id"))
            elif action == "offline_job_control":
                self.job_control(params.get("id"),params.get("op"))
            elif action == "offline_metadata":
                self.metadata(params.get("id"))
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
        return False if action in ("offline_menu", "offline_list", "offline_jobs") else None
