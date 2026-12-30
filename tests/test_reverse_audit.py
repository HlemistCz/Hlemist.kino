"""Reverse audit of public HK: offline fixtures, no provider accounts or network.

Former defect reproductions now enforce their corrected behavior.
Usage: python tests/test_reverse_audit.py PATH_TO_ADDON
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
        from unittest.mock import Mock
        namespace.update(_shared_path=str, load_completed=list, load_progress=list,
                         viewing_index=lambda *args: {}, xbmcplugin=Mock(), HANDLE=1, add_info=Mock())
        namespace.setdefault("add_pagination_navigation", Mock())
        fn("_page_number", namespace)
    nodes = ast.walk(tree)
    node = next(n for n in nodes if isinstance(n, ast.FunctionDef) and n.name == name)
    exec(compile(ast.Module(body=[node], type_ignores=[]), "<fixture>", "exec"), namespace)
    return namespace[name]


def folder_menu():
    rows = []
    ns = {"add_folder": lambda label, **q: rows.append((label, q))}
    for name in ("section_menu", "local_catalog", "era_menu", "news_menu", "my_cinema"):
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


class RegressionChecks(unittest.TestCase):
    def test_movie_country_options(self):
        rows, ns = folder_menu()
        ns["section_menu"]("movies")
        self.assertEqual(next(q for _, q in rows if q["action"] == "local_catalog")["section"], "movies")
        rows.clear()
        ns["local_catalog"]("movies")
        self.assertEqual({q["mode"] for _, q in rows}, {"czsk_movies", "cz_movies", "sk_movies", "best_cz_movies"})

    def test_christmas_partition_linked(self):
        rows, ns = folder_menu()
        ns["section_menu"]("movies")
        self.assertTrue(any(q["action"] == "christmas_menu" for _, q in rows))
        rows.clear()
        fn("christmas_menu", ns)()
        self.assertEqual({q["mode"] for _, q in rows}, {"christmas_all", "christmas_cz", "christmas_foreign"})

    def test_mylist_preserves_identity_and_season_navigation(self):
        saved, opened = [], []
        class LI:
            def __init__(self, **kw): pass
            def setArt(self, *args): pass
            def addContextMenuItems(self, *args): pass
        ns = {"load_mylist": lambda: saved[:], "_save_mylist": lambda items: saved.__setitem__(slice(None), items),
              "xbmcgui": types.SimpleNamespace(Dialog=lambda: types.SimpleNamespace(notification=lambda *a: None),
                                               NOTIFICATION_INFO=1, ListItem=LI),
              "xbmcplugin": types.SimpleNamespace(addDirectoryItem=lambda h, q, *a: opened.append(q),
                                                  setContent=lambda *a: None),
              "HANDLE": 1, "url_for": lambda **q: q, "set_info": lambda *a: None}
        ns["_mylist_path"] = lambda:"fixture"
        ns["profile_rows"] = types.SimpleNamespace(edit=lambda path,change:ns["_save_mylist"](change(saved[:])))
        if any(isinstance(n,ast.FunctionDef) and n.name=="_list_identity" for n in DEFAULT.body):
            fn("_list_identity",ns)
        fn("mylist_add", ns)({"section":"series", "name":"Test", "q":"Test", "tmdb_id":"101", "year":"2020"})
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["tmdb_id"], "101")
        fn("show_mylist", ns)("series")
        self.assertEqual(opened[0]["action"], "tv_seasons")
        self.assertEqual(opened[0]["tmdb_id"], "101")

    def test_ranking_independent_of_display_switch(self):
        from resources.lib import ratings
        messages, called = [], []
        ns = {
            "get_featured_catalog": lambda *a: ([{"name":"Test", "year":"2020", "tmdb_id":1}], True),
            "tmdb_key": lambda: "fixture", "load_watched": lambda: [],
            "ADDON": types.SimpleNamespace(getSetting=lambda k: "false" if k == "show_ratings" else ""),
            "ratings_mod": types.SimpleNamespace(enrich=lambda *a: called.append(a) or a[0], ERRORS=[], csfd_ranked=ratings.csfd_ranked),
            "add_folder": lambda label, **kw: messages.append((label,kw)),
        }
        result = fn("show_catalog", ns)({"section":"series", "featured":"best_cz_series", "sort_csfd":"1"})
        self.assertTrue(result)
        self.assertTrue(called[0][4])
        self.assertIn("TMDb", messages[0][0])

    def test_empty_ranked_page_keeps_pagination(self):
        from resources.lib import ratings
        from unittest.mock import Mock
        nav, messages = Mock(), []
        ns = {"get_featured_catalog": lambda *a: ([{"name":"Test", "year":"2020"}], True),
              "tmdb_key": lambda: "fixture", "load_watched": lambda: [],
              "ADDON": types.SimpleNamespace(getSetting=lambda k: "true"),
              "_shared_path": lambda k: k,
              "ratings_mod": types.SimpleNamespace(enrich=lambda items,*a: items, ERRORS=[], csfd_ranked=ratings.csfd_ranked),
              "add_folder": lambda label, **kw: messages.append((label,kw)),
              "add_pagination_navigation": nav}
        self.assertIs(fn("show_catalog", ns)({"section":"series","featured":"best_cz_series","sort_csfd":"1"}), True)
        self.assertTrue(nav.call_args.args[2])
        self.assertEqual(messages[0][1]["sort_csfd"], "0")

    def test_manual_stop_preserves_progress(self):
        sys.modules.setdefault("xbmcgui", types.SimpleNamespace())
        sys.modules.setdefault("xbmcvfs", types.SimpleNamespace())
        from resources.lib import playback
        from unittest.mock import Mock
        import time
        item = {"src":"https://example.invalid/fixture.mp4", "play_key":playback.media_key("https://example.invalid/fixture.mp4")}
        saved, completed = Mock(), Mock()
        player = types.SimpleNamespace(owned_key=item["play_key"], resume_target=0, last_save=0, viewer="main",
                                       getPlayingFile=lambda:item["src"], getTime=lambda:250.0,
                                       getTotalTime=lambda:300.0)
        ns = {"time":time, "playback":playback, "_clean_url":lambda u:u, "load_items":lambda v:[item],
              "save_items":saved, "record_completed":completed}
        fn("capture", ns, SERVICE)(player, force=True, stopped=True)
        completed.assert_not_called()
        self.assertEqual(saved.call_args.args[0][0]["position"], 250)

if __name__ == "__main__":
    unittest.main(verbosity=2)
