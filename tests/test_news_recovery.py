import ast
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "source/plugin.video.hlemistkino"


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "news"
        self.env = dict(os=os, json=json, time=time,
                        language_news_path=lambda: str(self.path),
                        ADDON=Mock(), tmdb_key=lambda: "test",
                        get_catalog=Mock(), load_probe_cache=dict,
                        search_all=Mock(), is_playable=lambda row: True,
                        _probe_cache_key=str, _track_codes=lambda x: [],
                        load_language_news=lambda: json.loads(self.path.read_text()) if self.path.exists() else {})
        self.env["ADDON"].getSetting.side_effect = lambda k: "true" if k == "fastshare_enabled" else ""
        tree = ast.parse((ROOT / "default.py").read_text(encoding="utf8"))
        tree.body = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name in
                     ("_scan_language_news", "load_language_scan_state", "_remember_language_news")]
        exec(compile(tree, "default.py", "exec"), self.env)
        self.env["remember_language_news"] = self.env["_remember_language_news"]
        self.env["get_catalog"].return_value = ([dict(name="Old", year="1985", tmdb_id=1)], False)
        self.env["search_all"].return_value = ([dict(tags=["CZ dabing"])], [], None)

    def scan(self):
        return self.env["_scan_language_news"]("movies", True)

    def test_outage_and_return(self):
        self.assertEqual(self.scan(), (1, 0))
        before = self.path.read_bytes()
        get = self.env["get_catalog"]
        normal = get.return_value
        get.return_value = ([], False)
        self.assertEqual(self.scan(), (0, 1))
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.env["load_language_scan_state"]()["movies"], 1)
        get.return_value = normal
        self.env["search_all"].return_value = ([dict(tags=["CZ dabing", "SK dabing", "CZ tit."])], [], None)
        self.assertEqual(self.scan(), (1, 0))
        self.assertEqual(len(json.loads(self.path.read_text())), 3)

    def test_backup(self):
        self.env["get_catalog"].return_value = (type("Backup", (list,), {"notice": "offline"})([{}]), False)
        self.assertEqual(self.scan(), (0, 1))
        self.assertEqual(self.env["load_language_scan_state"](), {})

    def service(self, playing, enabled):
        kodi, addon, catalogue = Mock(), Mock(), Mock()
        monitor = kodi.Monitor.return_value
        monitor.abortRequested.return_value = False
        monitor.waitForAbort.side_effect = [False, False, True]
        kodi.Player.return_value.isPlaying.side_effect = lambda: playing and monitor.waitForAbort.call_count == 1
        addon.Addon.return_value.getSetting.return_value = enabled
        with patch.dict(sys.modules, xbmc=kodi, xbmcaddon=addon, default=catalogue):
            runpy.run_path(str(ROOT / "news_service.py"))["run"]()
        return [c.args[0] for c in monitor.waitForAbort.call_args_list], [c.args[0] for c in catalogue.scan_language_news.call_args_list]

    def test_resume(self):
        self.assertEqual(self.service(True, "true"), ([60, 30, 900], ["movies", "series"]))

    def test_disabled(self):
        self.assertEqual(self.service(False, "false")[1], [])

if __name__ == "__main__":
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        ROOT = Path(sys.argv.pop(1))
    unittest.main()
