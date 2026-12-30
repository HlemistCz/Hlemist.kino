"""Kodi JSON-RPC fixtures, never contact external catalogues."""
import json
from pathlib import Path
import tempfile
import unittest
import sys
from unittest.mock import patch, Mock

ROOT = Path(sys.argv.pop(1)).resolve()
sys.path.insert(0, str(ROOT))
from resources.lib import kodi_index as k, profiles, lifecycle, az_menu


class Integration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.idx = k.index_for(self.root, "main", "movies")
        self.raw = [dict(movieid=i, title="Číslo %d" % i, year=2020, genre=["Fantasy" if i%2 else "Drama"],
                         tag=["alias:Test %d" % i], streamdetails={"audio":[{"language":"ces"}]})
                    for i in range(1,8)]

    def rpc(self, payload):
        request = json.loads(payload)
        self.assertNotIn("file", request["params"]["properties"])
        lim = request["params"]["limits"]
        a, b = lim["start"], min(lim["end"], len(self.raw))
        key = "movies" if request["method"].endswith("Movies") else "tvshows"
        return json.dumps({"result": {key:self.raw[a:b], "limits":dict(start=a,end=b,total=len(self.raw))}})

    def sync(self, stop=lambda:False, progress=lambda n,t:None):
        return k.refresh(self.root,"main","movies",self.rpc,stop,progress,size=2)

    def test_bad_rows_across_pages(self):
        self.raw[0]["year"] = 3000
        self.raw[1]["title"] = ""
        self.raw[3]["genre"] = ["https://invalid"]
        self.assertEqual(self.sync(), 4)
        self.assertEqual(self.idx.status("main","movies")["count"], 4)
        self.raw = [dict(x, title="") for x in self.raw]
        with self.assertRaises(k.CatalogIndexError):
            self.sync()
        self.assertEqual(self.idx.status("main","movies")["count"], 4)

    def test_global_combination(self):
        self.sync()
        rows, more = self.idx.browse("main","movies",initial="C",genre="Fantasy",language="cs",
                                     query="test",year=2020,size=2,page=2)
        self.assertEqual([x["id"] for x in rows], ["5","7"])
        self.assertFalse(more)
        self.assertEqual(self.idx.options("main","movies","languages"), ["cs"])

    def test_incomplete(self):
        self.sync()
        for bad in ([], self.raw+[self.raw[0]], [dict(self.raw[0], title="https://invalid")]):
            self.raw = bad
            with self.assertRaises(ValueError):
                self.sync()
            self.assertEqual(self.idx.status("main","movies")["revision"], 1)

    def test_resume_changed_prefix(self):
        paused = []
        with self.assertRaises(ValueError):
            self.sync(lambda:bool(paused),lambda n,t:paused.append(n))
        self.assertTrue(Path(self.idx.path+".stage").exists())
        self.assertIsNone(self.idx.status("main","movies"))
        self.raw[0]["title"]="Aktuální"
        self.assertEqual(self.sync(),7)
        self.assertEqual(self.idx.browse("main","movies")[0][0]["title"],"Aktuální")

    def test_resume_reuses_validated_rows(self):
        paused = []
        with self.assertRaises(ValueError):
            self.sync(lambda:bool(paused),lambda n,t:paused.append(n))
        with patch.object(k,"_row",wraps=k._row) as prepare:
            self.assertEqual(self.sync(),7)
            self.assertEqual(prepare.call_count,5)

    def test_disk(self):
        self.sync()
        with patch.object(k.shutil,"disk_usage",return_value=Mock(free=0)),self.assertRaises(ValueError):
            self.sync()
        self.assertEqual(self.idx.status("main","movies")["revision"],1)

    def test_switch(self):
        self.sync()
        other = profiles.create(self.root,"Druhý","main")
        with self.assertRaises(ValueError):
            self.sync(progress=lambda n,t:profiles.switch(self.root,other,"main"))
        self.assertEqual(self.idx.status("main","movies")["revision"],1)
        self.assertIsNone(k.index_for(self.root,other,"movies").status(other,"movies"))
        with self.assertRaises(ValueError):
            k.index_for(self.root,"main","movies")

    def test_child(self):
        child = profiles.create(self.root,"Dítě","main",child=True,pin="127643")
        profiles.switch(self.root,child,"main")
        with self.assertRaises(ValueError):
            k.index_for(self.root,child,"movies")

    def test_history(self):
        history = Path(self.root)/"history.json"
        history.write_bytes(b'[{"q":"test"}]')
        for version in ("0.5.2.27","0.6.1","0.5.2.27"):
            lifecycle.prepare(self.root,version)
            self.sync()
            self.assertEqual(history.read_bytes(),b'[{"q":"test"}]')

    def test_tv(self):
        self.raw = [dict(tvshowid=10,title="Život",tag=["lang:sk"])]
        k.refresh(self.root,"main","series",self.rpc,lambda:False,lambda n,t:None)
        idx = k.index_for(self.root,"main","series")
        self.assertEqual(idx.browse("main","series",initial="Z",language="sk")[0][0]["title"],"Život")
        self.assertIsNone(self.idx.status("main","movies"))

    def test_menu(self):
        self.sync()
        ui = Mock(ACTIVE_PROFILE="main")
        ui._profile_root.return_value = self.root
        params = dict(section="movies",_viewer="main")
        az_menu.show(ui,params)
        ui.add_folder.assert_any_call("C", action="az",section="movies",initial="C",mode="list")
        az_menu.show(ui,dict(params,mode="list",initial="C",query="test 7"))
        ui.add_folder.assert_called_with("Číslo 7 (2020)",action="movie_search",section="movies",q="Číslo 7 (2020)")
        with self.assertRaises(ValueError):
            az_menu.show(ui,dict(params,_viewer="other"))


if __name__ == "__main__":
    unittest.main()
