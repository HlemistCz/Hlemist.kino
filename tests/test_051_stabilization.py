"""Offline release checks for HK 0.5.1; no accounts or network."""
import ast
import json
import pathlib
import sys
import types
import unittest
from unittest.mock import Mock, patch

ROOT = pathlib.Path(sys.argv.pop(1) if len(sys.argv)>1 else "source/plugin.video.hlemistkino").resolve()
sys.path.insert(0, str(ROOT))
from resources.lib import catalogs
from resources.lib.startup_update import StartupUpdate

TREE = ast.parse((ROOT / "default.py").read_text())
SERVICE = ast.parse((ROOT / "service.py").read_text())

def fn(name, ns, tree=TREE):
    ns.setdefault("_marked",lambda label,row:label)
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    exec(compile(ast.Module(body=[node],type_ignores=[]), "<fixture>", "exec"), ns)
    return ns[name]

class Kodi:
    LOGWARNING=2
    LOGINFO=1
    def __init__(self, mode=0):
        self.mode=mode
        self.playing=False
        self.calls=[]
    def Player(self): return self
    def isPlaying(self): return self.playing
    def executeJSONRPC(self, raw):
        request=json.loads(raw)
        assert request["method"]=="Settings.GetSettingValue"
        assert request["params"]["setting"]=="general.addonupdates"
        return json.dumps({"result":{"value":self.mode}})
    def executebuiltin(self, command): self.calls.append(command)
    def log(self,*args): pass

class StartupTests(unittest.TestCase):
    def test_wait_playback_and_once(self):
        kodi=Kodi()
        now=[0]
        update=StartupUpdate(kodi,clock=lambda:now[0])
        self.assertFalse(update.tick())
        now[0]=20
        kodi.playing=True
        self.assertFalse(update.tick())
        kodi.playing=False
        self.assertTrue(update.tick())
        self.assertFalse(update.tick())
        self.assertEqual(kodi.calls,["UpdateAddonRepos"])

    def test_notify_mode_is_preserved(self):
        kodi=Kodi(1)
        self.assertTrue(StartupUpdate(kodi,delay=0).tick())
        self.assertEqual(kodi.calls,["UpdateAddonRepos"])

    def test_never_and_invalid_settings_never_override(self):
        for mode in (2,None,False,"0",9):
            with self.subTest(mode=mode):
                kodi=Kodi(mode)
                update=StartupUpdate(kodi,delay=0)
                self.assertFalse(update.tick())
                self.assertTrue(update.done)
                self.assertFalse(kodi.calls)

    def test_failure_does_not_repeat(self):
        kodi=Kodi()
        kodi.executebuiltin=Mock(side_effect=RuntimeError("offline"))
        update=StartupUpdate(kodi,delay=0)
        self.assertFalse(update.tick())
        self.assertFalse(update.tick())
        kodi.executebuiltin.assert_called_once()

    def test_invalid_rpc_fails_closed(self):
        kodi=Kodi()
        kodi.executeJSONRPC=lambda raw:"invalid"
        update=StartupUpdate(kodi,delay=0)
        self.assertFalse(update.tick())
        self.assertTrue(update.done)
        self.assertFalse(kodi.calls)

    def test_real_service_run_wires_update_independently(self):
        monitor=Mock()
        monitor.abortRequested.return_value=False
        monitor.waitForAbort.return_value=True
        player=Mock()
        player.isPlaying.return_value=False
        updater=Mock()
        kodi=Mock(Monitor=lambda:monitor)
        news=types.ModuleType("news_service")
        news.run=lambda:None
        ns={"Player":lambda:player,"xbmc":kodi}
        with patch.dict(sys.modules,{"news_service":news}), patch("resources.lib.startup_update.StartupUpdate",return_value=updater):
            fn("run",ns,SERVICE)()
        updater.tick.assert_called_once()
        player.tick_next_episode.assert_called_once()
        player.tick_intro.assert_called_once()
        player.tick_rating.assert_called_once()
        player.retry_pending.assert_called_once()

class PublicIndexTests(unittest.TestCase):
    def test_check_reads_published_index_and_rejects_mismatch(self):
        import hashlib
        from resources.lib import updates
        raw=b'<addons><addon id="plugin.video.hlemistkino" version="0.5.1"/><addon id="repository.hlemistkino"/></addons>'
        with patch.object(updates,"_read",side_effect=[raw,hashlib.sha256(raw).hexdigest().encode()]):
            self.assertEqual(updates.check_version("0.5.0"),("0.5.1",True))
        with patch.object(updates,"_read",side_effect=[raw,b"0"*64]):
            with self.assertRaises(ValueError):
                updates.check_version("0.5.0")


