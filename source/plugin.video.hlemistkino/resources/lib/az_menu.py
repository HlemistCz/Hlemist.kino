"""Profile-scoped A–Z navigation."""

import os
from . import kodi_index


def show(ui, params):
    kind = params.get("section")
    viewer = ui.ACTIVE_PROFILE
    root = ui._profile_root()
    if params.get("_viewer") != viewer:
        raise ValueError()
    folder = ui.add_folder
    if kind is None:
        if not kodi_index.active(root, viewer):
            raise ValueError()
        for section,label in (("movies","Filmy"),("series","Seriály")):
            folder(label + " · moje knihovna Kodi",action="az",section=section)
        return
    index = kodi_index.index_for(root, viewer, kind)
    base = dict(action="az", section=kind)
    mode = params.get("mode")
    if mode == "local" and kind == "movies":
        import json
        movie = int(params["movieid"])
        if movie <= 0 or not kodi_index.active(root, viewer):
            raise ValueError()
        with index._connect() as db:
            cached = db.execute("SELECT title,year FROM titles WHERE scope=? AND kind=? AND source=? AND external_id=?",
                                (viewer,kind,"kodi",str(movie))).fetchone()
        if not cached:
            raise ValueError()
        rpc = ui.xbmc.executeJSONRPC
        details = kodi_index._rpc_result(rpc, dict(jsonrpc="2.0", id=1, method="VideoLibrary.GetMovieDetails",
                    params=dict(movieid=movie, properties=["title","year","file"]))).get("moviedetails", {})
        if (not isinstance(details, dict) or details.get("movieid") != movie or
                (details.get("title"),details.get("year") or None) != tuple(cached)
                or not kodi_index.active(root, viewer)):
            raise ValueError()
        path = details.get("file") or ""
        if (isinstance(path,str) and path and "://" not in path and os.path.isabs(path)
                and path.lower().endswith((".mkv",".mp4",".avi",".mov",".webm",".m4v",".ts",".mpg",".mpeg"))
                and os.path.isfile(path)):
            result = json.loads(rpc(json.dumps(dict(jsonrpc="2.0",id=2,method="Player.Open",
                                                    params=dict(item=dict(movieid=movie))))))
            if not isinstance(result,dict) or result.get("result") != "OK":
                ui.add_info("Kodi soubor neotevřelo", "Zkontroluj místní soubor.")
        else:
            ui.add_info("Místní soubor není dostupný", "Zkontroluj disk nebo zvol vyhledávání.")
        folder("Vyhledat online",action="movie_search",section=kind,q=params.get("q",cached[0]))
        return
    if mode == "refresh":
        # Do not assume where Kodi installed the add-on (Android, USB, portable).
        addon_path = ui.xbmcvfs.translatePath(ui.ADDON.getAddonInfo("path"))
        worker = os.path.join(addon_path, "az_worker.py")
        if not os.path.isfile(worker) or '"' in worker:
            ui.add_info("Obnovu A–Z nelze spustit", "Instalační soubor az_worker.py nebyl nalezen. Zkontroluj instalaci doplňku.")
        else:
            ui.xbmc.executebuiltin('RunScript("%s",%s,%s)' % (worker, viewer, kind))
    elif mode == "pause":
        with open(index.path + ".pause", "w"):
            pass
    status = index.status(viewer, kind)
    if not status or mode not in ("list", "filter"):
        folder("Načíst / obnovit knihovnu Kodi na pozadí", mode="refresh", **base)
        folder("Pozastavit načítání", mode="pause", **base)
        if not status:
            try:
                count = kodi_index.library_count(ui.xbmc.executeJSONRPC, kind)
            except kodi_index.CatalogIndexError:
                ui.add_info("Knihovnu Kodi nelze přečíst", "Zkontroluj knihovnu videí Kodi; celý online katalog HK zatím není zahrnut.")
            else:
                if count:
                    ui.add_info("Zatím bez indexu · %d titulů v Kodi" % count,
                                "Spusť načítání a po potvrzení znovu otevři A–Z.")
                else:
                    ui.add_info("Vlastní knihovna Kodi je prázdná",
                                "A–Z zatím řadí jen tituly v místní knihovně Kodi, nikoli celý online katalog HK.")
            return
        folder("Všechny tituly (%d) · %s" % (status["count"], status["refreshed"]), mode="list", **base)
        folder("Kombinovat filtry", mode="filter", **base)
        for letter in ("0-9",) + tuple("ABCDEFGHIJKLMNOPQRSTUVWXYZ#"):
            label = "0–9" if letter == "0-9" else "# · ostatní písma" if letter == "#" else letter
            folder(label, initial=letter, mode="list", **base)
        return
    filters = {k: params[k] for k in ("initial", "genre", "language", "audio", "subtitle", "quality", "year", "query") if params.get(k)}
    if mode == "filter":
        # Choosing Vše/blank clears prior values and restarts at page 1.
        filters = {}
        dialog = ui.xbmcgui.Dialog()
        for key, label, values in (("initial", "Písmeno", ["0-9"]+list("ABCDEFGHIJKLMNOPQRSTUVWXYZ#")),
                                   ("genre", "Žánr", index.options(viewer, kind, "genres")),
                                   ("language", "Jazyk podle metadat", index.options(viewer, kind, "languages")),
                                   ("audio", "Zvuk / dabing podle metadat", index.options(viewer, kind, "audio_languages")),
                                   ("subtitle", "Titulky podle metadat", index.options(viewer, kind, "subtitle_languages")),
                                   ("quality", "Rozlišení podle metadat", index.options(viewer, kind, "qualities"))):
            if values:
                choice = dialog.select(label, ["Vše"] + ["0–9" if key=="initial" and v=="0-9" else v for v in values])
                if choice < 0:
                    return
                if choice:
                    filters[key] = values[choice-1]
        year = dialog.numeric(0, "Rok (prázdný pro všechny)", "")
        if year:
            filters["year"] = year
        query = dialog.input("Část názvu (volitelné)")
        if query:
            filters["query"] = query
    if "year" in filters:
        filters["year"] = int(filters["year"])
    page = 1 if mode == "filter" else int(params.get("page", 1))
    rows, more = index.browse(viewer, kind, page=page, **filters)
    if not kodi_index.active(root, viewer):
        raise ValueError()
    if not rows:
        ui.add_info("Nic nenalezeno", "Zkuste méně filtrů nebo obnovte knihovnu.")
    for row in rows:
        label = row["title"] + (" (%s)" % row["year"] if row["year"] else "")
        if kind == "movies":
            folder(label, action="az", mode="local", movieid=row["id"], section=kind, q=label)
        else:
            target = dict(action="series_search",section=kind,q=row["title"])
            if row["year"]:
                target["az_year"] = str(row["year"])
            folder(label, **target)
    ui.add_pagination_navigation(dict(base, mode="list", **filters), page, more)
