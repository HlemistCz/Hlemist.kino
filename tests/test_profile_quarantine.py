"""Profile repair must not retain deleted private rows in derived SQL copies."""
import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

root = Path(sys.argv.pop(1)).resolve() if __name__ == "__main__" and len(sys.argv)>1 and not sys.argv[1].startswith("-") else Path(__file__).resolve().parents[1]/"source/plugin.video.hlemistkino"
sys.path.insert(0,str(root))
from resources.lib import profile_db as db, profile_rows as lists


class Quarantine(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.target=self.folder/db.DATABASE
        self.h=self.folder/"history.json"
        self.w=self.folder/"watched.json"
        self.f=self.folder/"mylist.json"
        self.marker="SYNTHETIC_DELETE_ME"
        lists.edit(self.h,lambda rows:[{"q":self.marker}])
        lists.edit(self.w,lambda rows:[{"name":self.marker}])
        lists.edit(self.f,lambda rows:[{"name":"Keep favorite"}])

    def damage(self):
        raw=bytearray(self.target.read_bytes())
        raw[:16]=b"not sqlite!!!!!!"
        self.target.write_bytes(raw)

    def test_partial_delete_retries_cleanup_after_two_interruptions(self):
        stage = self.folder / ".hk-profile-rebuild-abcdef12"
        stage.mkdir()
        (stage / db.DATABASE).write_bytes(self.target.read_bytes())
        journal = self.folder / ".hk-completion.json"
        journal.write_text("pending")
        lists.edit(self.h, lambda rows: [{"q": "keep"}])
        self.assertTrue(stage.exists())
        journal.unlink()
        with patch.object(os, "unlink", side_effect=PermissionError):
            self.assertEqual(lists.read(self.h), [{"q": "keep"}])
        self.assertTrue(stage.exists())
        self.assertEqual(lists.read(self.h), [{"q": "keep"}])
        self.assertFalse(stage.exists())

    def test_staging_link_and_linked_children_are_preserved(self):
        other = self.folder / "other"
        other.mkdir()
        original = other / db.DATABASE
        original.write_bytes(b"keep")
        (self.folder / ".hk-profile-rebuild-abcdef12").symlink_to(other, target_is_directory=True)
        stage = self.folder / ".hk-profile-rebuild-abcdef13"
        stage.mkdir()
        os.link(original, stage / db.DATABASE)
        lists.edit(self.h, lambda rows: [])
        self.assertEqual(original.read_bytes(), b"keep")
        self.assertTrue((stage / db.DATABASE).exists())

    def test_rebuild_clear_history_preserves_favorites(self):
        self.damage()
        self.assertEqual(lists.read(self.h),[{"q":self.marker}])
        self.assertEqual(lists.read(self.f),[{"name":"Keep favorite"}])
        self.assertTrue(lists.edit(self.h,lambda rows:[]))
        self.assertTrue(lists.edit(self.w,lambda rows:[]))
        self.assertEqual(lists.read(self.h),[])
        self.assertEqual(lists.read(self.w),[])
        self.assertNotIn(self.marker.encode(),self.target.read_bytes())
        self.assertFalse(list(self.folder.glob(".hk-quarantine-*")))
        with closing(sqlite3.connect(self.target)) as sql:
            self.assertEqual(db._load(sql,"mylist.json"),[{"name":"Keep favorite"}])

    def test_repair_failure_preserves_original_and_json(self):
        self.damage()
        damaged=self.target.read_bytes()
        canonical={name:(self.folder/name).read_bytes() for name in ("history.json","watched.json","mylist.json")}
        with patch.object(db.os,"replace",side_effect=OSError("simulated failed replacement")):
            with self.assertRaises(OSError):
                db._repair(str(self.target),lists._sync_dir)
        self.assertEqual(self.target.read_bytes(),damaged)
        for name,value in canonical.items():
            self.assertEqual((self.folder/name).read_bytes(),value)
        self.assertEqual(lists.read(self.f),[{"name":"Keep favorite"}])

    def test_legacy_redundant_quarantine_pruned_on_history_clear(self):
        old=self.folder/".hk-quarantine-abcdef12"
        old.write_bytes(self.target.read_bytes())
        self.assertIn(self.marker.encode(),old.read_bytes())
        unrelated=self.folder/".hk-quarantine-user-file"
        unrelated.write_bytes(b"keep")
        neighbor=self.folder/"other-profile"
        neighbor.mkdir()
        (neighbor/old.name).write_bytes(b"keep too")
        lists.edit(self.h,lambda rows:[])
        self.assertFalse(old.exists())
        self.assertEqual(unrelated.read_bytes(),b"keep")
        self.assertEqual((neighbor/old.name).read_bytes(),b"keep too")
        self.assertEqual(lists.read(self.f),[{"name":"Keep favorite"}])

    def test_legacy_quarantine_kept_if_canonical_invalid(self):
        old=self.folder/".hk-quarantine-abcdef12"
        old.write_bytes(self.target.read_bytes())
        original=self.f.read_bytes()
        self.f.write_bytes(b"invalid JSON")
        lists.edit(self.h,lambda rows:[])
        self.assertTrue(old.exists())
        self.f.write_bytes(original)
        self.assertEqual(lists.read(self.h),[])
        self.assertFalse(old.exists())
        self.assertEqual(lists.read(self.f),[{"name":"Keep favorite"}])

    def test_legacy_quarantine_symlink_not_touched(self):
        target=self.folder/"unrelated.json"
        target.write_text("unchanged")
        link=self.folder/".hk-quarantine-abcdefgh"
        os.symlink(target,link)
        lists.edit(self.w,lambda rows:[])
        self.assertEqual(target.read_text(),"unchanged")
        self.assertTrue(link.is_symlink())

if __name__=="__main__":
    unittest.main()