class IntroStabilityTests(unittest.TestCase):
    def test_dialog_constructor_failure_is_bounded_and_never_seeks(self):
        node=next(n for n in ast.walk(SERVICE) if isinstance(n,ast.FunctionDef) and n.name=="tick_intro")
        player=types.SimpleNamespace(series_skip=True,resume_target=0,viewer_current=lambda:True,
            viewer_is_child=lambda:False,_video_sample=lambda:(30,1800),intro_marker={"start":25,"end":75},
            viewer="main",owned_key="fixture",next_item=None,intro_dialog=None,intro_shown=False,
            credits_shown=False,intro_attempts=0,credits_attempts=0,next_dialog=None,next_launch=None,
            _close_intro_dialog=Mock(),seekTime=Mock())
        intro_osd=Mock()
        intro_osd.data.return_value={"available":True}
        ns={"ADDON":Mock(getSetting=lambda k:"true"),"intro_osd":intro_osd,
            "xbmcgui":Mock(),"xbmc":Mock(getCondVisibility=lambda k:k=="Window.IsActive(fullscreenvideo)")}
        exec(compile(ast.Module(body=[node],type_ignores=[]),"<fixture>","exec"),ns)
        mod=types.ModuleType("resources.lib.intro_dialog")
        mod.IntroDialog=Mock(side_effect=RuntimeError("fixture"))
        with patch.dict(sys.modules,{"resources.lib.intro_dialog":mod}):
            for _ in range(7):
                ns["tick_intro"](player)
        self.assertEqual(mod.IntroDialog.call_count,3)
        player.seekTime.assert_not_called()


class CatalogTests(unittest.TestCase):
    def test_movie_search_metadata_year_and_deduplication(self):
        row={"id":1,"title":"Příklad","release_date":"1999-02-01"}
        data={"results":[row,dict(row),dict(row,id=2,release_date="2000-02-01"),
                         dict(row,id=3,adult=True),{}],"total_pages":"2"}
        with patch.object(catalogs,"_tmdb",return_value=data) as api:
            items,more=catalogs.search_movies("Příklad (1999)","fixture")
        self.assertEqual([x["tmdb_id"] for x in items],[1])
        self.assertTrue(more)
        self.assertEqual(api.call_args.args[0],"search/movie")
        self.assertEqual(api.call_args.args[2]["query"],"Příklad")
        self.assertEqual(api.call_args.args[2]["year"],"1999")

    def test_title_ending_in_number_is_not_a_year_filter(self):
        with patch.object(catalogs,"_tmdb",return_value={"results":[]}) as api:
            catalogs.search_movies("Příklad 1984","fixture")
        self.assertEqual(api.call_args.args[2]["query"],"Příklad 1984")
        self.assertNotIn("year",api.call_args.args[2])

    def test_movie_search_no_key(self):
        with self.assertRaises(catalogs.CatalogError):
            catalogs.search_movies("Příklad","")
        self.assertEqual(catalogs.search_movies("",""),([],False))

    def test_movie_search_is_metadata_first(self):
        opened=[]; nav=[]
        item={"name":"Příklad","year":"1999","tmdb_id":51,"original_name":"Example","poster":"fixture"}
        li=Mock()
        ns={"add_info":Mock(),"add_folder":Mock(),"add_history":Mock(),"tmdb_key":lambda:"fixture",
            "search_movies":lambda *a:([item],True),"xbmcgui":types.SimpleNamespace(ListItem=lambda **kw:li),
            "xbmcplugin":types.SimpleNamespace(addDirectoryItem=lambda h,route,*a:opened.append(route),setContent=Mock()),
            "HANDLE":1,"url_for":lambda **q:q,"set_info":Mock(),
            "add_pagination_navigation":lambda *a:nav.append(a)}
        fn("_page_number",ns)
        self.assertTrue(fn("show_movie_search",ns)({"q":"Příklad","hist":"1"}))
        self.assertEqual(opened[0]["tmdb_id"],51)
        self.assertEqual(opened[0]["strict"],"1")
        self.assertEqual(nav[0][0]["action"],"movie_search")
        ns["add_history"].assert_called_once()

    def test_monthly_tv_filters_backfill_and_deduplicate(self):
        def api(path,key,params):
            p=params["page"]
            return {"results":[{"id":"1000","name":"Talk","genre_ids":[10767]},
                {"id":"2000","name":"Reality","genre_ids":[10764]},
                {"id":"1","name":"Repeated","genre_ids":[18]}]+[
                {"id":p*100+i,"name":str(p*100+i),"genre_ids":[18]} for i in range(12)],
                   "total_pages":"5"}
        with patch.object(catalogs,"_tmdb",side_effect=api) as get:
            rows,more=catalogs.get_featured_catalog("monthly_series",1,"fixture")
        self.assertEqual(len(rows),30)
        self.assertEqual(len(set(str(x["tmdb_id"]) for x in rows)),30)
        self.assertFalse(more)
        self.assertFalse(any(x["name"] in ("Talk","Reality") for x in rows))
        self.assertEqual(get.call_count,3)

    def test_later_chart_page_failure_keeps_first_page(self):
        data={"results":[{"title":"Test","id":9}],"total_pages":2}
        with patch.object(catalogs,"_tmdb",side_effect=[data,OSError("offline")]):
            rows,more=catalogs.get_featured_catalog("monthly_movies",1,"fixture")
        self.assertEqual(rows[0]["tmdb_id"],9)
        self.assertFalse(more)
        with patch.object(catalogs,"_tmdb",side_effect=OSError("offline")):
            with self.assertRaises(OSError):
                catalogs.get_featured_catalog("monthly_movies",1,"fixture")

    def test_top30_directory_does_not_wait_for_external_ratings(self):
        row={"name":"Příklad","year":"2020","tmdb_id":3,"tmdb":8.0}
        ratings=Mock()
        ratings.label_text.return_value=""
        ratings.detail_text.return_value=""
        li=Mock()
        kodi_plugin=Mock()
        ns={"get_featured_catalog":lambda *a:([row],False),"tmdb_key":lambda:"fixture",
            "load_watched":lambda:[],"load_completed":lambda:[],"load_progress":lambda:[],
            "viewing_index":lambda *a:{},"viewing_label":lambda label,state:label,
            "viewing_key":lambda *a:None,"ADDON":Mock(getSetting=lambda k:"true"),
            "ratings_mod":ratings,"xbmcgui":Mock(ListItem=lambda **kw:li),"xbmcplugin":kodi_plugin,
            "HANDLE":1,"set_info":Mock(),"url_for":lambda **q:q,"add_info":Mock(),
            "add_pagination_navigation":Mock()}
        fn("_page_number",ns)
        from resources.lib import explore
        ns["explore"] = explore
        self.assertTrue(fn("show_catalog",ns)({"section":"series","featured":"monthly_series"}))
        ratings.enrich.assert_not_called()
        kodi_plugin.addDirectoryItem.assert_called_once()

