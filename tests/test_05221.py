"""Profile persistence and archive matching regression checks."""
import ast
import json
import os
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
from resources.lib.news_lock import LockBusy
def append(rows):
    time.sleep(.002)
    return rows+[dict(id=int(sys.argv[3])*20+i)]
for i in range(20):
    for attempt in range(4):
        try:
            s.edit(sys.argv[2],append)
            break
        except LockBusy:
            if attempt == 3: raise
            print("LOCK_BUSY_RETRY", file=sys.stderr, flush=True)
            time.sleep(.025*(attempt+1))
"""
        path=self.root/"mylist.json"
        workers=[subprocess.Popen([sys.executable,"-B","-c",code,str(ROOT),str(path),str(i)],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE) for i in range(4)]
        outputs=[w.communicate(timeout=45) for w in workers]
        self.assertEqual([w.returncode for w in workers],[0]*4,[stderr.decode("utf-8","replace") for _,stderr in outputs])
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

    def test_complete_rejects_journal_write_failure(self):
        """Before the durable commit, neither list changes."""
        store.edit(self.path,lambda rows:[self.orig])
        with patch.object(store.os,"replace",side_effect=OSError("disk full")):
            self.assertFalse(self.ns["save_items"]([],"main",original=self.orig,completed=self.orig))
        self.assertEqual(store.read(self.path),[self.orig])
        self.assertFalse((self.root/"completed.json").exists())
        self.assertFalse((self.root/store._JOURNAL).exists())

    def test_complete_after_primary_write_failure(self):
        """Committed move is still one logical item during a write fault."""
        store.edit(self.path,lambda rows:[self.orig])
        done=self.root/"completed.json"
        original_write=store._write
        def fail_progress(path,rows):
            if os.fspath(path)==str(self.path):
                raise OSError("disk full")
            return original_write(path,rows)
        with patch.object(store,"_write",side_effect=fail_progress):
            self.assertTrue(self.ns["save_items"]([],"main",original=self.orig,completed=self.orig))
            self.assertEqual(store.read(self.path),[])
            self.assertEqual(len(store.read(done)),1)
            self.assertTrue((self.root/store._JOURNAL).exists())
            with self.assertRaises(OSError):
                store.edit(self.path,lambda rows:[self.orig])
            with self.assertRaises(OSError):
                store.playback_snapshot(self.root)
        self.assertEqual(store.read(self.path),[])
        self.assertEqual(len(store.read(done)),1)
        self.assertFalse((self.root/store._JOURNAL).exists())

    def test_complete_restarts_after_process_death(self):
        """A killed service after progress removal replays its durable journal."""
        store.edit(self.path,lambda rows:[self.orig])
        code="""import os,sys
sys.path.insert(0,sys.argv[1])
from resources.lib import profile_rows as s
from resources.lib import playback
path=sys.argv[2]; original=s.read(path)[0]; write=s._write
from unittest.mock import patch
def crash(p,rows):
    if p.endswith('completed.json'):
        os._exit(37)
    return write(p,rows)
with patch.object(s,'_write',side_effect=crash):
    s.complete(path,original,dict(src='local'),playback.same_progress_item)
"""
        env=dict(os.environ)
        # playback module imports Kodi GUI; fixture uses stub in subprocess.
        code=code.replace('from resources.lib import playback','import types; sys.modules["xbmcgui"]=types.SimpleNamespace()\nfrom resources.lib import playback')
        proc=subprocess.run([sys.executable,"-B","-c",code,str(ROOT),str(self.path)],env=env,timeout=20)
        self.assertEqual(proc.returncode,37)
        self.assertTrue((self.root/store._JOURNAL).exists())
        self.assertEqual(json.loads(self.path.read_text()),[])
        self.assertEqual(store.read(self.root/"completed.json"),[dict(src="local")])
        self.assertEqual(store.read(self.path),[])
        self.assertFalse((self.root/store._JOURNAL).exists())

    def test_legacy_replacement_cannot_revive_old_mirror(self):
        """Stable .19 write_progress uses os.replace, leaving old mirror generation."""
        store.edit(self.path,lambda rows:[self.orig])
        new=dict(self.orig,position=72)
        playback.write_progress(str(self.path),[new])
        self.path.write_text("{broken")
        with self.assertRaises(ValueError):
            store.read(self.path)
        self.assertEqual(self.path.read_text(),"{broken")
        # Once the valid newer generation is observed, it becomes recoverable.
        playback.write_progress(str(self.path),[new])
        self.assertEqual(store.read(self.path),[new])
        self.path.write_text("{broken")
        self.assertEqual(store.read(self.path),[new])

    def test_no_hardlink_support_fails_closed(self):
        """Unsupported profile filesystems remain writable, not stale-recoverable."""
        with patch.object(store.os,"link",side_effect=OSError("unsupported")):
            self.assertTrue(store.edit(self.path,lambda rows:[self.orig]))
            self.assertEqual(store.read(self.path),[self.orig])
        self.path.write_text("{broken")
        with self.assertRaises(ValueError):
            store.read(self.path)
        self.assertEqual(self.path.read_text(),"{broken")

    def test_mirror_anchor_unlink_failure_preserves_successful_primary(self):
        store.edit(self.path,lambda rows:[self.orig])
        newer=dict(self.orig,position=10)
        unlink=store.os.unlink
        def fail_anchor(path,*args,**kwargs):
            if os.fspath(path).endswith(".anchor"):
                raise PermissionError("synthetic anchor failure")
            return unlink(path,*args,**kwargs)
        with patch.object(store.os,"unlink",side_effect=fail_anchor):
            self.assertTrue(store.edit(self.path,lambda rows:[newer]))
            self.assertEqual(store.read(self.path),[newer])
            self.path.write_text("{broken")
            with self.assertRaises(ValueError):
                store.read(self.path)
        self.assertEqual(self.path.read_text(),"{broken")

    def test_pending_journal_refuses_newer_legacy_rows(self):
        """A rollback while a transaction is unresolved cannot erase new writes."""
        store.edit(self.path,lambda rows:[self.orig])
        original_write=store._write
        def fail_completed(path,rows):
            if os.fspath(path).endswith("completed.json"):
                raise OSError("disk full")
            return original_write(path,rows)
        with patch.object(store,"_write",side_effect=fail_completed):
            self.assertTrue(self.ns["save_items"]([],"main",original=self.orig,completed=self.orig))
        new=dict(src="new",position=33)
        playback.write_progress(str(self.path),[new])
        with self.assertRaises(ValueError):
            store.read(self.path)
        self.assertEqual(json.loads(self.path.read_text()),[new])
        self.assertTrue((self.root/store._JOURNAL).exists())

    def test_year_uncertain(self):
        """A missing year is uncertain, an explicit conflicting year is excluded."""
        hits=[dict(name="Duna."+s+".mkv",source="HellSpy",ident=s) for s in ("CZ","2021.CZ","1984.CZ")]
        with patch.object(providers,"hellspy_search",return_value=hits):
            rows,_,_=providers.search_all("Duna 2021",dict(webshare_enabled="false",fastshare_enabled="false"),
                                          strict_titles=["Duna"],include_uncertain=True)
        self.assertEqual({r["ident"]:bool(r.get("uncertain_movie")) for r in rows},{"CZ":True,"2021.CZ":False})

if __name__=="__main__":
    unittest.main()
