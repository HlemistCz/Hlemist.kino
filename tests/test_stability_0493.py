"""Regression tests for the 0.4.9.3 stabilization changes.
No Kodi runtime, accounts, provider network, or personal data needed.
Usage: python tests/test_stability_0493.py PATH_TO_ADDON
"""
import ast
import pathlib
import sys
import types
import unittest
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(sys.argv.pop(1)).resolve()
sys.path.insert(0, str(ROOT))
DEFAULT = ast.parse((ROOT / "default.py").read_text())
SERVICE = ast.parse((ROOT / "service.py").read_text())


def fn(name, namespace, tree=DEFAULT):
    namespace.setdefault("_marked",lambda label,row:label)
    if name == "show_catalog":
        fn("_page_number", namespace)
    nodes = ast.walk(tree)
    node = next(n for n in nodes if isinstance(n, ast.FunctionDef) and n.name == name)
    exec(compile(ast.Module(body=[node], type_ignores=[]), "<fixture>", "exec"), namespace)
    return namespace[name]


def folder_menu():
    rows = []
    ns = {"add_folder": lambda label, **q: rows.append((label, q))}
    for name in ("section_menu", "local_catalog", "era_menu", "news_menu", "my_cinema", "christmas_menu"):
        fn(name, ns)
    return rows, ns


def strings(tree):
    return {n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)}


class VerifiedPaths(unittest.TestCase):
    def test_direct_menu_routes_dispatch(self):
        dispatcher = set()
        for name in ("main", "child_dispatch"):
            node = next(n for n in DEFAULT.body if getattr(n, "name", "") == name)
            for n in ast.walk(node):
                if isinstance(n, ast.Compare) and isinstance(n.left, ast.Name) and n.left.id == "action":
                    for c in n.comparators:
                        dispatcher |= strings(c)
        direct = {n.value.value for n in ast.walk(DEFAULT)
                  if isinstance(n, ast.keyword) and n.arg == "action"
                  and isinstance(n.value, ast.Constant)}
        self.assertEqual(direct - dispatcher - {"home"}, set())
        self.assertIn("available_news", direct & dispatcher)
        self.assertIn("az", direct & dispatcher)
        self.assertTrue({"theatre", "theatre_other"} <= dispatcher)
        self.assertTrue({"tvguide", "tv_replay", "sport_numbers", "csfd_qr", "featured", "explore"} <= dispatcher)

    def test_settings_ids_for_literal_calls(self):
        ids = {x.get("id") for x in ET.parse(ROOT / "resources/settings.xml").iter("setting")}
        actual = set()
        for p in ROOT.rglob("*.py"):
            for n in ast.walk(ast.parse(p.read_text())):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.args and isinstance(n.args[0], ast.Constant):
                    if n.func.attr in {"getSetting", "getSettingBool", "getSettingInt", "setSetting", "setSettingBool", "setSettingInt"}:
                        actual.add(n.args[0].value)
        self.assertFalse(actual - ids)
        self.assertIn("sport_diagnostics", ids)
        self.assertEqual(len(ids - {None, "sport_diagnostics"}), 28)

    def test_language_news_routes_both_sections(self):
        rows, ns = folder_menu()
        for section in ("movies", "series"):
            rows.clear()
            ns["news_menu"](section)
            self.assertEqual({q["lang"] for _, q in rows if q["action"] == "language_news"},
                             {"cz_audio", "sk_audio", "cz_sub"})
            self.assertTrue(all(q["section"] == section for _, q in rows))

    def test_series_country_and_ranking_links(self):
        rows, ns = folder_menu()
        ns["local_catalog"]("series")
        self.assertEqual([q["mode"] for _, q in rows], ["cz_series", "sk_series", "best_cz_series"])
        self.assertEqual(rows[-1][1]["sort_csfd"], "1")

    def test_fairy_tale_era_links(self):
        rows, ns = folder_menu()
        ns["era_menu"]("fairy_cz")
        self.assertEqual([q["era"] for _, q in rows], ["", "2011", "2001", "1981", "1980"])

    def test_personal_menu(self):
        rows, ns = folder_menu()
        ns["my_cinema"]()
        self.assertEqual([q["action"] for _, q in rows],
                         ["continue", "mylist", "watched", "history", "completed", "completed"])


    def test_next_episode_yes_stops_then_opens_selection(self):
        from unittest.mock import Mock
        clock = [100.0]
        playing = [True]
        episode = {"next_q": "Test S01E02"}
        dialog = types.SimpleNamespace(closed=True, accepted=True, episode=episode)
        player = types.SimpleNamespace(viewer_current=lambda: True, viewer_is_child=lambda: False,
            next_launch=None, intro_dialog=None, next_item=episode, next_dialog=dialog, session=1,
            next_dialog_session=1, _video_sample=lambda: (490, 540), owned_key="owned",
            isPlaying=lambda: playing[0], getPlayingFile=lambda: "owned",
            stop=lambda: playing.__setitem__(0, False), open_next_episode=Mock())
        def dispose(cancel=True):
            old, player.next_dialog = player.next_dialog, None
            return old
        player._dispose_dialog = dispose
        ns = {"ADDON": types.SimpleNamespace(getSetting=lambda k: "true"),
              "time": types.SimpleNamespace(monotonic=lambda: clock[0]), "NEXT_SWITCH_TIMEOUT":15,
              "xbmcgui": types.SimpleNamespace(Dialog=lambda: types.SimpleNamespace(notification=lambda *a, **k: None)),
              "xbmc": types.SimpleNamespace(getCondVisibility=lambda *a: False),
              "playback": types.SimpleNamespace(media_key=lambda u: u)}
        tick = fn("tick_next_episode", ns, SERVICE)
        tick(player)
        self.assertFalse(playing[0])
        player.open_next_episode.assert_not_called()
        clock[0] += 1
        tick(player)
        player.open_next_episode.assert_called_once_with(episode)

    def test_next_episode_no_does_not_stop(self):
        from unittest.mock import Mock
        player = types.SimpleNamespace(viewer_current=lambda: True, viewer_is_child=lambda: False,
            next_launch=None, intro_dialog=None, next_item={}, next_dialog=types.SimpleNamespace(closed=True),
            session=1, next_dialog_session=1, _video_sample=lambda: (490,540),
            _dispose_dialog=lambda **kw: types.SimpleNamespace(accepted=False), stop=Mock(),
            open_next_episode=Mock())
        ns = {"ADDON":types.SimpleNamespace(getSetting=lambda k:"true")}
        fn("tick_next_episode", ns, SERVICE)(player)
        player.stop.assert_not_called()
        player.open_next_episode.assert_not_called()
        self.assertIsNone(player.next_launch)