class AnimeTests(unittest.TestCase):
    def search(self, names, extra=()):
        from resources.lib import providers
        settings = dict(fastshare_enabled="false", webshare_enabled="false")
        batches = [[dict(name=n, source="HellSpy", ident=n) for n in group] for group in (names, extra)]
        with patch.object(providers, "hellspy_search", side_effect=batches) as source:
            rows, errors, _ = providers.search_all("Solo Leveling S01E02", settings, series_titles=["Solo Leveling"])
            self.assertFalse(errors)
            return [r["name"] for r in rows], source

    def test_unrelated(self):
        rows, _ = self.search(["Jiný film %d.mkv" % i for i in range(40)])
        self.assertEqual(rows, [])

    def test_episode(self):
        good = "Solo.Leveling.S01E02.CZ.mkv"
        rows, source = self.search([good, "Solo S01E02", "Solo Leveling S02E02", "Solo Leveling S01E020", "abcde.mkv"])
        self.assertEqual(rows, [good])
        source.assert_called_once()

    def test_wrong_season(self):
        self.assertEqual(self.search(["Solo Leveling 2 x 02.mkv"])[0], [])

    def test_conflicting_episode_numbers(self):
        for suffix in ("02 - S02E03", "02 (2025) S02E02", "02.5", "S01E02.5", "S01E02 S02E02"):
            with self.subTest(suffix=suffix):
                self.assertEqual(self.search(["Solo Leveling " + suffix + ".mkv"])[0], [])

    def test_alias_after_miss(self):
        from resources.lib import providers
        alias = "Ore dake Level Up na Ken"
        settings = dict(fastshare_enabled="false", webshare_enabled="false")
        with patch.object(catalogs, "_tmdb", return_value={"results":[dict(title=alias,iso_3166_1="JP")]}) as api, \
             patch.object(providers, "hellspy_search", side_effect=[[],[],[dict(name=alias+" - 02.mkv"),dict(name=alias+" - 03.mkv")]]) as src:
            rows, errors, _ = providers.search_all("Solo Leveling S01E02", settings,
                series_titles=["Solo Leveling"], alias_loader=lambda: catalogs.series_aliases("123","key"))
            self.assertFalse(errors)
            self.assertEqual([r["name"] for r in rows],[alias+" - 02.mkv"])
            self.assertEqual(src.call_args[0][0], alias+" 02")
            api.assert_called_once_with("tv/123/alternative_titles","key",{})

    def test_alias_unavailable(self):
        with patch.object(catalogs, "_tmdb", side_effect=OSError()):
            self.assertEqual(catalogs.series_aliases("123","key"), [])

    def test_no_alias_call_on_hit(self):
        from resources.lib import providers
        lookup = Mock()
        with patch.object(providers, "hellspy_search", return_value=[dict(name="Solo Leveling S01E02.mkv")]):
            providers.search_all("Solo Leveling S01E02", dict(fastshare_enabled="false",webshare_enabled="false"),
                                 series_titles=["Solo Leveling"], alias_loader=lookup)
        lookup.assert_not_called()

    def test_protected_webshare(self):
        from resources.lib import providers
        import xml.etree.ElementTree as ET
        xml = ET.fromstring("<response><file><name>Test.mkv</name><ident>A</ident><password>1</password></file>"
                            "<file><name>Test.mkv</name><ident>B</ident><password>0</password></file></response>")
        with patch.object(providers, "_webshare_post", return_value=xml):
            files = providers.webshare_search("Test","token")
        self.assertFalse(providers.is_playable(files[0]))
        with patch.object(providers, "_webshare_search_authenticated", return_value=files):
            rows, _, note = providers.search_all("Test",dict(fastshare_enabled="false",hellspy_enabled="false"))
        self.assertEqual([r["ident"] for r in rows],["B"])
        self.assertIn("heslo", note)

    def test_resolution_and_audio_are_not_episode_codes(self):
        for suffix in ("S01E02.1920x1080.AAC.5.1", "S01E02.5.1.CZ"):
            good = "Lajna." + suffix + ".mkv"
            from resources.lib import providers
            self.assertTrue(providers._series_filter("Lajna S01E02", ["Lajna"])(good))

    def test_partial_outage_keeps_fallback(self):
        from resources.lib import providers
        with patch.object(providers, "fastshare_search", side_effect=OSError("offline")) as down, \
             patch.object(providers, "hellspy_search", side_effect=[[],[dict(name="Solo Leveling - 02.mkv")]]) as up:
            rows, errors, _ = providers.search_all("Solo Leveling S01E02", dict(webshare_enabled="false"),
                                                    series_titles=["Solo Leveling"])
            self.assertEqual(len(rows), 1)
            self.assertEqual(len(errors), 1)
            self.assertIn("FastShare", errors[0])
            down.assert_called_once()
            self.assertEqual(up.call_count, 2)

    def test_second_season_fallback(self):
        from resources.lib import providers
        with patch.object(providers, "hellspy_search", side_effect=[[], [dict(name="Lajna 2x03.mkv"),
                dict(name="Lajna 1x03.mkv"),dict(name="Lajna 03.mkv")]]) as src:
            rows, _, _ = providers.search_all("Lajna S02E03", dict(webshare_enabled="false",fastshare_enabled="false"),
                                               series_titles=["Lajna"])
            self.assertEqual(src.call_args[0][0], "Lajna 2x03")
            self.assertEqual([r["name"] for r in rows], ["Lajna 2x03.mkv"])

    def test_all_down_skips_catalog(self):
        from resources.lib import providers
        lookup = Mock()
        with patch.object(providers, "hellspy_search", side_effect=OSError("offline")) as down:
            rows, errors, _ = providers.search_all("Lajna S02E03", dict(webshare_enabled="false",fastshare_enabled="false"),
                                                    series_titles=["Lajna"],alias_loader=lookup)
            self.assertEqual(rows, [])
            self.assertEqual(len(errors), 1)
            down.assert_called_once()
            lookup.assert_not_called()

    def test_password_does_not_stop_fallback(self):
        from resources.lib import providers
        with patch.object(providers, "_webshare_search_authenticated", side_effect=[
                [dict(name="Lajna S01E02.mkv",protected=True)], [dict(name="Lajna 02.mkv")]]):
            rows, _, note = providers.search_all("Lajna S01E02", dict(hellspy_enabled="false",fastshare_enabled="false"),
                                                  series_titles=["Lajna"])
            self.assertEqual([r["name"] for r in rows], ["Lajna 02.mkv"])
            self.assertIn("heslo", note)

    def test_alias_during_partial_outage(self):
        from resources.lib import providers
        with patch.object(providers, "fastshare_search", side_effect=OSError("offline")) as down, \
             patch.object(providers, "hellspy_search", side_effect=[[],[],[dict(name="Alias S02E03.mkv")]]) as up:
            rows, _, _ = providers.search_all("Show S02E03", dict(webshare_enabled="false"),
                                               series_titles=["Show","Alias"])
            self.assertEqual(len(rows), 1)
            down.assert_called_once()
            self.assertEqual(up.call_args[0][0], "Alias S02E03")

    def test_named_episode(self):
        from resources.lib import providers
        good = "Specialiste.185.Hodinovy.manzel.CZ.1080p.mkv"
        with patch.object(providers, "hellspy_search", side_effect=[[],[],[dict(name=good),dict(name="Hodinovy manzel 2014.mkv")]]) as src:
            rows, errors, _ = providers.search_all("Specialisté S08E13", dict(fastshare_enabled="false",webshare_enabled="false"),
                                  series_titles=["Specialisté"],episode_title="Hodinový manžel")
            self.assertEqual(src.call_args[0][0],"Specialisté Hodinový manžel")
            self.assertEqual([r["name"] for r in rows],[good])
            self.assertFalse(errors)

    def test_title_conflict(self):
        from resources.lib.providers import _episode_name_filter
        match = _episode_name_filter(["Specialisté"],"Hodinový manžel")
        self.assertTrue(match("Specialisté - Hodinový manžel.mp4"))
        for bad in ("Jiný seriál 185 Hodinový manžel", "Specialisté S08E14 Hodinový manžel",
                    "Specialisté 185 Hodinový manžel podruhé", "Specialisté 185"):
            self.assertFalse(match(bad))

    def test_skip_placeholder_titles(self):
        from resources.lib.providers import _episode_name_filter
        for title in ("Díl 02", "Episode 13", "12. epizoda", "Specialisté", ""):
            self.assertIsNone(_episode_name_filter(["Specialisté"], title))

    def test_short(self):
        good = "[Team] Solo Leveling - 02 [1080p].mkv"
        rows, source = self.search([], [good, "Other - 02"])
        self.assertEqual(rows, [good])
        self.assertEqual(source.call_args[0][0], "Solo Leveling 02")

    def test_catalog(self):
        for section in ("series", "movies"):
            with patch.object(catalogs, "_tmdb", return_value={"results":[]}) as api:
                catalogs.get_catalog(section, "anime", "", 2, "key")
                params = api.call_args[0][2]
                self.assertEqual((params["with_genres"], params["with_original_language"], params["page"]), ("16","ja",2))
            with self.assertRaises(catalogs.CatalogError):
                catalogs.get_catalog(section, "anime", "", 1, "")

    def test_localized(self):
        with patch.object(catalogs, "_tmdb", side_effect=[{"results":[dict(id=1,name="作品",overview="Popis")]},
                                                       {"results":[dict(id=1,name="Solo Leveling")]}]):
            self.assertEqual(catalogs.search_tv_shows("Solo Leveling","key")[0][0]["name"], "Solo Leveling")


