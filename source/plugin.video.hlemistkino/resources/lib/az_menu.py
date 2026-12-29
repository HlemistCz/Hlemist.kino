"""Profile-scoped A–Z navigation."""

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
    if mode == "refresh":
        ui.xbmc.executebuiltin('RunScript("special://home/addons/plugin.video.hlemistkino/az_worker.py",%s,%s)' % (viewer, kind))
    elif mode == "pause":
        with open(index.path + ".pause", "w"):
            pass
    status = index.status(viewer, kind)
    if not status or mode not in ("list", "filter"):
        folder("Načíst / obnovit knihovnu Kodi na pozadí", mode="refresh", **base)
        folder("Pozastavit načítání", mode="pause", **base)
        if not status:
            ui.add_info("Zatím bez indexu", "Spusťte načítání a po dokončení znovu otevřete A–Z.")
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
            folder(label, action="movie_search", section=kind, q=label)
        else:
            target = dict(action="series_search",section=kind,q=row["title"])
            if row["year"]:
                target["az_year"] = str(row["year"])
            folder(label, **target)
    ui.add_pagination_navigation(dict(base, mode="list", **filters), page, more)