class FixedPaths(unittest.TestCase):
    def test_movie_country_menu(self):
        rows, ns = folder_menu()
        ns["local_catalog"]("movies")
        self.assertEqual({q["mode"] for _, q in rows}, {"czsk_movies", "cz_movies", "sk_movies", "best_cz_movies"})
        self.assertEqual(rows[-1][1]["sort_csfd"], "1")

    def test_christmas_partition_menu(self):
        rows, ns = folder_menu()
        ns["section_menu"]("movies")
        self.assertTrue(any(q["action"] == "christmas_menu" for _, q in rows))
        rows.clear()
        ns["christmas_menu"]()
        self.assertEqual({q["mode"] for _, q in rows}, {"christmas_all", "christmas_cz", "christmas_foreign"})
        self.assertTrue(all(q["action"] == "era_menu" for _, q in rows))

    def test_mylist_identity_and_season_navigation(self):
        import tempfile
        from resources.lib import profile_rows
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = pathlib.Path(tmp.name)/"mylist.json"
        opened = []
        class LI:
            def __init__(self, **kw): pass
            def setArt(self, *args): pass
            def addContextMenuItems(self, *args): pass
        ns = {"load_mylist": lambda: profile_rows.read(path), "_mylist_path":lambda:path,"profile_rows":profile_rows,
              "xbmcgui": types.SimpleNamespace(Dialog=lambda: types.SimpleNamespace(notification=lambda *a: None),
                                               NOTIFICATION_INFO=1, ListItem=LI),
              "xbmcplugin": types.SimpleNamespace(addDirectoryItem=lambda h, q, *a: opened.append(q), setContent=lambda *a: None),
              "HANDLE": 1, "url_for": lambda **q: q, "set_info": lambda *a: None}
        fn("_list_identity", ns)
        add = fn("mylist_add", ns)
        profile_rows.edit(path,lambda rows:[{"section":"series", "name":"Test", "q":"Test"}])
        for ident in ("101", "102"):
            add({"section":"series", "name":"Test", "q":"Test", "tmdb_id":ident, "year":"2020"})
        self.assertEqual(len(profile_rows.read(path)), 3) # two distinct IDs plus untouched legacy
        fn("show_mylist", ns)("series")
        self.assertEqual([x["action"] for x in opened], ["tv_seasons", "tv_seasons", "search"])
        self.assertEqual([x["tmdb_id"] for x in opened[:2]], ["102", "101"])

    def test_ranked_catalog_display_off_and_empty_page_still_paginates(self):
        from resources.lib import ratings
        from unittest.mock import Mock
        nav, messages, called = Mock(), [], []
        def enrich(items, *args):
            called.append(args)
            return items
        ns = {"get_featured_catalog": lambda *a: ([{"name":"Test", "year":"2020", "tmdb_id":1}], True),
              "tmdb_key": lambda: "fixture", "load_watched": lambda: [], "load_completed":lambda: [], "load_progress":lambda: [],
              "viewing_index":lambda *a: {},
              "ADDON": types.SimpleNamespace(getSetting=lambda k: "false"),
              "_shared_path": lambda k: k,
              "ratings_mod": types.SimpleNamespace(enrich=enrich, ERRORS=[], csfd_ranked=ratings.csfd_ranked),
              "add_folder": lambda label, **kw: messages.append((label,kw)),
              "xbmcplugin": types.SimpleNamespace(setContent=lambda *a: None), "HANDLE":1,
              "add_info": lambda *a: None, "add_pagination_navigation": nav}
        self.assertTrue(fn("show_catalog", ns)({"section":"series","featured":"best_cz_series","sort_csfd":"1"}))
        self.assertTrue(called[0][3])
        self.assertTrue(nav.call_args.args[2])
        self.assertEqual(messages[0][1]["sort_csfd"], "0")

    def test_csfd_same_year_wrong_title_rejected(self):
        from resources.lib import ratings
        from unittest.mock import patch
        fixture = '<a href="/film/99-wrong/">Other</a> (2020)<a href="/film/123-test/">Test</a> (2020)'
        with patch.object(ratings, "_html", side_effect=[fixture, '<div class="film-rating-average">82 %</div>']) as get:
            result = ratings.csfd_info({"name":"Test","year":"2020"}, "movies")
        self.assertTrue(result[2].endswith("/film/123-test/"))
        self.assertTrue(get.call_args.args[0].endswith("/film/123-test/"))

    def test_csfd_reject_wrong_year_adjacent_and_ambiguous(self):
        from resources.lib import ratings
        from unittest.mock import patch
        for fixture in (
            '<a href="/film/1-test/">Test</a> (2019)<a href="/film/2-other/">Other</a> (2020)',
            '<a href="/film/1-test/">Test</a> (2020)<a href="/film/2-test/">Test</a> (2020)'
        ):
            with patch.object(ratings, "_html", return_value=fixture):
                with self.assertRaises(ratings.CsfdError):
                    ratings.csfd_info({"name":"Test","year":"2020"}, "movies")

    def test_csfd_reject_known_type_conflict(self):
        from resources.lib import ratings
        from unittest.mock import patch
        with patch.object(ratings,"_html",side_effect=['<a href="/film/1-test/">Test</a> (2020)', '<script>{"@type":"TVSeries"}</script><div class="film-rating-average">82 %</div>']):
            with self.assertRaises(ratings.CsfdError):
                ratings.csfd_info({"name":"Test","year":"2020"}, "movies")

    def test_resume_new_provider_exact_catalog_identity(self):
        sys.modules.setdefault("xbmcgui", types.SimpleNamespace())
        from resources.lib import playback
        previous = {"section":"movies","tmdb_id":"101","src":"webshare://fixture","position":350,"total":900}
        target = {"section":"movies","tmdb_id":"101"}
        self.assertEqual(playback.find_progress([previous], target, "hellspy://fixture"),previous)
        self.assertEqual(playback.find_progress([previous], dict(target,tmdb_id="102"), "hellspy://fixture"),{})
        self.assertEqual(playback.find_progress([previous], target, "hellspy://fixture", same_source_only=True),{})
        self.assertEqual(playback.find_progress([previous], {"section":"movies"}, "hellspy://fixture"),{})

    def test_resume_episode_separation(self):
        sys.modules.setdefault("xbmcgui", types.SimpleNamespace())
        from resources.lib import playback
        old={"section":"series","show_tmdb_id":"101","season":"1","episode":"2","src":"webshare://fixture","position":60}
        self.assertEqual(playback.find_progress([old], dict(old,episode="3"),"hellspy://fixture"),{})
        self.assertEqual(playback.find_progress([old], dict(old,season="2"),"hellspy://fixture"),{})
        self.assertEqual(playback.find_progress([old], old,"hellspy://fixture"),old)

    def test_explicit_next_completed_only_on_matching_session(self):
        sys.modules.setdefault("xbmcgui", types.SimpleNamespace())
        from resources.lib import playback
        from unittest.mock import Mock
        import time
        item = {"src":"https://example.invalid/fixture.mp4","play_key":playback.media_key("https://example.invalid/fixture.mp4")}
        for marker, expected in (((1,item["play_key"]),True),((2,item["play_key"]),False),(None,False)):
            import tempfile
            from resources.lib import profile_rows
            tmp = tempfile.TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            path = pathlib.Path(tmp.name)/"progress.json"
            profile_rows.edit(path,lambda rows:[item])
            player = types.SimpleNamespace(owned_key=item["play_key"], session=1, next_completed_key=marker,
                viewer_is_child=lambda:False, resume_target=0,last_save=0,viewer="main",
                getPlayingFile=lambda:item["src"],getTime=lambda:250.0,getTotalTime=lambda:300.0)
            ns = {"time":time,"playback":playback,"_clean_url":lambda u:u,"load_items":lambda v:[dict(item)],
                  "PROFILE":tmp.name,"profiles":Mock(personal_path=lambda *args:path),
                  "xbmc":Mock()}
            fn("save_items",ns,SERVICE)
            fn("capture",ns,SERVICE)(player,force=True,stopped=True)
            self.assertEqual(bool(profile_rows.read(path.with_name("completed.json"))), expected)
            self.assertEqual(len(profile_rows.read(path)),0 if expected else 1)

    def test_normal_play_never_calls_subtitle_search(self):
        node=next(n for n in DEFAULT.body if getattr(n,"name","")=="play_item")
        self.assertFalse(any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name)
            and n.func.id=="_prepare_external_subtitle" for n in ast.walk(node)))
        node=next(n for n in DEFAULT.body if getattr(n,"name","")=="prepare_subtitle_play")
        self.assertTrue(any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name)
            and n.func.id=="_prepare_external_subtitle" for n in ast.walk(node)))

    def test_subtitle_path_only_local_srt(self):
        import tempfile, os, re
        with tempfile.TemporaryDirectory() as d:
            filename="manual_"+"a"*20+".srt"
            (pathlib.Path(d)/filename).write_text("fixture")
            f=fn("_prepared_subtitle_path",{"os":os,"re":re,"_profile_root":lambda:d})
            self.assertEqual(f(filename),os.path.join(d,filename))
            self.assertEqual(f("../"+filename),"")
            self.assertEqual(f("settings.xml"),"")

    def test_country_catalog_preserves_eras(self):
        from resources.lib import catalogs
        from unittest.mock import patch
        rows=[{"id":1,"title":"Test","release_date":"1995-02-01","origin_country":["CZ"]},
              {"id":2,"title":"Other","release_date":"2020-02-01","origin_country":["CZ"]},
              {"id":3,"title":"Foreign","release_date":"1995-02-01","origin_country":["SK"]}]
        with patch.object(catalogs,"_tmdb",return_value={"results":rows,"total_pages":1}) as get:
            items,_=catalogs.get_featured_catalog("cz_movies",1,"fixture",era="1981")
        self.assertEqual([x["tmdb_id"] for x in items],[1])
        self.assertEqual(get.call_args.args[2]["primary_release_date.lte"],"2000-12-31")

if __name__ == "__main__":
    unittest.main(verbosity=2)
