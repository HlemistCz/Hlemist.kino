"""Integration boundaries of the 0.5.2.20 candidate. No accounts needed."""
import ast
import datetime
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

ROOT=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
from resources.lib import providers, tv_stations as tv
TREE=ast.parse((ROOT/"default.py").read_text(encoding="utf-8"))


def load(ns,*names):
    nodes=[n for n in TREE.body if isinstance(n,ast.FunctionDef) and n.name in names]
    exec(compile(ast.Module(body=nodes,type_ignores=[]),"default.py","exec"),ns)


class Audit(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=self.root/"news.json"
        self.ns=dict(time=time,json=json,os=os,language_news_path=lambda:str(self.path),
                     is_playable=lambda row:True,add_folder=Mock(),add_info=Mock(),ADDON=Mock())
        load(self.ns,"load_language_news","load_language_scan_state","_remember_language_news",
             "_track_codes","language_badge","show_language_news","_scan_language_news")

    def test_partial_languages(self):
        """Keep CZ/SK audio hints when only subtitles have been verified."""
        for code in ("CZ","SK"):
            row=dict(verified={"subs":["EN"]},tags=[code+" dabing"])
            self.ns["_remember_language_news"](dict(section="movies",strict="1",tmdb_id="1",q="Film"),[row])
            label=self.ns["language_badge"](row)
            self.assertIn(code,label)
            self.assertIn("odhad",label)
        rows=self.ns["load_language_news"]()
        self.assertEqual({r["lang"] for r in rows.values()},{"cz_audio","sk_audio"})
        self.assertFalse(any(r["verified"] for r in rows.values()))

    def test_verified_language_wins(self):
        """Ignore CZ filename when the verified track is EN."""
        self.ns["_remember_language_news"](dict(section="movies",strict="1",tmdb_id="1",q="Film"),
              [dict(verified={"audio":["EN"]},tags=["CZ dabing"])])
        self.assertFalse(self.path.exists())

    def test_news_series_scan(self):
        """Match 2x03 in language news and preserve the episode context."""
        ns=self.ns
        ns["ADDON"].getSetting.side_effect=lambda k:"true" if k=="hellspy_enabled" else ""
        ns.update(get_catalog=lambda *a,**k:([dict(name="Lajna",tmdb_id="2")],False),
                  tmdb_key=lambda:"key",get_tv_show=lambda *a:dict(last_episode_to_air=dict(
                  season_number=2,episode_number=3,name="Finále"),origin_country=["CZ"],
                  seasons=[dict(season_number=1,episode_count=8)]),search_all=providers.search_all,
                  load_probe_cache=lambda:{},_probe_cache_key=str,remember_language_news=ns["_remember_language_news"])
        with patch.object(providers,"hellspy_search",return_value=[dict(name="Lajna 2x03 CZ dabing.mkv"),
                                                                   dict(name="Lajna 1x03 SK dabing.mkv")]):
            self.assertEqual(ns["_scan_language_news"]("series",True),(1,0))
        rows=list(ns["load_language_news"]().values())
        self.assertEqual([r["lang"] for r in rows],["cz_audio"])
        self.assertEqual(rows[0]["params"]["absolute_episode"],11)
        self.assertEqual(rows[0]["params"]["episode_title"],"Finále")

    def test_no_providers(self):
        """Disabled providers offer settings and a return route."""
        self.ns["ADDON"].getSetting.return_value="false"
        self.ns["show_language_news"]("movies","cz_audio")
        self.assertEqual([c.kwargs["action"] for c in self.ns["add_folder"].call_args_list][-2:],["settings","home"])

    def test_corrupt_news(self):
        """Drop malformed cached entries and invalid scan timestamps."""
        self.path.write_text(json.dumps({"a":3,"b":{"params":None},"c":{"first":"bad","params":{"q":"q"}}}))
        Path(str(self.path)+".scan").write_text('{"movies":"x","movies_success":1e300,"series":4}')
        self.assertEqual(self.ns["load_language_news"](),{})
        self.assertEqual(self.ns["load_language_scan_state"](),{"series":4})

    def test_unicode_titles(self):
        """Distinct Japanese titles with the same digit remain distinct."""
        self.assertFalse(providers._matches_catalog_title("空 2 2021.mkv",["海 2"],"2021"))
        self.assertTrue(providers._matches_catalog_title("海 2 2021.mkv",["海 2"],"2021"))

    def test_empty_provider_response(self):
        """Empty playback URL must fail without overwriting resume history."""
        ns=self.ns
        ns.update(profiles=Mock(),_profile_root=Mock(),ACTIVE_PROFILE="main",xbmcplugin=Mock(),HANDLE=1,
                  xbmcgui=Mock(),_webshare_link=lambda x:" ",_log_provider_failure=Mock(),
                  FastShareLoginError=RuntimeError,save_progress=Mock(),add_watched=Mock())
        ns["profiles"].load.return_value={"active":"main"}
        ns["profiles"].is_child.return_value=False
        ns["xbmcgui"].Dialog.return_value.yesno.return_value=False
        load(ns,"play_item")
        ns["play_item"]({"src":"webshare://fixture"})
        self.assertFalse(ns["xbmcplugin"].setResolvedUrl.call_args.args[1])
        ns["save_progress"].assert_not_called()
        ns["add_watched"].assert_not_called()

    def test_tv_storage_full(self):
        """A failed cache replacement leaves the previous file and displays today's valid data."""
        day=datetime.date.today()
        path=self.root/"tv-stations-v3"/("filmove-"+day.isoformat()+".json")
        path.parent.mkdir()
        path.write_text("invalid")
        result={"5":["HBO",[[100,90,"Film",True]]]}
        with patch.object(tv.urllib.request,"urlopen") as request,patch.object(tv,"parse",return_value=result), \
             patch.object(tv.os,"replace",side_effect=OSError("disk full")):
            request.return_value.__enter__.return_value.read.return_value=b"fixture"
            self.assertEqual(tv.schedule(self.root,"filmove",day),result)
        self.assertEqual(list(path.parent.iterdir()),[path])
        self.assertEqual(path.read_text(),"invalid")


if __name__=="__main__":
    unittest.main()
