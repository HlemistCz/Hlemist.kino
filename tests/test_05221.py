"""Profile persistence and archive matching regression checks."""
import ast
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import types
import unittest
from unittest.mock import Mock, patch

ROOT=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
sys.modules.setdefault("xbmcgui",types.SimpleNamespace())
from resources.lib import playback, profile_rows as store, providers

class Rows(unittest.TestCase):
    def test_invalid_number_recovers_mirror(self):
        for token in ("NaN", "Infinity", "-Infinity", "1e999"):
            with self.subTest(token=token):
                store.edit(self.path, lambda rows: [self.orig])
                raw = '[{"position":' + token + '}]'
                self.path.write_text(raw)
                self.assertEqual(store.read(self.path), [self.orig])
                self.assertIn(raw, [p.read_text() for p in self.root.glob("*.damaged-*")])

    def test_invalid_mirror_cannot_replace_broken_primary(self):
        self.path.write_text("[")
        Path(str(self.path)+".good").write_text('[{"position":NaN}]')
        with self.assertRaises(ValueError):
            store.edit(self.path, lambda rows: [])
        self.assertEqual(self.path.read_text(), "[")

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=self.root/"progress.json"
        self.orig={"src":"local","position":55,"play_key":"old"}
        self.ns=dict(PROFILE=self.root,profiles=Mock(personal_path=lambda root,user,file:root/file),
                     playback=playback,time=time,xbmc=Mock())
        nodes=[n for n in ast.parse((ROOT/"service.py").read_bytes()).body
               if isinstance(n,ast.FunctionDef) and n.name in ("record_completed","save_items")]
        exec(compile(ast.Module(body=nodes,type_ignores=[]),"service","exec"),self.ns)

    def test_two_processes(self):
        """Four writers update the same list, all 80 distinct rows survive."""
        code="""import sys,time
sys.path.insert(0,sys.argv[1])
from resources.lib import profile_rows as s
def append(rows):
    time.sleep(.002)
    return rows+[dict(id=int(sys.argv[3])*20+i)]
for i in range(20):
    s.edit(sys.argv[2],append)
"""
        path=self.root/"mylist.json"
        workers=[subprocess.Popen([sys.executable,"-B","-c",code,str(ROOT),str(path),str(i)]) for i in range(4)]
        self.assertEqual([w.wait(timeout=20) for w in workers],[0]*4)
        self.assertEqual(sorted(r["id"] for r in store.read(path)),list(range(80)))

    def test_late_capture_preserves_newer_items(self):
        """An old progress snapshot must not overwrite an unrelated new film."""
        other=dict(src="other",position=12)
        store.edit(self.path,lambda rows:[other,self.orig])
        edited=dict(self.orig,position=77)
        self.assertTrue(self.ns["save_items"]([edited],"main",original=self.orig))
        self.assertEqual(store.read(self.path),[other,edited])
        self.assertFalse(self.ns["save_items"]([],"main",original=self.orig,completed=self.orig))
        self.assertFalse((self.root/"completed.json").exists())
        self.assertEqual(store.read(self.path),[other,edited])

    def test_deleted_stays_deleted(self):
        """Delayed player callback never resurrects a removed entry."""
        store.edit(self.path,lambda rows:[self.orig])
        store.edit(self.path,lambda rows:[])
        self.assertFalse(self.ns["save_items"]([self.orig],"main",original=self.orig))
        self.assertEqual(store.read(self.path),[])

    def test_completed_and_remaining(self):
        """Only the matching item moves to completed history."""
        store.edit(self.path,lambda rows:[self.orig,dict(src="other")])
        self.assertTrue(self.ns["save_items"]([],"main",original=self.orig,completed=self.orig))
        self.assertEqual(store.read(self.path),[dict(src="other")])
        saved=store.read(self.root/"completed.json")
        self.assertEqual([r["src"] for r in saved],["local"])
        self.assertNotIn("play_key",saved[0])

    def test_repair(self):
        """Recover last good revision and retain corrupt bytes."""
        store.edit(self.path,lambda rows:[self.orig])
        self.path.write_bytes(b"{broken")
        self.assertEqual(store.read(self.path),[self.orig])
        self.assertEqual(next(self.root.glob("*.damaged-*")).read_bytes(),b"{broken")
        self.assertEqual(json.loads(self.path.read_bytes()),[self.orig])

    def test_corrupt_without_backup(self):
        """Never overwrite the original with an empty list if no recovery exists."""
        self.path.write_bytes(b'[null]')
        with self.assertRaises(ValueError):
            store.edit(self.path,lambda rows:[])
        self.assertEqual(self.path.read_bytes(),b'[null]')

    def test_no_space(self):
        """A failed replacement leaves previous data readable."""
        store.edit(self.path,lambda rows:[self.orig])
        with patch.object(store.os,"replace",side_effect=OSError("disk full")), self.assertRaises(OSError):
            store.edit(self.path,lambda rows:[])
        self.assertEqual(store.read(self.path),[self.orig])

    def test_year_uncertain(self):
        """A missing year is uncertain, an explicit conflicting year is excluded."""
        hits=[dict(name="Duna."+s+".mkv",source="HellSpy",ident=s) for s in ("CZ","2021.CZ","1984.CZ")]
        with patch.object(providers,"hellspy_search",return_value=hits):
            rows,_,_=providers.search_all("Duna 2021",dict(webshare_enabled="false",fastshare_enabled="false"),
                                          strict_titles=["Duna"],include_uncertain=True)
        self.assertEqual({r["ident"]:bool(r.get("uncertain_movie")) for r in rows},{"CZ":True,"2021.CZ":False})

if __name__=="__main__":
    unittest.main()
