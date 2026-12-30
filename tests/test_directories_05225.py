"""Replay Kodi URLs in separate interpreters with persistent profile and offline services."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock
from urllib.error import HTTPError
import urllib.request
from urllib.parse import parse_qsl, urlencode, urlsplit
import zipfile

BASE = "plugin://plugin.video.hlemistkino/?"
TITLE = "Vraždy v Midsomeru"


def open_url(root, profile, url, mode):
    import xml.etree.ElementTree as ET
    sys.path.insert(0, root)
    sys.argv = [url.split("?")[0], "7", "?" + url.partition("?")[2]]
    for mod in ("xbmc", "xbmcgui", "xbmcaddon", "xbmcvfs", "xbmcplugin"):
        sys.modules[mod] = MagicMock()
    import xbmcaddon, xbmcgui, xbmcvfs, xbmcplugin
    xbmcvfs.translatePath.side_effect = lambda v: v
    addon = xbmcaddon.Addon.return_value
    version = ET.parse(Path(root) / "addon.xml").getroot().get("version")
    addon.getAddonInfo.side_effect = lambda k: dict(profile=profile, path=root, version=version,
                                                   id="plugin.video.hlemistkino").get(k, "")
    addon.getSetting.side_effect = lambda k: dict(hellspy_enabled="true", fastshare_enabled="true",sport_diagnostics="true" if mode in ("sport_fixture","sport_zero","sport_hidden") else "false",
                                                  tmdb_api_key="fixture").get(k, "false")
    rows, calls = [], []
    xbmcgui.Dialog().select.return_value = -1
    if mode == "fantasy" and "action=filter_prompt" in url:
        import xbmc
        genre = "Fantasy" if "section=movies" in url else "Sci-fi a fantasy"
        def select_filter(label,opts,**kw):
            if label == "Žánr":
                return opts.index(genre)
            if any(x=="Žánr: Vše" for x in opts):
                return opts.index("Žánr: Vše")
            return opts.index("Použít filtr")
        xbmcgui.Dialog().select.side_effect = select_filter
        xbmcgui.Dialog().numeric.return_value = ""
        xbmc.executebuiltin.side_effect = lambda cmd: calls.append(cmd)
    if mode == "filter_apply" and "action=result_filter" in url:
        import xbmc
        xbmcgui.Dialog().select.side_effect = lambda label,opts,**kw: opts.index("Použít filtr")
        xbmc.executebuiltin.side_effect = lambda cmd: calls.append(cmd)
    if mode == "filter_quality":
        choices=iter((0,-1,-1))
        xbmcgui.Dialog().select.side_effect=lambda *a,**kw: next(choices)
    xbmcgui.ListItem.side_effect = lambda label="", **kw: MagicMock(label=label)
    plots = []
    def directory_item(h,u,li,folder):
        rows.append([u,str(li.label),folder])
        for arg in li.getVideoInfoTag().setPlot.call_args_list:
            plots.append(str(arg.args[0]))
    xbmcplugin.addDirectoryItem.side_effect = directory_item
    urllib.request.urlopen = MagicMock(side_effect=AssertionError("network"))
    from resources.lib import providers, catalogs, maintenance
    maintenance.is_paused = lambda: False

    def get(u, *args, **kwargs):
        if mode == "fantasy" and "cinemeta" in u:
            from datetime import date
            today = date.today().isoformat()
            tag = "Fantasy" if "genre=Fantasy" in u else "Sci-Fi"
            return {"metas": [{"id": tag, "name": tag + "Only", "genres": [tag], "released": today},
                              {"id": "both", "name": "BothKinds", "genres": ["Fantasy", "Sci-Fi"], "released": today},
                              {"name": "WrongGenre", "genres": ["Comedy"], "released": today}]}
        if mode == "fantasy":
            raise HTTPError(u, 401, "Unauthorized", {}, None)
        if "cinemeta" in u:
            return {"metas": [{"name": "DramaOne", "genres": ["Drama"]},
                              {"name": "ComedyTwo", "genres": ["Comedy"]}]}
        if mode == "401":
            raise HTTPError(u, 401, "Unauthorized", {}, None)
        if "/season/" in u:
            return {"episodes": []}
        if "search/tv" in u:
            return {"results": [{"id": 42, "name": TITLE, "overview": "test", "original_name": TITLE}]}
        return {"results": [{"id": 1, "title": "DramaOne", "overview": "test", "genre_ids": [18]},
                            {"id": 2, "title": "ComedyTwo", "overview": "test", "genre_ids": [35]}]}

    def fast(*args, **kwargs):
        calls.append("fast")
        if mode=="sport_pages":
            return [dict(name="UFCFightNight.mkv",source="FastShare",url="")]
        raise providers.FastShareLoginError("session")

    def hell(*args, **kwargs):
        calls.append("hell")
        if mode=="sport_pages":
            if kwargs.get("offset"):
                return [dict(name="UFC 101 next",source="HellSpy",url="hellspy://555/abc",ident="555")]
            if args[0]!="UFC":
                return [dict(name="Ultimate Fighting Championship test",source="HellSpy",url="hellspy://556/abc",ident="556")]
            return [dict(name="Fight Night "+str(i),source="HellSpy",url="hellspy://%d/abc"%i,ident=str(i)) for i in range(1,41)]
        if mode == "play":
            names = ["Drákula S01E07 Sluha dvou pánů.avi", "Drákula - 07. Sluha dvou pánů.avi",
                     "Šógun S01E02 Sluhové dvou mistrů.mkv", "Narodni divadlo - Sluha dvou panu.mkv",
                     "Narodni divadlo - Sluha dvou panu.mkv", "Sluha.dvou.pánů.avi"]
            return [dict(name=n, size="522 MB", source="HellSpy", ident=str(i), url="hellspy://%d/abc" % i)
                    for i,n in enumerate(names, 11)]
        if mode in ("sport_fixture", "sport_zero", "sport_hidden"):
            rows = [dict(name="UFC 78 test-only.mkv", source="HellSpy", ident="2", url="hellspy://2/fixture")]
            if mode != "sport_zero":
                rows.append(dict(name="OKTAGON 78 test-only protected.mp4", source="HellSpy", ident="3", url="hellspy://3/fixture", protected=True))
            if mode == "sport_fixture":
                rows.append(dict(name="OKTAGON 78 test-only 1080p.mp4", source="HellSpy", ident="4", url="hellspy://4/fixture"))
            return rows
        if mode == "fixture_movie":
            return [dict(name="Fixture.Movie.2026.CZ.mkv",source="HellSpy",ident="11",url="hellspy://11/abc")]
        if mode == "fixture_tech":
            return [dict(name="Fixture.Movie.2026.CZ.2160p.Dolby.Vision.HEVC.Atmos.mkv",source="HellSpy",ident="11",url="hellspy://11/abc",size="8 GB",duration="2:00:00"),
                    dict(name="Fixture.Movie.2026.CZ.1080p.AVC.AAC.mkv",source="HellSpy",ident="12",url="hellspy://12/abc",size="2 GB",duration="2:00:00")]
        return [] if mode == "empty" else [dict(name="Vraždy.v.Midsomeru.S01E01.CZ.mkv",
                                                 source="HellSpy", ident="11", url="hellspy://11/abc")]

    if mode.startswith("chart"):
        from resources.lib import ratings
        def chart(path, key, params):
            country = params["with_origin_country"]
            if mode == "chart_empty":
                return {"results":[]}
            return {"results":[dict(id=1 if country=="CZ" else 2, title="Titul"+country,
                                    vote_average=8.5, release_date="2019-01-01"),
                               dict(id=3,title="Koprodukce",vote_average=6.0)],"total_pages":3}
        catalogs._tmdb = chart
        def enrich(items, *args):
            calls.append("ratings")
            if mode == "chart_partial":
                items[0]["csfd"] = 80
            return items
        ratings.enrich = enrich
        xbmcgui.Dialog().ok.side_effect = AssertionError("blocking dialog")
    if mode == "tv_fixture":
        from resources.lib import tv_stations
        tv_stations.schedule = lambda root, group, day: {"5":["HBO",[[100,90,"Fixture",True,"2010"]]]}
    if mode == "tv_error":
        from resources.lib import tvguide
        def fail(*args):
            raise TypeError("secret fixture")
        tvguide.show = fail
    catalogs._get = get
    providers.fastshare_search = fast
    providers.hellspy_search = hell
    entry = Path(root) / "default.py"
    exec(compile(entry.read_bytes(), str(entry), "exec"), {"__name__": "__main__", "__file__": str(entry)})
    assert all(row[0].startswith(BASE) for row in rows), rows
    print(json.dumps(dict(rows=rows, calls=calls, end=str(xbmcplugin.endOfDirectory.call_args),
                          plots=plots, alerts=str(xbmcgui.Dialog().notification.call_args_list),
                          choices=str(xbmcgui.Dialog().select.call_args_list))))


if sys.argv[1] == "--open":
    open_url(*sys.argv[2:])
    sys.exit()

ROOT = Path(sys.argv.pop(1)).resolve()
OLD = Path(__file__).resolve().parents[1] / "docs" / ROOT.name / (ROOT.name + "-0.5.2.24.zip")


def route(url):
    return dict(parse_qsl(urlsplit(url).query))


class Directories(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.profile = Path(tmp.name) / "profile"
        self.profile.mkdir()

    def visit(self, url=BASE, mode="", root=ROOT, **params):
        if params:
            url = BASE + urlencode(params)
        child = subprocess.run([sys.executable, "-B", __file__, "--open", str(root),
                                str(self.profile), url, mode], capture_output=True, text=True, timeout=15)
        self.assertEqual(child.returncode, 0, child.stderr)
        return json.loads(child.stdout)

    def link(self, listing, **match):
        for url, label, folder in listing["rows"]:
            if all(route(url).get(k) == v for k, v in match.items()):
                return url
        self.fail(str(listing)[:900])

    def test_tv_home_group_and_station(self):
        home = self.visit()
        entry = self.link(home, action="tvguide", channel="films", day="today", view="groups")
        group_menu = self.visit(entry)  # all network access fails by default
        self.assertTrue(any(label=="Filmové stanice" for _,label,_ in group_menu["rows"]))
        group = self.link(group_menu, action="tvguide", channel="films", group="filmove")
        listing = self.visit(group, mode="tv_fixture")
        station = self.link(listing, action="tvguide", channel="films", station="5")
        movies = self.visit(station, mode="tv_fixture")
        self.link(movies, action="movie_search", q="Fixture", tv_year="2010")

    def test_tv_route_error_shows_safe_diagnostic_and_fallback(self):
        output=self.visit(action="tvguide",channel="films",day="today",mode="tv_error")
        self.assertTrue(any(label.startswith("TV program: TypeError") for _,label,_ in output["rows"]))
        self.assertNotIn("secret fixture",str(output))
        self.link(output,action="tvguide",channel="films",view="groups")

    def test_theatre(self):
        self.assertIn("České divadlo", [r[1] for r in self.visit()["rows"]])
        menu = self.visit(self.link(self.visit(), action="theatre"))
        self.assertEqual([r[1] for r in menu["rows"]], ["Cimrman", "Ostatní divadlo (ve vývoji)"])
        self.assertEqual(len(menu["rows"]), 2)
        self.link(menu, action="featured", mode="cimrman")
        other = self.visit(self.link(menu, action="theatre_other"))
        self.assertFalse(other["calls"])
        self.assertNotIn("Cimrman", str(other["rows"]))
        self.link(other, action="search", q="Divadlo Sklep")
        play = self.link(other, action="search", q="Sluha dvou pánů", theatre_play="1", files="1")
        self.assertIn("hell", self.visit(play, "empty")["calls"])
        labels = str([r[1] for r in self.visit(play, "play")["rows"]])
        self.assertNotIn("Drákula", labels)
        self.assertNotIn("Šógun", labels)
        self.assertEqual(labels.count("Narodni divadlo"), 1, labels)
        self.assertIn("Sluha.dvou.pánů", labels)
        self.assertLess(labels.index("Narodni divadlo"), labels.index("Sluha.dvou.pánů"))

    def test_sport_completed_and_progress(self):
        for file,expected in [("completed","[COLOR yellow]✓ Zhlédnuto[/COLOR]"),("progress","Rozkoukáno 45 %")]:
            self.profile = self.profile.parent / file
            self.profile.mkdir()
            entry = dict(section="movies",src="hellspy://4/fixture",position=45,total=100,name="Test")
            (self.profile/(file+".json")).write_text(json.dumps([entry]))
            for kind in ("oktagon","ufc"):
                output = self.visit(action="search",section="movies",sport_kind=kind,sport_feed="1",q=kind.upper(),mode="sport_fixture")
                labels = [label for url,label,_ in output["rows"] if route(url).get("action")=="play"]
                self.assertEqual(len(labels),1)
                self.assertEqual(expected in labels[0],kind=="oktagon",labels)

    def test_sport_pages(self):
        result=self.visit(action="search",sport_kind="ufc",sport_feed="1",section="movies",q="UFC",mode="sport_pages")
        self.assertEqual(len([1 for url,_,_ in result["rows"] if route(url).get("action")=="play"]),41)
        self.assertNotIn("Sport · vráceno",str(result["rows"]))
        self.assertNotIn("FastShare chyba",str(result["rows"]))
        self.assertIn("Bez odkazu",str(result["rows"]))
        self.assertIn("Neověřená shoda",str(result["rows"]))
        second=self.visit(self.link(result,sport_page="1",sport_source="HellSpy"),"sport_pages")
        self.assertIn("UFC 101 next",str(second["rows"]))
        self.assertEqual(second["calls"].count("hell"),1)
        self.assertNotIn("fast",second["calls"])

    def test_sport_feed_and_direct_route(self):
        home = self.visit()
        menu = self.visit(self.link(home, action="sport"))
        feed = self.link(menu, action="search", sport_kind="oktagon",sport_feed="1")
        self.assertFalse(menu["calls"])
        output = self.visit(feed, mode="sport_fixture")
        refresh = self.link(output, refresh_sport="1")
        self.assertEqual(self.visit(refresh,"sport_fixture")["calls"].count("hell"),2)
        self.assertEqual(output["calls"].count("hell"), 2)
        self.assertTrue(any("vráceno 3 / shoda 1 / zobrazeno 1" in label for _,label,_ in output["rows"]), output)
        self.assertTrue(any(route(url).get("action") == "play" for url,_,folder in output["rows"] if not folder),output)
        self.assertFalse(any("Dostupné soubory (" in label for _,label,_ in output["rows"]))
        summary = " ".join(p for p in output["plots"] if "Heslem chráněné:" in p)
        self.assertIn("Heslem chráněné: 1", summary)
        self.assertIn("neshoda názvu/čísla: 1", summary)
        self.assertNotIn("fixture", summary)

    def test_sport_user_filter_is_distinct_from_no_source(self):
        output = self.visit(action="search", q="OKTAGON 78", section="movies", sport_kind="oktagon", sport_number="78", fq="4K", _viewer="main", mode="sport_fixture")
        self.assertTrue(any("vráceno 3 / shoda 1 / zobrazeno 0" in label for _,label,_ in output["rows"]),output)
        self.assertTrue(any("uživatelský filtr: 1" in plot for plot in output["plots"]),output)

    def test_sport_zero_is_not_inventory_statement(self):
        for mode, counts in (("sport_zero", "vráceno 1 / shoda 0 / zobrazeno 0"),
                             ("sport_hidden", "vráceno 2 / shoda 0 / zobrazeno 0")):
            output = self.visit(action="search", q="OKTAGON 78", section="movies", sport_kind="oktagon", sport_number="78", _viewer="main", mode=mode)
            self.assertTrue(any(counts in label for _,label,_ in output["rows"]),output)
            self.assertTrue(any("omezenou odpověď" in plot for plot in output["plots"]),output)
            self.assertFalse(any(route(url).get("action") == "play" for url,_,_ in output["rows"]))

    def test_home_az(self):
        home = self.visit()
        self.assertIn("A–Z", [r[1] for r in home["rows"]])
        az = self.visit(self.link(home, action="az"))
        self.link(az, action="az", section="movies")
        self.link(az, action="az", section="series")

    def test_anime_under_genres(self):
        for section in ("movies", "series"):
            listing = self.visit(action="section", section=section)
            self.assertNotIn("Anime", [r[1] for r in listing["rows"]])
            genres = self.visit(self.link(listing, action="genres", section=section))
            urls = [u for u, label, folder in genres["rows"] if label == "Anime" and folder]
            self.assertEqual(len(urls), 1)
            self.assertEqual(urls[0], self.link(genres, action="catalog_notice", section=section, period="anime"))
            self.visit(urls[0])
        music = self.visit(action="genres", section="music")
        self.assertNotIn("Anime", [r[1] for r in music["rows"]])

    def test_personal_sections(self):
        home = self.visit()
        labels = [r[1] for r in home["rows"]]
        self.assertEqual(labels.count("Moje kino"), 1)
        self.assertNotIn("Pro tebe", labels)
        self.assertNotIn("for_you", str(home["rows"]))
        cinema = self.visit(self.link(home, action="my_cinema"))
        for action in ("continue", "mylist", "watched", "history"):
            self.link(cinema, action=action, section="all")
        for kind in ("movies", "series"):
            self.link(cinema, action="completed", section=kind)
        for section in ("movies", "series"):
            listing = self.visit(self.link(home, action="section", section=section))
            for action in ("continue", "mylist", "watched", "history", "completed"):
                self.link(listing, action=action, section=section)
        self.link(self.visit(action="my_cinema"), action="continue", section="all")

    def test_fantasy_navigation(self):
        for section, genre in (("movies", "Fantasy"), ("series", "Sci-fi a fantasy")):
            commands = self.visit(mode="fantasy", action="filter_prompt", section=section)["calls"]
            selected = next(c[len("Container.Update("):-1] for c in commands if c.startswith("Container.Update("))
            self.assertEqual(route(selected)["genre"], genre)
            self.assertIn("FantasyOnly", str(self.visit(selected, "fantasy")["rows"]))
            for action in ("genres", "newgenres"):
                url = self.link(self.visit(action=action, section=section), genre=genre)
                rows = self.visit(url, "fantasy")["rows"]
                labels = [r[1] for r in rows]
                self.assertIn("FantasyOnly", str(labels))
                self.assertEqual("Sci-FiOnly" in str(labels), section == "series")
                self.assertEqual(str(labels).count("BothKinds"), 1)
                self.assertNotIn("WrongGenre", str(labels))

    def test_czsk_chart_fallback(self):
        for section in ("movies","series"):
            url = BASE + urlencode(dict(action="featured",mode="best_cz_"+section, section=section,
                                         sort_csfd="1",page="2"))
            empty = self.visit(url,"chart_empty")
            self.link(empty,action="local_catalog")
            missing = self.visit(url,"chart")
            self.assertNotIn("TitulCZ",str(missing["rows"]))
            retry = self.link(missing,action="featured",sort_csfd="1",retry_csfd="1",page="2")
            self.assertIn("TitulCZ",str(self.visit(retry,"chart_partial")["rows"]))
            fallback = self.link(missing, action="featured",sort_csfd="0",page="2")
            result = self.visit(fallback,"chart")
            self.assertNotIn("ratings",result["calls"])
            labels = [r[1] for r in result["rows"]]
            self.assertIn("TitulCZ",str(labels))
            self.assertIn("TitulSK",str(labels))
            self.assertEqual(str(labels).count("Koprodukce"),1)
            self.link(result,sort_csfd="0",page="3")
            partial = self.visit(url,"chart_partial")
            self.assertIn("TitulCZ",str(partial["rows"]))
            self.assertNotIn("TitulSK",str(partial["rows"]))

    def test_restart(self):
        saved = self.link(self.visit(action="search", section="series", q=TITLE), action="tv_seasons")
        self.assertEqual(route(saved)["name"], TITLE)
        failed = self.visit(saved, "401")
        self.assertFalse(failed["calls"])
        direct = self.link(failed, files="1", q=TITLE)
        self.assertNotIn("fixture", str(failed))
        result = self.visit(direct, "401")
        self.assertIn("hell", result["calls"])
        self.link(result, action="play")

    def test_upgrade_0627(self):
        with zipfile.ZipFile(OLD.with_name(ROOT.name + "-0.6.2.7.zip")) as z:
            z.extractall(self.profile.parent)
        old = self.profile.parent / ROOT.name
        saved = self.link(self.visit(root=old, action="genres", section="movies"), genre="Drama")
        output = self.visit(saved)
        self.assertIn("DramaOne", str(output["rows"]))
        state = json.loads((self.profile / "lifecycle.json").read_text())
        self.assertEqual((state["previous"], state["version"]), ("0.6.2.7", "0.6.2.12"))

    def test_upgrade(self):
        with zipfile.ZipFile(OLD) as z:
            z.extractall(self.profile.parent)
        old = self.profile.parent / ROOT.name
        saved = self.link(self.visit(root=old, action="genres", section="movies"), genre="Drama")
        (self.profile / "lastsearch.json").write_text('{"q":"other","items":[]}')
        updated = self.visit(saved)
        self.assertIn("DramaOne", str(updated["rows"]))
        self.assertNotIn("ComedyTwo", str(updated["rows"]))
        self.assertIn("cacheToDisc=False", updated["end"])
        state = json.loads((self.profile / "lifecycle.json").read_text())
        self.assertEqual(state["previous"], "0.5.2.24")
        self.assertNotEqual(state["version"], state["previous"])

    def test_filter_cache(self):
        cache = self.profile / "lastsearch.json"
        cache.write_text('{"q":"other","items":[{"quality":"4K"}]}')
        self.assertIn("4K", self.visit(action="result_filter", q="other",mode="filter_quality")["choices"])
        self.assertNotIn("4K", self.visit(action="result_filter", q=TITLE,mode="filter_quality")["choices"])

    def test_invalid_saved_season(self):
        for season in ("S01", "-1"):
            page = self.visit(action="tv_episodes", tmdb_id="42", show_name=TITLE, season=season)
            self.assertIn("neplatné číslo", route(self.link(page, action="info"))["message"])
            self.link(page, action="search", files="1", q=TITLE)

    def test_empty_season(self):
        page = self.visit(action="tv_episodes", tmdb_id="42", show_name=TITLE, season="1")
        self.link(page, action="search", files="1", q=TITLE)


    def test_fallback_genre(self):
        page = self.visit(action="catalog_notice", section="movies", period="genre", genre="Drama", mode="401")
        self.assertIn("DramaOne", str(page["rows"]))
        self.assertNotIn("ComedyTwo", str(page["rows"]))

    def test_episode_retry(self):
        page = self.visit(action="search", section="series", q=TITLE + " S01E01",
                          season="1", episode="1", show_name=TITLE, mode="empty", fq="4K")
        retry = self.link(page, files="1", episode="1")
        self.assertNotIn("fq", route(retry))
        self.link(self.visit(retry), action="play")

    def test_profile(self):
        page = self.visit(action="search", section="series", q=TITLE, files="1", _viewer="other")
        self.assertFalse(page["calls"])
        self.assertNotIn("hellspy://", str(page))

    def test_partial(self):
        page = self.visit(action="search", section="series", q=TITLE + " S01E01",
                          season="1", episode="1", show_name=TITLE)
        self.link(page, action="result_filter",files="1")
        self.link(page, action="play",episode="1")
        self.assertFalse(any("Dostupné soubory" in label for _,label,_ in page["rows"]))
        self.assertIn("Fast", page["alerts"])

    def test_combined_technical_filters_real_directory(self):
        params=dict(action="search",section="movies",q="Fixture Movie 2026",files="1")
        result=self.visit(mode="fixture_tech",**params)
        self.assertEqual(sum(route(url).get("action")=="play" for url,_,_ in result["rows"]),2)
        filtered=self.visit(mode="fixture_tech",**dict(params,fdv="no",fcodec="AVC / H.264",fsize="max2"))
        labels=[label for url,label,_ in filtered["rows"] if route(url).get("action")=="play"]
        self.assertEqual(len(labels),1)
        self.assertIn("1080p",labels[0])
        filt=self.link(filtered,action="result_filter",files="1")
        self.assertEqual(route(filt)["fdv"],"no")
        self.assertEqual(route(filt)["fsize"],"max2")

    def test_compact_colored_quality_does_not_change_identity(self):
        params=dict(action="search",section="movies",q="Fixture Movie 2026",files="1")
        result=self.visit(mode="fixture_tech",**params)
        playing=[(route(url),label) for url,label,_ in result["rows"] if route(url).get("action")=="play"]
        self.assertEqual(len(playing),2)
        for q,label in playing:
            self.assertIn(q["name"]," ".join(result["plots"]))
            self.assertIn("Fixture Movie",label)
            self.assertNotIn(".mkv",label)
            self.assertIn("GB",label)
            self.assertIn(" | H]",label)
        labels=" ".join(x[1] for x in playing)
        self.assertIn("[COLOR FFFFD76A]4K[/COLOR]",labels)
        self.assertIn("[COLOR FF8FE39D]1080p[/COLOR]",labels)
        self.assertIn("Dolby Vision"," ".join(result["plots"]))

    def test_episode_filter_replace_stays_on_file_list(self):
        page=self.visit(action="search",section="series",q=TITLE+" S01E01",season="1",episode="1",
                        show_name=TITLE, next_episode="2",next_season="1",next_q=TITLE+" S01E02",
                        next_status="known")
        filt=self.link(page,action="result_filter",files="1")
        applied=self.visit(filt,"filter_apply")
        command=next(c for c in applied["calls"] if c.startswith("Container.Update("))
        self.assertTrue(command.endswith(",replace)"))
        target=command[len("Container.Update("):-len(",replace)")]
        self.assertEqual(route(target)["files"],"1")
        self.assertEqual(route(target)["episode"],"1")
        result=self.visit(target)
        self.link(result,action="play",episode="1")
        self.assertFalse(any("Dostupné soubory" in label for _,label,_ in result["rows"]))

    def test_selected_film_direct_files(self):
        page=self.visit(action="search",section="movies",q="Fixture Movie 2026",mode="fixture_movie")
        self.link(page,action="result_filter",files="1")
        self.link(page,action="play")
        self.assertFalse(any("Dostupné soubory" in label for _,label,_ in page["rows"]))


if __name__ == "__main__":
    unittest.main()
