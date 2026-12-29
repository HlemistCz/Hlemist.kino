"""Synthetic crash and re-open checks for profile JSON staging and recovery."""
import os,sys,tempfile,subprocess,unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1] / "source/plugin.video.hlemistkino"
if __name__ == "__main__" and len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
    ROOT = Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
from resources.lib import profile_rows as p,profile_db as db

def sub(body,*args):
    return subprocess.run([sys.executable,'-B','-c',body,*map(str,args)],env=dict(os.environ,PYTHONPATH=str(ROOT)),capture_output=True,text=True,timeout=30)
class JsonCrash(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.folder=Path(t.name)
        self.h=self.folder/'history.json';self.f=self.folder/'mylist.json';self.secret='SYNTHETIC_DELETE_ME_JSON'
        self.row={'q':self.secret};p.edit(self.f,lambda r:[{'name':'Favorite'}])
    def clear(self):
        p.edit(self.h,lambda r:[]);self.assertEqual(p.read(self.h),[]);self.assertEqual(p.read(self.f),[{'name':'Favorite'}])
        candidates=[str(f.relative_to(self.folder)) for f in self.folder.rglob('*') if f.is_file() and not f.is_symlink() and self.secret.encode() in f.read_bytes()]
        self.assertFalse(candidates,str(candidates))
    def crash(self,target,mode):
        r=sub('''from resources.lib import profile_rows as p
import os,sys
old=os.replace
def stop(src,dst):
    if os.fspath(dst)==sys.argv[2]:
        if sys.argv[3]=='after': old(src,dst)
        os._exit(91)
    return old(src,dst)
os.replace=stop
p.edit(sys.argv[1],lambda r:[{'q':'SYNTHETIC_DELETE_ME_JSON'}])''',self.h,target,mode)
        self.assertEqual(r.returncode,91,r.stderr)
    def test_before_primary_replace(self):
        self.crash(self.h,'before');self.assertEqual(p.read(self.h),[]);self.clear()
    def test_after_primary_replace(self):
        self.crash(self.h,'after');self.assertEqual(p.read(self.h),[self.row]);self.clear()
    def test_before_mirror_replace(self):
        self.crash(str(self.h)+'.good','before');self.assertEqual(p.read(self.h),[self.row]);self.clear()
    def test_before_migration_snapshot_replace(self):
        self.crash(str(self.h)+db.BACKUP,'before');self.assertEqual(p.read(self.h),[self.row]);self.clear()
    def test_unrelated_temp_preserved(self):
        original=self.folder/'.hk-list-abcdefgh';original.write_text('unverified')
        p.edit(self.h,lambda r:[]);self.assertEqual(original.read_text(),'unverified')
    def test_scoped_cleanup_and_links(self):
        owned=self.folder/'.hk-list-history.json-abcdefgh';owned.write_text('staging')
        other=self.folder/'.hk-list-watched.json-abcdefgh';other.write_text('other')
        external=self.folder/'keep.txt';external.write_text('keep')
        symlink=self.folder/'.hk-list-history.json.good-abcdefgh';symlink.symlink_to(external)
        hard=self.folder/'.hk-snapshot-history.json-abcdefgh';os.link(external,hard)
        p.edit(self.h,lambda r:[])
        self.assertFalse(owned.exists());self.assertEqual(other.read_text(),'other')
        self.assertTrue(symlink.is_symlink());self.assertTrue(hard.exists());self.assertEqual(external.read_text(),'keep')
    def test_corrupt_primary_preserves_stage(self):
        p.edit(self.h,lambda r:[self.row]);self.h.write_bytes(b'bad')
        stage=self.folder/'.hk-list-history.json-abcdefgh';stage.write_text('staging')
        try:p.read(self.h)
        except ValueError:pass
        self.assertTrue(stage.exists())
    def test_watched_snapshot_and_mirror(self):
        self.h=self.folder/'watched.json'
        self.crash(str(self.h)+db.BACKUP,'before');self.assertEqual(p.read(self.h),[self.row]);self.clear()
if __name__=='__main__':unittest.main(verbosity=2)
