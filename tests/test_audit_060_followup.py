"""Profile backup failures and account changes during discovery."""
import ast
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(sys.argv.pop(1)).resolve() if __name__ == "__main__" and len(sys.argv)>1 and not sys.argv[1].startswith("-") else Path(__file__).resolve().parents[1]/"source/plugin.video.hlemistkino"
sys.path.insert(0,str(ROOT))
from resources.lib import news_db, profile_db, profile_rows


class Snapshot(unittest.TestCase):
    def test_broken_snapshot(self):
        for name in ("history.json", "watched.json"):
            for raw in (b"[",b"\xff",b'{"bad":1}',b'[null]'):
                with self.subTest(name=name,raw=raw), tempfile.TemporaryDirectory() as folder:
                    path = Path(folder)/name
                    saved = Path(str(path)+profile_db.BACKUP)
                    rows = [{"q":"private"}]
                    profile_rows.edit(path,lambda _:rows)
                    saved.write_bytes(raw)
                    self.assertEqual(profile_rows.read(path),rows)
                    saved.write_bytes(raw)
                    self.assertTrue(profile_rows.edit(path,lambda r:r+[{"q":"next"}]))
                    self.assertEqual(profile_rows.read(path),rows+[{"q":"next"}])
                    self.assertTrue(profile_rows.edit(path,lambda _:[]))
                    self.assertEqual(json.loads(saved.read_bytes()),[])
                    self.assertEqual(profile_rows.read(path),[])

    def test_backup_io_error(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"history.json"
            profile_rows.edit(path,lambda _:[{"q":"ok"}])
            real = profile_rows._read
            def unavailable(p):
                if str(p).endswith(profile_db.BACKUP):
                    raise PermissionError("locked")
                return real(p)
            with self.assertLogs(profile_rows.__name__), patch.object(profile_rows,"_read",unavailable):
                self.assertEqual(profile_rows.read(path),[{"q":"ok"}])
                self.assertTrue(profile_rows.edit(path,lambda r:r+[{"q":"new"}]))
            self.assertEqual(len(profile_rows.read(path)),2)


class Handoff(unittest.TestCase):
    def test_waiter_gets_next_turn(self):
        from concurrent.futures import ThreadPoolExecutor
        from contextlib import contextmanager
        from threading import Event
        with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(1) as pool:
            path = os.path.join(folder, "mylist.json")
            waiting = Event()
            real = profile_rows.locked

            @contextmanager
            def observe(name):
                with real(name) as acquired:
                    if name == path + ".rows" and not acquired:
                        waiting.set()
                    yield acquired

            def append(i):
                return profile_rows.edit(path, lambda rows:rows+[{"id":i}])

            with patch.object(profile_rows,"locked",observe):
                with profile_rows._exclusive(path):
                    other = pool.submit(append,1)
                    self.assertTrue(waiting.wait(2))
                self.assertTrue(append(2))
                self.assertTrue(other.result(timeout=5))
            self.assertEqual(profile_rows.read(path),[{"id":1},{"id":2}])


class Account(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.viewer = "one"
        self.cfg = dict(webshare_enabled="true",webshare_user="alpha",webshare_token="first")
        self.profiles = Mock()
        self.profiles.active.side_effect = lambda _:self.viewer
        self.profiles.directory.side_effect = self.directory
        names = {"_news_path","_movie_cache","recheck_news","language_news_path",
                 "remember_language_news","_remember_language_news","load_language_news",
                 "scan_language_news","_scan_language_news","load_language_scan_state",
                 "_news_settings","_track_codes"}
        tree = ast.parse((ROOT/"default.py").read_bytes())
        tree.body = [f for f in tree.body if getattr(f,"name","") in names]
        self.env = dict(time=time,os=os,json=json,profiles=self.profiles,ACTIVE_PROFILE=self.viewer,
                        _profile_root=lambda:str(self.root),ADDON=Mock(),xbmc=Mock(),
                        search_all=Mock(),is_playable=lambda row:True,
                        get_catalog=lambda *a,**kw:([dict(name="Film",tmdb_id="9",year="2026")],False),
                        load_probe_cache=dict,_probe_cache_key=str,tmdb_key=lambda:"key")
        self.env["ADDON"].getSetting.side_effect=lambda k:self.cfg.get(k,"")
        exec(compile(tree,"default","exec"),self.env)
        self.path = self.env["language_news_path"]()
        self.params = dict(section="movies",strict="1",q="Film 2026",name="Film",tmdb_id="9")
        self.rows = [dict(name="Film",url="webshare://abc",source="WebShare",tags=["CZ dabing"])]
        self.old = dict(self.cfg)
        self.db = self.env["_news_path"](self.viewer)
        self.stamp = int(time.time())-23000
        news_db.availability(self.db,self.cfg,"movies",self.params,self.rows,[],self.stamp)
        self.env["search_all"].return_value=(self.rows,[],None)

    def directory(self,root,viewer):
        d = Path(root)/viewer
        d.mkdir(exist_ok=True)
        return str(d)

    def run_check(self):
        self.env["recheck_news"]("movies",lambda:False)

    def test_switch_during_request(self):
        def switch(*a,**kw):
            self.cfg.update(webshare_user="beta",webshare_token="second")
            return self.rows,[],None
        self.env["search_all"].side_effect = switch
        self.run_check()
        self.assertFalse(self.env["load_language_news"]())
        self.assertFalse(news_db.availability(self.db,self.cfg,"movies"))
        self.assertEqual(news_db.availability(self.db,self.old,"movies")[0]["stamp"],self.stamp)

    def test_switch_after_sql_before_json(self):
        real=self.env["_movie_cache"]
        def switch(*a,**kw):
            result=real(*a,**kw)
            self.cfg.update(webshare_user="beta")
            return result
        self.env["_movie_cache"]=switch
        self.run_check()
        self.assertFalse(self.env["load_language_news"]())

    def test_viewer_switch_after_sql(self):
        def switch(*a,**kw):
            self.viewer="two"
        self.env["_movie_cache"]=switch
        self.run_check()
        self.assertFalse(self.env["load_language_news"]())

    def test_switch_while_merging(self):
        def change(row):
            self.cfg.update(webshare_user="beta")
            return True
        self.env["is_playable"]=change
        self.run_check()
        self.assertFalse(self.env["load_language_news"]())
        self.assertFalse(Path(self.env["language_news_path"]()+".tmp").exists())

    def test_first_scan_switch_before_save(self):
        def switch():
            self.cfg.update(webshare_user="beta")
            return {}
        self.env["load_probe_cache"]=switch
        self.env["scan_language_news"]("movies",True,lambda:False)
        self.assertFalse(self.env["load_language_news"]())
        self.assertFalse(Path(self.path+".scan").exists())

    def test_token_change_during_serialization(self):
        real = json.dump
        self.cfg["webshare_user"] = ""
        news_db.availability(self.db,self.cfg,"movies",self.params,self.rows,[],self.stamp)
        original = self.env["language_news_path"]()
        def switch(*a, **kw):
            real(*a, **kw)
            self.cfg["webshare_token"] = "new-token"
        with patch.object(json,"dump",switch):
            self.run_check()
        self.assertEqual(self.cfg["webshare_token"],"new-token")
        self.assertFalse(Path(original).exists())
        self.assertFalse(Path(original+".tmp").exists())
        self.assertFalse(self.env["load_language_news"]())
        self.assertFalse(news_db.availability(self.db,self.cfg,"movies"))

    def test_token_refresh_does_not_change_owner(self):
        def refresh(q,settings,**kw):
            settings["webshare_token"]="renewed-by-service"
            return self.rows,[],None
        self.env["search_all"].side_effect=refresh
        self.assertEqual(self.env["scan_language_news"]("movies",True,lambda:False),(1,0))
        self.env["ADDON"].setSetting.assert_called_once_with("webshare_token","renewed-by-service")
        self.assertEqual(len(self.env["load_language_news"]()),1)
        self.assertTrue(Path(self.path+".scan").is_file())

    def test_normal_refresh(self):
        self.run_check()
        self.assertEqual(len(self.env["load_language_news"]()),1)
        self.assertTrue(Path(self.path).is_file())
        self.assertGreater(news_db.availability(self.db,self.cfg,"movies")[0]["stamp"],self.stamp)


if __name__=="__main__":
    unittest.main()
