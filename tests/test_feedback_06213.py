MATRIX = ('Matrix.1999.1080p.BluRay.DD5.1.x264-GRP.mkv', 'Matrix.1999.1080p.BluRay.AAC2.0.x264.mkv', 'Matrix 1999 2160p 7.1 x265 CZ.mkv', 'Matrix.1999.DVDRip.XviD.MP3.CZ.avi', 'Matrix.1999.1080p.DD5.1.CZ.mkv', 'Matrix.1999.1080p.AAC2.0.CZ.mkv', 'Matrix.1999.3D.CZ.mkv', 'Matrix.1999.IMAX.REMASTERED.CZ.mkv', '[CZ] Matrix 1999 1080p.mkv', 'Matrix.1999.WEB.CZ.mkv')
import ast
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

root = Path(sys.argv.pop(1)).resolve()
sys.path.insert(0, str(root))
from resources.lib import providers as p, profile_rows, tvguide
from resources.lib.news_lock import locked
tree = ast.parse((root / "default.py").read_bytes())


def fn(name, **env):
    node = next(x for x in tree.body if getattr(x, "name", "") == name)
    exec(compile(ast.Module(body=[node], type_ignores=[]), "default.py", "exec"), dict(globals(), **env), env)
    return env[name]


class Feedback(unittest.TestCase):
    def test_matrix(self):
        for name in MATRIX:
            with self.subTest(name=name):
                self.assertTrue(p._matches_catalog_title(name, ["Matrix"], "1999"))

    def test_wrong_content(self):
        for suffix in ["2 1999", "2003", "Reloaded 2003", "1x05 1999", "S01E02 1999", "1x264 1999", "1999 trailer"]:
            self.assertFalse(p._matches_catalog_title("Matrix "+suffix, ["Matrix"], "1999", True))

    def test_friends(self):
        match = p._series_filter("Friends S02", ["Friends", "Přátelé"])
        for name in ["Přátelé S02E05.mkv", "Přátelé - Friends S02E05.mkv", "Friends S02E05 5 1 x264"]:
            self.assertTrue(match(name))
        self.assertFalse(match("Přátelé S03E05.mkv"))

    def test_count(self):
        common = dict(name="Friends S02E05", source="WebShare", ident="1")
        other = dict(common, name="Přátelé S02E05", ident="2")
        search = Mock(side_effect=[([common], [], ""), ([common,other], [], "")])
        addon = Mock()
        addon.getSetting.return_value = "true"
        cache = {}
        run = fn("_season_episode_file_counts", ADDON=addon, xbmcgui=Mock(),
                 _episode_file_cache_load=lambda:cache, _episode_file_cache_save=Mock(), search_all=search)
        self.assertEqual(run("Friends", 2, "7", "Přátelé"), {5:2})
        self.assertEqual([x[0][0] for x in search.call_args_list], ["Friends S02","Přátelé S02"])

    def test_menu(self):
        item = dict(section="movies", name="Matrix", q="Matrix", position=100)
        gui = Mock()
        run = fn("show_watched", load_progress=lambda:[item], load_completed=lambda:[item],
                 xbmcgui=gui, xbmcplugin=Mock(), _marked=Mock(), _episode_identity=lambda i:{},
                 url_for=Mock(), rating_offer=Mock(), playback=Mock(), set_info=Mock(),
                 _safe_history_seconds=int, fmt_duration=str, _replay_params=lambda *a,**k:{}, HANDLE=1)
        run("movies",True)
        menu = gui.ListItem.return_value.addContextMenuItems
        menu.assert_called_once()
        self.assertEqual(len(menu.call_args[0][0]),3)

    def test_language(self):
        badge = fn("language_badge", _track_codes=set)
        self.assertEqual(badge(dict(name="Pelíšky.1999.1080p.CZ.mkv")), "CZ (odhad)")
        self.assertNotIn("CZ", badge(dict(name="Movie.CZ",verified=dict(audio=["EN"],subs=[]))))

    def test_navigation(self):
        route = fn("_return_after_action")
        for action in ("clear_search_history","az","language_news","available_news"):
            dest = route(action,dict(mode="refresh",refresh="1",section="series",lang="cz_audio"))
            self.assertEqual(dest["section"],"series")
            self.assertIsNone(route(dest["action"],dest))

    def test_ct_lock(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tvguide.urllib.request,"urlopen") as request:
            folder = Path(tmp)/"ct-guide"
            folder.mkdir()
            with locked(str(folder/"request.guard")) as acquired:
                self.assertTrue(acquired)
                self.assertIn("minutu",tvguide.ct_day(tmp,"ct1",tvguide.dt.date.today())[1])
            request.assert_not_called()

    def test_no_hardlinks(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(profile_rows.os,"link",side_effect=OSError()):
            path = str(Path(tmp)/"rows.json")
            profile_rows._set(path, [])
            with patch.object(profile_rows,"_write") as write:
                self.assertEqual(profile_rows._current(path, True), [])
                write.assert_not_called()
            Path(path).write_text("{")
            with self.assertRaises(ValueError):
                profile_rows._current(path,True)

    def test_version(self):
        for agent in (p.UA, p.HELLSPY_UA):
            self.assertIn(p.ET.parse(root/"addon.xml").getroot().get("version"),agent)


if __name__ == "__main__":
    unittest.main()
