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
    addon.getSetting.side_effect = lambda k: dict(hellspy_enabled="true", fastshare_enabled="true",
                                                  tmdb_api_key="fixture").get(k, "false")
    rows, calls = [], []
    xbmcgui.Dialog().select.return_value = -1
    xbmcgui.ListItem.side_effect = lambda label="", **kw: MagicMock(label=label)
    xbmcplugin.addDirectoryItem.side_effect = lambda h, u, li, folder: rows.append([u, str(li.label), folder])
    urllib.request.urlopen = MagicMock(side_effect=AssertionError("network"))
    from resources.lib import providers, catalogs, maintenance
    maintenance.is_paused = lambda: False

    def get(u, *args, **kwargs):
        if "cinemeta" in u:
            return {"metas": [{"name": "DramaOne", "genres": ["Drama"]},
                              {"name": "ComedyTwo", "genres": ["Comedy"]}]}
        if mode == "broken_genre":
            return {"results": [None, {"title": "GoodDrama", "genre_ids": [18, {}],
                                        "overview": {}, "id": 17}], "total_pages": None}
        if mode == "broken_page":
            return {"results": [None, "bad"]}
        if mode.startswith("broken") and "/tv/42" in u:
            if "/season/" in u:
                return {"episodes": [{"episode_number": "?", "name": "Bad"},
                                     {"episode_number": 2, "name": "GoodEpisode",
                                      "runtime": {}, "still_path": 12, "air_date": []}]}
            if mode == "broken_empty":
                return {"name": TITLE, "seasons": [None, {}, {"season_number": -1}]}
            return {"name": TITLE, "seasons": [None, {"season_number": "bad"},
                    {"season_number": 1, "episode_count": "?", "poster_path": {}}]}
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
        raise providers.FastShareLoginError("session")

    def hell(*args, **kwargs):
        calls.append("hell")
        return [] if mode == "empty" else [dict(name="Vraždy.v.Midsomeru.S01E01.CZ.mkv",
                                                 source="HellSpy", ident="11", url="hellspy://11/abc")]

    catalogs._get = get
    providers.fastshare_search = fast
    providers.hellspy_search = hell
    entry = Path(root) / "default.py"
    exec(compile(entry.read_bytes(), str(entry), "exec"), {"__name__": "__main__", "__file__": str(entry)})
    assert all(row[0].startswith(BASE) for row in rows), rows
    print(json.dumps(dict(rows=rows, calls=calls, end=str(xbmcplugin.endOfDirectory.call_args),
                          alerts=str(xbmcgui.Dialog().notification.call_args_list),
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

    def link(self, page, **match):
        for url, label, folder in page["rows"]:
            if all(route(url).get(k) == v for k, v in match.items()):
                return url
        self.fail(str(page)[:900])

    def test_broken_seasons(self):
        page = self.visit(action="tv_seasons", tmdb_id="42", name=TITLE, mode="broken")
        self.link(page, action="tv_episodes", season="1")
        self.assertEqual(len([r for r in page["rows"] if route(r[0]).get("action")=="tv_episodes"]), 1)

    def test_broken_episodes(self):
        page = self.visit(action="tv_episodes", tmdb_id="42", show_name=TITLE, season="1", mode="broken")
        self.link(page, action="search", episode="2")
        self.assertNotIn("Bad", str(page["rows"]))

    def test_broken_genre(self):
        page = self.visit(action="catalog_notice", section="movies", period="genre", genre="Drama", mode="broken_genre")
        self.assertIn("GoodDrama", str(page["rows"]))

    def test_broken_page(self):
        page = self.visit(action="catalog_notice", section="movies", period="genre", genre="Drama", mode="broken_page")
        self.assertIn("DramaOne", str(page["rows"]))

    def test_broken_empty(self):
        page = self.visit(action="tv_seasons", tmdb_id="42", name=TITLE, mode="broken_empty")
        self.link(page, action="search", files="1", q=TITLE)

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
        self.assertIn("4K", self.visit(action="result_filter", q="other")["choices"])
        self.assertNotIn("4K", self.visit(action="result_filter", q=TITLE)["choices"])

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
        self.link(page, files="1")
        self.assertIn("Fast", page["alerts"])


if __name__ == "__main__":
    unittest.main()
