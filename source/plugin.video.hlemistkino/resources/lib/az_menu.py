"""Profile-scoped A–Z navigation."""

from . import kodi_index


def show(ui, params):
    kind = params["section"]
    viewer = ui.ACTIVE_PROFILE
    root = ui._profile_root()
    if params.get("_viewer") != viewer:
        raise ValueError()
    index = kodi_index.index_for(root, viewer, kind)
    folder = ui.add_folder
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
        for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ#":
            folder(letter if letter != "#" else "# · čísla a ostatní", initial=letter, mode="list", **base)
        return
    filters = {k: params[k] for k in ("initial", "genre", "language", "year", "query") if params.get(k)}
    if mode == "filter":
        dialog = ui.xbmcgui.Dialog()
        for key, label, values in (("initial", "Písmeno", list("ABCDEFGHIJKLMNOPQRSTUVWXYZ#")),
                                   ("genre", "Žánr", index.options(viewer, kind, "genres")),
                                   ("language", "Jazyk podle metadat", index.options(viewer, kind, "languages"))):
            if values:
                choice = dialog.select(label, ["Vše"] + values)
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
    page = int(params.get("page", 1))
    rows, more = index.browse(viewer, kind, page=page, **filters)
    if not kodi_index.active(root, viewer):
        raise ValueError()
    if not rows:
        ui.add_info("Nic nenalezeno", "Zkuste méně filtrů nebo obnovte knihovnu.")
    for row in rows:
        label = row["title"] + (" (%s)" % row["year"] if row["year"] else "")
        folder(label, action="movie_search" if kind == "movies" else "search", section=kind, q=row["title"])
    ui.add_pagination_navigation(dict(base, mode="list", **filters), page, more)
