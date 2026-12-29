"""Offline regression checks for the 0.6.0 profile and news audit."""
import ast
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from contextlib import closing
from unittest.mock import Mock

root = Path(sys.argv.pop(1)).resolve() if __name__=="__main__" and len(sys.argv)>1 and not sys.argv[1].startswith("-") else Path(__file__).resolve().parents[1]/"source/plugin.video.hlemistkino"
sys.path.insert(0,str(root))
from resources.lib import news_db as news, profile_db as db, profile_rows as lists


class Audit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder/"news.sqlite"
        self.cfg = dict(webshare_enabled="true",webshare_token="session-alpha",hellspy_enabled="true")
        self.params = dict(section="movies",strict="1",tmdb_id="42",q="Demo")
        self.item = dict(name="Demo",url="webshare://first",source="WebShare")

    def record(self,stamp,rows):
        news.reconcile(self.path,42,self.cfg,rows,[],stamp)
        news.availability(self.path,self.cfg,"movies",self.params,rows,[],stamp)

    def saved(self):
        return news.reconcile(self.path,42,self.cfg,[],["WebShare: down","HellSpy: down"],30)

    def hits(self):
        return news.availability(self.path,self.cfg,"movies",now=30)

    def test_logout_and_account_switch(self):
        self.record(1,[self.item])
        self.assertNotIn(b"session-alpha",self.path.read_bytes())
        for token in ("","session-beta"):
            self.cfg["webshare_token"]=token
            self.assertFalse(self.saved())
            self.assertFalse(self.hits())

    def test_delayed_response(self):
        self.record(10.9,[self.item])
        self.record(10.1,[dict(self.item,url="webshare://wrong")])
        self.record(10.2,[])
        self.assertEqual(self.saved()[0]["url"],self.item["url"])
        self.assertEqual(self.hits()[0]["stamp"],10.9)

    def test_late_after_empty(self):
        self.record(12,[])
        self.record(11,[self.item])
        self.assertFalse(self.saved())
        self.assertFalse(self.hits())

    def test_bad_cache_row(self):
        self.record(1,[self.item,dict(source="HellSpy",url="hellspy://1/demo",name="Demo")])
        for bad in ("[","null","42"):
            with closing(sqlite3.connect(self.path)) as conn,conn:
                conn.execute("UPDATE hits SET payload=? WHERE payload NOT LIKE '%HellSpy%'",(bad,))
            self.assertEqual([r["source"] for r in self.saved()],["HellSpy"])

    def test_profile_clock(self):
        names = {"language_news_path","load_language_scan_state","language_scan_due"}
        tree = ast.parse((root/"default.py").read_bytes())
        tree.body = [f for f in tree.body if getattr(f,"name","") in names]
        profiles = Mock()
        profiles.directory.side_effect=lambda folder,viewer: str(self.folder/viewer)
        ns=dict(time=time,json=json,os=os,profiles=profiles,_profile_root=lambda:str(self.folder),
                _news_settings=lambda:self.cfg)
        exec(compile(tree,"default","exec"),ns)
        for viewer in ("a","b"):
            (self.folder/viewer).mkdir()
            profiles.active.return_value=viewer
            self.assertTrue(ns["language_scan_due"]("movies"))
            Path(ns["language_news_path"]()+".scan").write_text(json.dumps(
                dict(scoped=1,movies_last=time.time(),movies=10)))
            self.assertFalse(ns["language_scan_due"]("movies"))
        self.cfg["webshare_token"]="another"
        self.assertTrue(ns["language_scan_due"]("movies"))
        self.assertFalse(ns["load_language_scan_state"]())

    def test_partial_history_clear(self):
        h = self.folder/"history.json"
        lists.edit(h,lambda rows:[{"q":"removed"},{"q":"keep"}])
        lists.edit(h,lambda rows:rows[1:])
        backup=Path(str(h)+db.BACKUP)
        self.assertEqual(json.loads(backup.read_bytes()),[{"q":"keep"}])
        lists.edit(h,lambda rows:[])
        self.assertEqual(json.loads(backup.read_bytes()),[])

    def test_existing_deleted_history(self):
        h = self.folder/"history.json"
        lists.edit(h,lambda rows:[])
        backup=Path(str(h)+db.BACKUP)
        backup.write_text('[{"q":"removed-by-previous-release"}]')
        self.assertEqual(lists.read(h),[])
        self.assertEqual(json.loads(backup.read_bytes()),[])

    def test_rebuild_after_corruption(self):
        for name in db.FILES:
            lists.edit(self.folder/name,lambda rows:[{"name":name}])
        target=self.folder/db.DATABASE
        target.write_bytes(b"damaged")
        self.assertEqual(lists.read(self.folder/"progress.json"),[{"name":"progress.json"}])
        with closing(sqlite3.connect(target)) as conn:
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchall(),[("ok",)])
            for name in db.FILES:
                self.assertEqual(db._load(conn,name),[{"name":name}])
        self.assertEqual(next(self.folder.glob(".hk-quarantine-*")).read_bytes(),b"damaged")


if __name__=="__main__":
    unittest.main()
