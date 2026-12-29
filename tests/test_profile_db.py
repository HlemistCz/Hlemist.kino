import json
import sqlite3
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

ROOT = Path(sys.argv.pop(1)).resolve() if __name__ == "__main__" and len(sys.argv)>1 and not sys.argv[1].startswith("-") else Path(__file__).resolve().parents[1]/"source/plugin.video.hlemistkino"
sys.path.insert(0,str(ROOT))
from resources.lib import profile_db as db, profile_rows as lists


class Migration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root/"mylist.json"
        self.database = self.root/db.DATABASE
        self.snapshot = Path(str(self.file)+db.BACKUP)
        self.old = [{"name":"Příběh","id":9},{"name":"Film","id":1}]
        self.file.write_text(json.dumps(self.old,indent=2),encoding="utf-8")

    def stored(self, name="mylist.json"):
        with closing(sqlite3.connect(self.database)) as con:
            return db._load(con,name)

    def test_existing_and_reopen(self):
        raw = self.file.read_bytes()
        for i in range(2):
            self.assertEqual(lists.read(self.file),self.old)
            self.assertEqual(self.stored(),self.old)
        self.assertEqual(self.snapshot.read_bytes(),raw)
        self.assertEqual(self.file.read_bytes(),raw)

    def test_legacy_roundtrip(self):
        lists.edit(self.file,lambda rows:rows+[{"id":2}])
        self.assertEqual(json.loads(self.file.read_bytes()),self.old+[{"id":2}])
        self.assertEqual(json.loads(self.snapshot.read_bytes()),self.old)
        # Simulate a legacy release replacing its JSON after downgrade.
        tmp = self.root/"legacy"
        tmp.write_text('[{"id":4}]')
        tmp.replace(self.file)
        self.assertEqual(lists.read(self.file),[{"id":4}])
        self.assertEqual(self.stored(),[{"id":4}])

    def test_deleted(self):
        lists.read(self.file)
        self.file.unlink()
        self.assertEqual(lists.read(self.file),[])
        self.assertEqual(self.stored(),[])

    def test_first_write(self):
        for name in db.FILES:
            p = self.root/name
            p.unlink(missing_ok=True)
            self.assertTrue(lists.edit(p,lambda rows:rows+[{"key":name}]))
            self.assertEqual(self.stored(name),[{"key":name}])

    def test_invalid_source(self):
        self.file.write_text("[")
        with self.assertRaises(ValueError):
            lists.read(self.file)
        self.assertFalse(self.database.exists())
        self.assertEqual(self.file.read_text(),"[")

    def test_failed_backup(self):
        with self.assertLogs(lists.__name__), patch.object(db,"_initial",side_effect=OSError(28,"full")):
            self.assertEqual(lists.read(self.file),self.old)
            self.assertFalse(self.database.exists())
        self.assertEqual(lists.read(self.file),self.old)
        self.assertEqual(self.stored(),self.old)

    def test_interrupted_transaction(self):
        lists.read(self.file)
        with self.assertLogs(lists.__name__), patch.object(db,"_load",side_effect=sqlite3.OperationalError("disk full")):
            lists.edit(self.file,lambda rows:[{"id":3}])
        self.assertEqual(self.stored(),self.old)
        self.assertEqual(lists.read(self.file),[{"id":3}])
        self.assertEqual(self.stored(),[{"id":3}])

    def test_future_version(self):
        with closing(sqlite3.connect(self.database)) as con:
            con.execute("PRAGMA user_version=9")
        with self.assertLogs(lists.__name__):
            self.assertEqual(lists.read(self.file),self.old)
        with closing(sqlite3.connect(self.database)) as con:
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0],9)

    def test_corrupt_database(self):
        self.database.write_bytes(b"broken"*200)
        with self.assertLogs(lists.__name__):
            lists.edit(self.file,lambda rows:rows+[{"id":5}])
            self.assertEqual(lists.read(self.file),self.old+[{"id":5}])

    def test_fast_path_validates_legacy_change(self):
        lists.edit(self.file, lambda rows:rows)
        self.assertEqual(db.read_matching(str(self.file),lists._finite_number),self.old)
        self.file.write_text('[{"id":7}]')
        self.assertIsNone(db.read_matching(str(self.file),lists._finite_number))
        self.assertEqual(lists.read(self.file),[{"id":7}])

    def test_tampered_sql_rows(self):
        lists.edit(self.file,lambda rows:rows)
        with closing(sqlite3.connect(self.database)) as con, con:
            con.execute("DELETE FROM entries")
        self.assertEqual(lists.read(self.file),self.old)
        self.assertEqual(self.stored(),self.old)

    def test_completion(self):
        p = self.root/"progress.json"
        entry = {"id":5}
        lists.edit(p,lambda rows:[entry])
        self.assertTrue(lists.complete(p,entry,entry,lambda a,b:a==b))
        self.assertEqual(self.stored("progress.json"),[])
        self.assertEqual(self.stored("completed.json"),[entry])
        self.assertEqual(lists.playback_snapshot(self.root),([],[entry]))

    def test_viewers(self):
        second=self.root/"viewers"/"b"/"mylist.json"
        lists.read(self.file)
        lists.edit(second,lambda rows:[{"id":7}])
        self.assertEqual(lists.read(second),[{"id":7}])
        self.assertEqual(self.stored(),self.old)

    def test_slow_writer(self):
        from threading import Event
        import time
        entered = Event()
        def slow(rows):
            entered.set()
            time.sleep(1.15)
            return rows + [{"id":30}]
        with ThreadPoolExecutor(2) as pool:
            writer = pool.submit(lists.edit,self.file,slow)
            self.assertTrue(entered.wait(4))
            self.assertTrue(lists.edit(self.file,lambda rows:rows+[{"id":31}]))
            self.assertTrue(writer.result())
        self.assertEqual(self.stored(),self.old+[{"id":30},{"id":31}])

    def test_concurrent_lists(self):
        def append(i):
            p = self.root/("history.json" if i%2 else "progress.json")
            lists.edit(p,lambda rows:rows+[{"id":i}])
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(append,range(40)))
        for n,name in enumerate(("progress.json","history.json")):
            self.assertEqual(sorted(r["id"] for r in self.stored(name)),list(range(n,40,2)))


if __name__ == "__main__":
    unittest.main()
