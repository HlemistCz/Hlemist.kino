import sys
import tempfile
import unittest
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "source/plugin.video.hlemistkino"
if __name__=="__main__" and len(sys.argv)>1 and not sys.argv[1].startswith("-"):
    root = Path(sys.argv.pop(1))
sys.path.insert(0,str(root))
from resources.lib import news_db as db


class Database(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"news.sqlite"
        self.cfg = dict(webshare_enabled="true",webshare_user="private-name",webshare_pass="secret-pass",hellspy_enabled="true")
        self.row = dict(source="WebShare",url="webshare://abc",name="Film",tags=["CZ dabing"],token="secret-token")
        self.err = ["WebShare: timeout"]
        db.reconcile(self.path,1,self.cfg,[self.row],[],10)

    def read(self,t=11):
        return db.reconcile(self.path,1,self.cfg,[],self.err,t)

    def test_restart(self):
        self.assertEqual(self.read()[0]["cached_at"],10)
        self.assertEqual(self.read(12)[0]["tags"],["CZ dabing"])

    def test_expire(self):
        self.assertEqual(self.read(10+db.TTL),[])

    def test_empty(self):
        db.reconcile(self.path,1,self.cfg,[],[],11)
        self.assertEqual(self.read(12),[])

    def test_accounts(self):
        self.cfg["webshare_user"]="other"
        self.assertEqual(self.read(),[])

    def test_disabled(self):
        self.cfg["webshare_enabled"]="false"
        self.assertEqual(self.read(),[])

    def test_profile(self):
        self.path = self.path.with_name("other.sqlite")
        self.assertEqual(self.read(),[])

    def test_partial(self):
        live=dict(source="HellSpy",url="hellspy://12/abcd",name="Film")
        result=db.reconcile(self.path,1,self.cfg,[live],self.err,12)
        self.assertEqual(result[0],live)
        self.assertEqual(len(result),2)
        self.assertEqual(db.reconcile(self.path,1,self.cfg,[],["HellSpy: timeout"],13)[0]["url"],live["url"])

    def test_private(self):
        rows=[dict(self.row,url="https://host/file|Cookie=secret-cookie"),
              dict(self.row,protected=True),dict(self.row,uncertain_movie=True)]
        db.reconcile(self.path,2,self.cfg,rows,[],11)
        self.assertEqual(db.reconcile(self.path,2,self.cfg,[],self.err,12),[])
        for value in (b"secret",b"private-name"):
            self.assertNotIn(value,self.path.read_bytes())

    def test_concurrent(self):
        def write(i):
            db.reconcile(self.path,i,self.cfg,[self.row],[],11)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(write,range(1,21)))
        with sqlite3.connect(self.path) as con:
            self.assertEqual(con.execute("select count(*) from hits").fetchone()[0],20)
        con.close()

    def test_concurrent_canonical_cache(self):
        # Exercise the actual Kodi cache name as well as the alternate fixture.
        self.path = self.path.with_name(db.CACHE)
        self.test_concurrent()

    def test_future(self):
        con=sqlite3.connect(self.path)
        con.execute("pragma user_version=9")
        con.close()
        self.assertEqual(self.read(),[])

    def discover(self, rows=None, errors=(), now=10, **extra):
        p = dict(section="movies",strict="1",tmdb_id="1",q="Demo 2026")
        p.update(extra)
        return db.availability(self.path,self.cfg,p["section"],p,
                               [self.row] if rows is None else rows,errors,now)

    def hits(self, section="movies", now=15):
        return db.availability(self.path,self.cfg,section,now=now)

    def test_merge_and_expiry(self):
        self.discover()
        self.discover([self.row,dict(source="HellSpy",url="hellspy://23/hash")],now=12)
        self.assertEqual(len(self.hits()),1)
        self.assertEqual(set(self.hits()[0]["sources"]),{"WebShare","HellSpy"})
        self.assertEqual(self.hits()[0]["first"],10)
        self.assertEqual(self.hits(now=12+db.TTL),[])

    def test_provider_failure(self):
        self.discover()
        self.discover([],self.err,12)
        self.assertEqual(self.hits()[0]["stamp"],10)
        self.discover([],[],14)
        self.assertFalse(self.hits())

    def test_fastshare_no_credentials(self):
        self.cfg["fastshare_enabled"]="true"
        self.discover([dict(source="FastShare",url="https://cdn/file|Cookie=secret-cookie")],token="secret-token")
        self.assertEqual(self.hits()[0]["sources"],["FastShare"])
        self.assertNotIn(b"secret",self.path.read_bytes())
        self.cfg["fastshare_enabled"]="false"
        self.assertFalse(self.hits())

    def test_episode_identity(self):
        for ep in (1,2):
            self.discover(section="series",show_tmdb_id=1,season=2,episode=ep)
        self.assertEqual(len(self.hits("series")),2)
        self.assertFalse(self.hits())
        db.reconcile(self.path,"1:2:1",self.cfg,[self.row],[],10)
        self.assertFalse(db.reconcile(self.path,"1:2:2",self.cfg,[],self.err,12))
        self.assertTrue(db.reconcile(self.path,"1:2:1",self.cfg,[],self.err,12))

    def test_skip_invalid(self):
        for flag in ("protected","uncertain_movie","cached_at"):
            self.discover([dict(self.row,**{flag:True})])
            self.assertFalse(self.hits())

    def test_sort(self):
        self.discover()
        self.discover(tmdb_id="2",now=11)
        self.discover(now=12)
        self.assertEqual([h["params"]["tmdb_id"] for h in self.hits()],["2","1"])

    def test_scope(self):
        self.discover()
        self.cfg["webshare_user"]="another"
        self.assertFalse(self.hits())

    def test_background_refresh_and_link(self):
        import ast
        import os
        import time
        from unittest.mock import Mock
        tree = ast.parse((root/"default.py").read_bytes())
        tree.body = [f for f in tree.body if getattr(f,"name","") in
                     ("recheck_news","available_news","_movie_cache","_news_path")]
        directory = str(self.path.parent)
        ns = dict(ACTIVE_PROFILE="main", _profile_root=lambda:directory, profiles=Mock(),
                  os=os, time=time, xbmc=Mock(), _news_settings=lambda:self.cfg,
                  add_folder=Mock(), add_info=Mock(), remember_language_news=Mock(), search_all=Mock())
        ns["profiles"].directory.return_value = directory
        ns["profiles"].active.return_value = "main"
        exec(compile(tree,"default","exec"),ns)
        self.path = ns["_news_path"]("main")
        for section in ("movies","series"):
            self.discover(section=section, show_tmdb_id="2", season=1, episode=2,
                          show_name="Demo", search_name="Demo", now=int(time.time())-23000)
            ns["available_news"](section)
            route = ns["add_folder"].call_args_list[-2].kwargs
            self.assertEqual((route["action"],route["files"],route["discovery"]),("search","1","1"))
            ns["search_all"].reset_mock()
            ns["recheck_news"](section,lambda:True)
            ns["search_all"].assert_not_called()
            ns["search_all"].return_value = ([],self.err,"")
            ns["recheck_news"](section,lambda:False)
            self.assertEqual(len(self.hits(section,now=None)),1)
            ns["search_all"].return_value = ([],[],"")
            ns["recheck_news"](section,lambda:False)
            self.assertFalse(self.hits(section,now=None))

if __name__=="__main__":
    unittest.main()
