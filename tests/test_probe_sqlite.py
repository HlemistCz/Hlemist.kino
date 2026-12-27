from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import probe_sqlite as pilot


class Snapshot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name) / "probe.json"
        self.folder = self.src.parent / "trial"
        self.now = 1800000000
        self.key = "Žluťoučký ' ?"
        self.record = dict(t=self.now, audio=["CZ"], subs=["SK"], width=1920)
        self.write({self.key: self.record})

    def write(self, data):
        self.src.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def build(self):
        return pilot.snapshot(self.src, self.folder, self.now)

    def test_restore(self):
        original = self.src.read_bytes()
        with closing(sqlite3.connect(str(self.build()))) as db:
            self.assertEqual(pilot.lookup(db, self.key, self.now), self.record)
            self.assertIsNone(pilot.lookup(db, self.key, self.now + pilot.TTL))
        self.assertEqual(self.src.read_bytes(), original)
        restored = self.src.parent / "restored.json"
        restored.write_bytes((self.folder / "probe.json.bak").read_bytes())
        self.assertEqual(restored.read_bytes(), original)
        self.assertEqual(json.loads(restored.read_bytes())[self.key], self.record)

    def test_limits(self):
        data = {str(i): dict(t=self.now-i) for i in range(2010)}
        data.update(future=dict(t=self.now+1), bad=None)
        self.write(data)
        with closing(sqlite3.connect(str(self.build()))) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM probe").fetchone()[0], 2000)
            self.assertIsNone(pilot.lookup(db, "2000", self.now))
            self.assertIsNotNone(pilot.lookup(db, "1999", self.now))

    def test_bad_input(self):
        for raw in (b"{", b"[]"):
            self.src.write_bytes(raw)
            with self.assertRaises(ValueError):
                self.build()
            self.assertFalse(self.folder.exists())

    def test_no_overwrite(self):
        path = self.build()
        original = path.read_bytes()
        self.write({})
        with self.assertRaises(FileExistsError):
            self.build()
        self.assertEqual(path.read_bytes(), original)

    def test_failed_validation(self):
        with patch.object(pilot, "lookup", return_value=None), self.assertRaises(IOError):
            self.build()
        self.assertFalse((self.folder / "probe.db").exists())

    def test_changed_source(self):
        def change(*args):
            self.write({})
            return self.record
        with patch.object(pilot, "lookup", change), self.assertRaises(IOError):
            self.build()
        self.assertEqual(self.src.read_bytes(), b"{}")
        self.assertFalse((self.folder / "probe.db").exists())

    def test_transaction_failure(self):
        self.write({"ok": self.record, "bad": dict(t=self.now, width=float("nan"))})
        with self.assertRaises(ValueError):
            self.build()
        self.assertFalse((self.folder / "probe.db").exists())
        with closing(sqlite3.connect(str(self.folder / "building.db"))) as db:
            self.assertEqual(db.execute("SELECT name FROM sqlite_master").fetchall(), [])


if __name__ == "__main__":
    unittest.main()