from resources.lib import tvguide as guide
import datetime as dt

class GuideTests(unittest.TestCase):
    def test_calendar(self):
        dates=dict(guide.calendar(dt.date(2026,12,27)))
        self.assertEqual((len(dates),min(dates),max(dates)),(20,dt.date(2026,12,22),dt.date(2027,1,10)))

    def test_ct_data(self):
        data=b'<program datum_vysilani="2027-01-10" kanal="ct1"><porad><cas>06:00</cas><datum>2027-01-10</datum><nazvy><nazev>Test</nazev></nazvy></porad></program>'
        self.assertEqual(guide.parse_ct(data,"ct1",dt.date(2027,1,10))[0][0],"06:00  Test")
        with self.assertRaises(ValueError):
            guide.parse_ct(data,"ct2",dt.date(2027,1,10))

    def test_no_pvr(self):
        folder,info=Mock(),Mock()
        with patch.object(guide,"rpc",side_effect=ValueError()):
            guide.show({},None,"",folder,info,None)
        self.assertEqual(folder.call_count,15)
        info.assert_called_once()

    def test_multi_channel_date(self):
        from resources.lib import tv_stations as tv
        page = ('<li class="act archived"><a href="/ceske?dt=22.12.2026">'
                '<img class="tvlogo" title="Nova" data-channel="3">'
                '<a data-channel="3" data-show="1" data-start="1200" data-length="35"><h3>A &amp; B</h3></a>'
                '<a data-channel="3" data-show="2" data-start="1440"><h3>Tomorrow</h3></a>')
        self.assertEqual(tv.parse(page,dt.date(2026,12,22)),{"3":["Nova",[[1200,35,"A & B",False]]]})
        with self.assertRaises(ValueError):
            tv.parse(page,dt.date(2026,12,23))

    def test_hbo_year(self):
        from resources.lib import tv_stations as tv
        page = ('<li class="act"><a href="/filmove?dt=27.12.2026">'
                '<img class="tvlogo" title="HBO" data-channel="5">'
                '<a data-channel="5" data-show="9" data-start="1200"><div class="x-flm">'
                '<h3>Město</h3><p>Krimidrama USA (2010).</p></div></a>')
        self.assertEqual(tv.parse(page,dt.date(2026,12,27))["5"][1][0][-1],"2010")

    def test_hbo_parts(self):
        search, play = Mock(), Mock()
        search.return_value = ([dict(name="Město: 1. část",year="2010",tmdb_id=1),
                                dict(name="Město: 2. část",year="2010",tmdb_id=2)], False)
        run = fn("show_movie_search",dict(search_movies=search,tmdb_key=lambda:"key",_page_number=lambda x:1,
                                         show_search=play,add_folder=Mock()))
        run(dict(from_tv="1",tv_year="2010",q="Město (1)"))
        search.assert_called_once_with("Město (2010)", "key", 1)
        self.assertEqual(play.call_args[0][0]["tmdb_id"], "1")

    def test_empty_explanation(self):
        info = Mock()
        run = fn("movie_empty_info",dict(add_info=info))
        for args in [(0,"",0),(1,"",0),(0,"Chyba",0),(0,"",1)]:
            run(*args)
        self.assertEqual(len({c[0][0] for c in info.call_args_list}), 4)

    def test_saved_guide(self):
        import tempfile, os, json
        from pathlib import Path
        from resources.lib import tv_stations as tv
        day = dt.date.today()
        with tempfile.TemporaryDirectory() as root, patch.object(tv.urllib.request,"urlopen",side_effect=OSError):
            file = Path(root,"tv-stations-v3","filmove-"+day.isoformat()+".json")
            file.parent.mkdir()
            file.write_text(json.dumps({"1":["HBO",[[100,90,"Film",True,"2010"]]]}))
            os.utime(file,(1,1))
            self.assertIsInstance(tv.schedule(root,"filmove",day),tv.SavedSchedule)
            with self.assertRaises(ValueError):
                tv.schedule(root,"filmove",day+dt.timedelta(days=1))

    def test_corrupt_guide(self):
        import tempfile
        from pathlib import Path
        from resources.lib import tv_stations as tv
        day = dt.date.today()
        with tempfile.TemporaryDirectory() as root, patch.object(tv.urllib.request,"urlopen",side_effect=OSError):
            file = Path(root,"tv-stations-v3","filmove-"+day.isoformat()+".json")
            file.parent.mkdir()
            for data in ['[]','{"1":["HBO",[[1]]]}','{']:
                file.write_text(data)
                info = Mock()
                tv.display({},root,"filmove",day,Mock(),info)
                info.assert_called_once()

    def test_hbo_number_boundary(self):
        from resources.lib.tv_stations import exact_movies
        rows = [dict(name="Film 11"),dict(name="Film 1: 1. část")]
        self.assertEqual(exact_movies(rows,"Film 1 (1)",""),rows[1:])

    def test_partial_track_data(self):
        ns = {"_track_codes":fn("_track_codes",{})}
        node = next(n for n in TREE.body if isinstance(n,ast.Assign) and getattr(n.targets[0],"id","") == "_NEWS_LANG")
        ns["_NEWS_LANG"] = ast.literal_eval(node.value)
        match = fn("_matches_news_language",ns)
        for code in ("CZ","SK"):
            item = {"verified":{"subs":["EN"]},"tags":[code+" dabing"]}
            self.assertTrue(match(item, code.lower()+"_audio"))
            item["verified"]["audio"] = ["EN"]
            self.assertFalse(match(item, code.lower()+"_audio"))

    def test_release_suffixes(self):
        from resources.lib.providers import _matches_catalog_title as match
        for suffix in ("1920x1080","Director's.Cut","Directors.Cut","3840x2160.Dolby.Vision"):
            self.assertTrue(match("Deadpool.2.2018."+suffix+".CZ.mkv",["Deadpool 2"],"2018"))

    def test_unknown_release_group(self):
        from resources.lib import providers
        settings = dict(fastshare_enabled="false",webshare_enabled="false")
        row = dict(source="WebShare",ident="abc",name="Deadpool.2.2018.1080p.CZ.Novaskupina.mkv")
        with patch.object(providers,"hellspy_search",return_value=[row]):
            for show in (False,True):
                rows, _, _ = providers.search_all("Deadpool 2 2018",settings,
                    strict_titles=["Deadpool 2"],include_uncertain=show)
                self.assertEqual([r.get("uncertain_movie") for r in rows],[True] if show else [])

    def test_uncertain_rejects_conflicts(self):
        from resources.lib.providers import _matches_catalog_title as match
        for suffix in ("3.2018","2018.S01E02","2017.Team","2018.Trailer","2018.Sample",
                       "2018.Bonus","2018.III","2018.Soundtrack","2018.2x01","2018.Jiny.Film"):
            self.assertFalse(match("Deadpool.2."+suffix+".CZ.mkv",["Deadpool 2"],"2018",True),suffix)

    def test_part_files(self):
        from resources.lib.providers import _matches_catalog_title as match
        self.assertTrue(match("Mesto.1.cast.2010.CZ.mkv",["Město (1)"],"2010"))
        self.assertTrue(match("Mesto.(1).2010.CZ.mkv",["Město: 1. část"],"2010"))
        for bad in ["2.cast.2010","1.cast.2011","1.S01E01","11.2010"]:
            self.assertFalse(match("Mesto."+bad+".mkv",["Město (1)"],"2010"))

    def test_original_title_retry(self):
        from resources.lib import providers
        settings = dict(fastshare_enabled="false",webshare_enabled="false")
        hit = dict(name="City.2010.CZ.mkv")
        with patch.object(providers,"hellspy_search",side_effect=[[dict(name="Mesto.2.mkv")],[],[hit]]) as search:
            rows, _, _ = providers.search_all("Město 2010",settings,strict_titles=["Město","City"])
            self.assertEqual([c[0][0] for c in search.call_args_list],["Město","Město 2010","City"])
            self.assertEqual([r["name"] for r in rows],[hit["name"]])
        with patch.object(providers,"hellspy_search",return_value=[hit]) as search:
            providers.search_all("Město 2010",settings,strict_titles=["Město","City"])
            self.assertEqual([c[0][0] for c in search.call_args_list],["Město","Město 2010"])

    def test_sequel_without_year_is_not_release_group(self):
        from resources.lib.providers import _matches_catalog_title as match
        for name in ("Matrix Reloaded CZ.mkv","Matrix Revolutions 1080p.mkv"):
            self.assertFalse(match(name,["Matrix"],"1999",True))
        self.assertTrue(match("Matrix 1080p CZ-GROUP.mkv",["Matrix"],"1999",True))

    def test_episode_excerpts_and_conflicts(self):
        from resources.lib.providers import _series_filter
        match = _series_filter("Solo Leveling S01E02",[])
        for tail in ("02 E03", "S01E02-E03", "S01E02 sample","S01E02 trailer","S01E02 ukázka"):
            self.assertFalse(match("Solo Leveling "+tail+".mkv"),tail)
        self.assertTrue(match("Solo Leveling S01E02 CZ EAC3 5.1.mkv"))

    def test_duplicate_prefers_exact_when_playable(self):
        from resources.lib.providers import _unique_results
        item = dict(source="WebShare",ident="123",url="webshare://123",name="Film")
        uncertain = dict(item,uncertain_movie=True,size="42")
        for rows in ([uncertain,item],[item,uncertain]):
            result = _unique_results(rows)
            self.assertEqual(len(result),1)
            self.assertFalse(result[0].get("uncertain_movie"))

    def test_partial_webshare_page_not_cached(self):
        from resources.lib import providers as p
        save = Mock()
        addon = Mock()
        addon.getSetting.side_effect = lambda k: {"webshare_enabled":"true","webshare_token":"test"}.get(k,"false")
        run = fn("_season_episode_file_counts",dict(ADDON=addon,re=__import__("re"),
            _episode_file_cache_load=lambda:{"v3|010|7|lajna|02":{"counts":{"bad":1}}},
            _episode_file_cache_save=save,xbmcgui=Mock(),xbmc=Mock(),search_all=p.search_all))
        page = [dict(name="Lajna S02E03.mkv",source="WebShare",ident=str(i)) for i in range(50)]
        with patch.object(p,"webshare_search",side_effect=[page,OSError("offline")]) as src:
            self.assertEqual(run("Lajna",2,"7"),{3:50})
            self.assertEqual(src.call_count,2)
            save.assert_not_called()

    def test_reported_matrix_names(self):
        from resources.lib.providers import _matches_catalog_title as match
        for name in ("Matrix 1999 1080p CZ dabing mkv","Matrix.1999.CZDabing.mkv",
                     "Matrix.1999.EXTENDED.CZ.mkv","Matrix 1999 Ultra HD CZ.mkv",
                     "Matrix (1999) 1920x800 CZ.mkv","Matrix - The Matrix (1999) CZ.mkv"):
            self.assertTrue(match(name,["Matrix","The Matrix"],"1999"),name)
        for name in ("Matrix 2 1999","Matrix S01E01","Matrix 2003","Matrix Reloaded 2003"):
            self.assertFalse(match(name,["Matrix","The Matrix"],"1999",True))

    def test_reported_episode_names(self):
        from resources.lib import providers as p
        for show, code, name, aliases, region in (
            ("Přátelé","S02E05","Přátelé - Friends S02E05 CZ Dabing 2160p.mkv",["Friends"],""),
            ("Naruto","S03E16","Naruto CZ 03x16.avi",[],""),
            ("The Office","S02E03","The.Office.US.S02E03.mkv",[],"us"),
            ("Columbo","S01E04","01x04 - Columbo.mkv",[],"")):
            self.assertTrue(p._series_filter(show+" "+code,aliases,region=region)(name), name)
        self.assertTrue(p._episode_name_filter(["Columbo"],"Prázdný rám")("Columbo (Prázdný rám).mkv"))
        for show, name in (("Naruto","Naruto Shippuden S03E16"),("Arabela","Arabela se vrací S03E16"),
                           ("The Office","The Office US S03E16"),("Naruto","03x16 Naruto Shippuden.mkv")):
            self.assertFalse(p._series_filter(show+" S03E16",[],region="gb")(name))

    def test_absolute_requires_metadata(self):
        from resources.lib import providers as p
        seasons = [dict(season_number=i,episode_count=52) for i in [0,1,2]]
        self.assertEqual(p.episode_offset(seasons[:2],3),0)
        self.assertEqual(p.episode_offset(seasons,3),104)
        with patch.object(p,"hellspy_search",side_effect=[[],[],[dict(name="Naruto 120.mkv"),dict(name="Naruto 121.mkv")]]) as search:
            rows, _, _ = p.search_all("Naruto S03E16",dict(fastshare_enabled="false",webshare_enabled="false"),
                                      series_titles=["Naruto"],absolute_episode=120)
            self.assertEqual(search.call_args[0][0],"Naruto 120")
            self.assertEqual([r["name"] for r in rows],["Naruto 120.mkv"])

    def test_dub_filter(self):
        from resources.lib.providers import language_tags
        classify = fn("_lang_classes",dict(_track_codes=fn("_track_codes",{})))
        for language in ("CZ","SK","EN"):
            self.assertEqual("dub" in classify(dict(tags=language_tags("Film dabing "+language+".mkv"))),language!="EN")

    def test_partial_page_still_tries_year(self):
        from resources.lib import providers as p
        unrelated = [dict(name="Duna.1984.mkv",source="WebShare",ident=str(i)) for i in range(50)]
        hit = dict(name="Duna.2021.mkv",source="WebShare",ident="new")
        with patch.object(p,"webshare_search",side_effect=[unrelated,OSError("offline"),[hit]]) as src:
            rows, errors, _ = p.search_all("Duna 2021",dict(fastshare_enabled="false",
                hellspy_enabled="false",webshare_token="mock"),strict_titles=["Duna"],include_uncertain=True)
            self.assertEqual(src.call_args.args[0],"Duna 2021")
            self.assertEqual([r["ident"] for r in rows],["new"])
            self.assertEqual(len(errors),1)

    def test_competing_process_and_crash(self):
        import subprocess, tempfile
        from resources.lib.news_lock import locked
        with tempfile.TemporaryDirectory() as root:
            path = pathlib.Path(root,".profile-change.lock")
            script = ("import sys;sys.path.insert(0,sys.argv[1]);from resources.lib.news_lock import locked;"
                      "guard=locked(sys.argv[2]);print(guard.__enter__(),flush=True);sys.stdin.read()")
            with subprocess.Popen([sys.executable,"-B","-c",script,str(ROOT),str(path)],
                                  stdin=subprocess.PIPE,stdout=subprocess.PIPE) as child:
                try:
                    self.assertEqual(child.stdout.readline().strip(),b"True")
                    with locked(path) as acquired:
                        self.assertFalse(acquired)
                finally:
                    child.kill()
                    child.wait(timeout=5)
            with locked(path) as acquired:
                self.assertTrue(acquired)

    def test_real_lock_exit(self):
        import subprocess, tempfile, os
        from resources.lib.news_lock import locked
        with tempfile.TemporaryDirectory() as root:
            path = pathlib.Path(root,"busy.lock")
            path.mkdir()
            os.utime(path,(1,1))
            script = ("import os,sys;sys.path.insert(0,sys.argv[1]);from resources.lib.news_lock import locked;"
                      "guard=locked(sys.argv[2]);os._exit(0 if guard.__enter__() else 1)")
            subprocess.run([sys.executable,"-B","-c",script,str(ROOT),str(path)],check=True)
            with locked(path) as first, locked(path) as second:
                self.assertTrue(first)
                self.assertFalse(second)

    def test_movie_page_interruption(self):
        from resources.lib import providers as p
        rows = [dict(name="Film.mkv")]*50
        with patch.object(p,"webshare_search",side_effect=[rows,OSError("offline")]):
            self.assertEqual(p._webshare_paged("Film","token",2),rows)

    def test_status_cache(self):
        from resources.lib import maintenance as m
        values = {}
        window = types.SimpleNamespace(getProperty=lambda k:values.get(k,""),setProperty=values.__setitem__)
        with patch.dict(sys.modules,xbmcgui=types.SimpleNamespace(Window=lambda n:window)), patch.object(
                m.time,"monotonic",side_effect=[1,15,32]),patch.object(m.urllib.request,"urlopen",side_effect=OSError) as request:
            self.assertFalse(m.is_paused())
            self.assertFalse(m.is_paused())
            self.assertFalse(m.is_paused())
            self.assertEqual(request.call_count,2)

    def test_movie_query_pages(self):
        from resources.lib import providers as p
        common = dict(source="WebShare",ident="one",name="Duna.2021.CZ.mkv")
        with patch.object(p,"webshare_search",side_effect=[[common]*50,[common],[dict(common,ident="two")]]) as search:
            rows, _, _ = p.search_all("Duna 2021",dict(webshare_token="t",fastshare_enabled="false",hellspy_enabled="false"),
                                      strict_titles=["Duna"],include_uncertain=True)
            self.assertEqual([(c.args[0],c.kwargs["offset"]) for c in search.call_args_list],
                             [("Duna",0),("Duna",50),("Duna 2021",0)])
            self.assertEqual([r["ident"] for r in rows],["one","two"])

    def test_hbo_direct(self):
        search, play = Mock(),Mock()
        search.return_value=([dict(name="Město",year="2010",tmdb_id=1),
                              dict(name="Město duchů",year="2010",tmdb_id=2),
                              dict(name="Město",year="2020",tmdb_id=3)],False)
        run=fn("show_movie_search",dict(search_movies=search,tmdb_key=lambda:"key",_page_number=lambda x:1,
                                       show_search=play,add_folder=Mock()))
        run(dict(from_tv="1",tv_year="2010",q="Město"))
        search.assert_called_once_with("Město (2010)","key",1)
        self.assertEqual(play.call_args[0][0]["tmdb_id"],"1")
        self.assertEqual(play.call_args[0][0]["files"],"1")

    def test_remakes_without_year(self):
        from resources.lib.tv_stations import exact_movies
        rows=[dict(name="Město",year="2010"),dict(name="Město",year="2020"),dict(name="Město 2")]
        self.assertEqual(exact_movies(rows,"Mesto",""),rows[:2])
        self.assertEqual(exact_movies(rows,"Město","2015"),[])

    def test_film_times(self):
        from resources.lib import tv_stations as tv
        rows=[[1381,10,"Late",True],[1380,50,"Last",True],[0,90,"First",True],[60,60,"Series",False]]
        folder=Mock()
        with patch.object(tv,"schedule",return_value={"1":["HBO",rows]}):
            tv.films(dict(group="filmove",station="1"),"",dt.date.today(),folder,Mock())
        self.assertEqual([c[1]["q"] for c in folder.call_args_list],["First","Last"])

    def test_film_groups(self):
        from resources.lib import tv_stations as tv
        folder,info=Mock(),Mock()
        def fetch(root,key,day):
            if key=="sportovni":
                raise OSError()
            return {"1":["HBO",[[60,90,"Test",True]]]}
        with patch.object(tv,"schedule",side_effect=fetch):
            tv.films({"view":"all"},"",dt.date.today(),folder,info)
        self.assertEqual(folder.call_count,3)
        self.assertEqual(folder.call_args[1]["group"],"filmove")
        info.assert_called_once()

    def test_evening(self):
        from resources.lib import tv_stations as tv
        info=Mock()
        with patch.object(tv,"schedule",return_value={"3":["Nova",[[1199,20,"A"],[1200,60,"B"]]],"4":["Prima",[[1220,60,"C"]]]}):
            tv.display({"station":"evening"},"","ceske",dt.date.today(),Mock(),info)
        self.assertEqual(info.call_count,2)
        self.assertIn("Nova",info.call_args_list[0][0][0])
        self.assertIn("Prima",info.call_args_list[1][0][0])

    def test_unknown_group(self):
        from resources.lib import tv_stations as tv
        with self.assertRaises(ValueError):
            tv.schedule("", "../",dt.date.today())

    def test_archive(self):
        now=dt.datetime.now().astimezone()
        for days,allowed in [(5,True),(5,False),(6,True),(-1,True)]:
            start=now-dt.timedelta(days=days)
            params=dict(bid="1",channel="3",day=start.date().isoformat())
            with patch.object(guide,"broadcasts",return_value=[(start,start,"Test","",1)]), patch.object(guide,"rpc",side_effect=[allowed,"OK"]) as call:
                self.assertEqual(guide.replay(None,params),days==5 and allowed)
                self.assertEqual(call.call_count, (2 if allowed else 1) if days==5 else 0)

    def test_utc(self):
        raw=dict(broadcastid=2,label="Test",starttime="2026-12-27 21:00:00",endtime="2026-12-27 22:00:00")
        with patch.object(guide,"rpc",return_value={"broadcasts":[{},raw]}):
            row,=list(guide.broadcasts(None,"1"))
        self.assertEqual(row[0].astimezone(dt.timezone.utc).hour,21)

if __name__=="__main__":
    unittest.main(verbosity=2)
