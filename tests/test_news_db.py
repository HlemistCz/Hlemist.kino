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

    def test_future(self):
        con=sqlite3.connect(self.path)
        con.execute("pragma user_version=9")
        con.close()
        self.assertEqual(self.read(),[])

if __name__=="__main__":
    unittest.main()
