"""TMDb discovery for the active profile."""
from .catalogs import _tmdb, _normalize_featured, CatalogError

THEMES = {"family": ("Rodinný večer", "10751"), "crime": ("Kriminální příběhy", "80"),
          "animation": ("Animovaný svět", "16"), "docs": ("Dokumenty", "99")}


def valid(value):
    return str(value).isascii() and str(value).isdigit() and 0 < len(str(value)) <= 12 and int(value) > 0


def rows(data, field):
    if not isinstance(data, dict) or not isinstance(data.get(field), list):
        raise CatalogError("Neúplná odpověď TMDb. Zkuste to později.")
    return [r for r in data[field] if isinstance(r, dict) and valid(r.get("id")) and not r.get("adult")]


def fetch(params, key, page, history):
    if not key:
        raise CatalogError("Doplňte klíč TMDb v Nastavení → Katalogy.")
    section = params["section"]
    kind = {"movies": "movie", "series": "tv"}[section]
    mode = params["mode"]
    ident = params.get("source_id")
    base = "%s/%s" % (kind, ident)
    seen = set()
    more = False
    if mode in THEMES:
        data = _tmdb("discover/" + kind, key, {"page": page, "with_genres": THEMES[mode][1],
                                               "sort_by": "popularity.desc", "include_adult": "false"})
    elif mode == "personal":
        seeds = list(dict.fromkeys(str(r["tmdb_id"]) for r in history if isinstance(r, dict)
                                   and r.get("section") == section and valid(r.get("tmdb_id"))))
        if not seeds:
            raise CatalogError("Nejdřív si přehrajte titul z katalogu TMDb v této sekci.")
        seen.update(seeds)
        data = {"results": []}
        for seed in seeds[:3]:
            result = _tmdb("%s/%s/recommendations" % (kind, seed), key, {"page": 1})
            data["results"].extend(rows(result, "results")[:8])
    elif not valid(ident):
        raise CatalogError("Chybí platné ID TMDb.")
    elif mode == "cast":
        people = rows(_tmdb(base + "/credits", key, {}), "cast")
        return [(p["name"], p["id"]) for p in people if isinstance(p.get("name"), str) and p["name"].strip()], False
    elif mode == "similar":
        data = _tmdb(base + "/similar", key, {"page": page})
        seen.add(str(ident))
    elif mode == "filmography":
        credits = rows(_tmdb("person/%s/%s_credits" % (ident, kind), key, {}), "cast")
        credits.sort(key=lambda r: str(r.get("release_date") or r.get("first_air_date") or ""), reverse=True)
        data = {"results": credits[(page-1)*20:page*20]}
        more = len(credits) > page*20
    elif mode == "collection" and kind == "movie":
        group = _tmdb(base, key, {}).get("belongs_to_collection")
        if not isinstance(group, dict) or not valid(group.get("id")):
            return [], False
        parts = rows(_tmdb("collection/%s" % group["id"], key, {}), "parts")
        data = {"results": sorted(parts, key=lambda r: str(r.get("release_date") or "9999"))}
    else:
        raise CatalogError("Neznámý výběr.")
    items = []
    for row in rows(data, "results"):
        uid = str(row["id"])
        name = row.get("title") or row.get("name")
        if uid in seen or not isinstance(name, str) or not name.strip():
            continue
        try:
            item = _normalize_featured([row])[0]
            if not all(isinstance(item[k], str) for k in ("year", "original_name", "release_date")):
                continue
            if item["tmdb"] and not isinstance(item["tmdb"], (int, float)):
                continue
        except (TypeError, AttributeError, IndexError, ValueError, KeyError):
            continue
        seen.add(uid)
        items.append(item)
    return items, more or (valid(data.get("total_pages")) and page < int(data["total_pages"]))
