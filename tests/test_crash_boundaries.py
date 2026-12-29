"""Synthetic interruption and process-concurrency checks; no network or Kodi accounts."""
import os,sys,sqlite3,tempfile,time,subprocess,unittest, concurrent.futures
from contextlib import closing
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1] / "source/plugin.video.hlemistkino"
if __name__ == "__main__" and len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
    ROOT = Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
from resources.lib import profile_db as db, profile_rows as p, news_db as n
def sub(body,*args):
    return subprocess.run([sys.executable,'-B','-c',body,*map(str,args)],
        env=dict(os.environ,PYTHONPATH=str(ROOT)),capture_output=True,text=True,timeout=60)
class CrashBoundaries(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.folder=Path(t.name);self.secret="SYNTHETIC_DELETE_ME_CRASH"
        self.h=self.folder/"history.json";self.f=self.folder/"mylist.json";self.sql=self.folder/db.DATABASE
        p.edit(self.h,lambda r:[{"q":self.secret}]);p.edit(self.f,lambda r:[{"name":"Favorite"}])
    def damage(self):
        raw=bytearray(self.sql.read_bytes());raw[:16]=b'not sqlite!!!!!!';self.sql.write_bytes(raw)
    def clear_and_check(self):
        p.edit(self.h,lambda r:[]);self.assertEqual(p.read(self.h),[])
        self.assertEqual(p.read(self.f),[{"name":"Favorite"}])
        remnants=[str(x.relative_to(self.folder)) for x in self.folder.rglob("*")
                    if x.is_file() and not x.is_symlink() and self.secret.encode() in x.read_bytes()]
        self.assertFalse(remnants,"Deleted history remains in app staging file(s): "+str(remnants))
    def test_crash_before_profile_repair_replace(self):
        self.damage()
        code='''from resources.lib import profile_db as d,profile_rows as p
import os,sys
old=os.replace
def stop(src,dst):
    if os.fspath(dst)==sys.argv[2] and os.path.basename(os.fspath(src))==d.DATABASE: os._exit(91)
    return old(src,dst)
d.os.replace=stop
p.read(sys.argv[1])'''
        r=sub(code,self.h,self.sql);self.assertEqual(r.returncode,91,r.stderr)
        self.assertEqual(p.read(self.h),[{"q":self.secret}])
        self.clear_and_check()
    def test_crash_after_profile_repair_replace(self):
        self.damage()
        code='''from resources.lib import profile_db as d,profile_rows as p
import os,sys
old=os.replace
def stop(src,dst):
    result=old(src,dst)
    if os.fspath(dst)==sys.argv[2] and os.path.basename(os.fspath(src))==d.DATABASE: os._exit(92)
    return result
d.os.replace=stop
p.read(sys.argv[1])'''
        r=sub(code,self.h,self.sql);self.assertEqual(r.returncode,92,r.stderr)
        self.assertEqual(p.read(self.h),[{"q":self.secret}])
        self.clear_and_check()
    def test_unknown_staging_contents_preserved(self):
        stage=self.folder/".hk-profile-rebuild-abcdef12";stage.mkdir()
        (stage/db.DATABASE).write_bytes(self.sql.read_bytes())
        (stage/"unrelated.txt").write_text("keep")
        p.edit(self.h,lambda r:[])
        self.assertTrue((stage/db.DATABASE).exists())
        self.assertEqual((stage/"unrelated.txt").read_text(),"keep")
    def test_generic_old_temp_not_deleted(self):
        stage=self.folder/"tmpabcdefgh";stage.mkdir()
        (stage/db.DATABASE).write_text("unverified")
        p.edit(self.h,lambda r:[])
        self.assertEqual((stage/db.DATABASE).read_text(),"unverified")
    def test_named_staging_with_unhealthy_profile_preserved(self):
        stage=self.folder/".hk-profile-rebuild-abcdef12";stage.mkdir()
        (stage/db.DATABASE).write_bytes(self.sql.read_bytes())
        old=self.f.read_bytes();self.f.write_bytes(b"bad")
        p.edit(self.h,lambda r:[])
        self.assertTrue(stage.exists())
        self.f.write_bytes(old)
        self.assertEqual(p.read(self.h),[])
        self.assertFalse(stage.exists())
    def test_real_cache_concurrent_processes(self):
        path=self.folder/n.CACHE
        code='''from resources.lib import news_db as n
import sys,time
from resources.lib.news_lock import LockBusy
p=sys.argv[1];i=int(sys.argv[2]);cfg={"webshare_enabled":"true","webshare_user":"fixture"}
row={"name":"Test.mp4","source":"WebShare","url":"webshare://SYNTH"}
for j in range(40):
    for attempt in range(4):
        try:
            n.reconcile(p,i*100+j+1,cfg,[row],[],time.time())
            break
        except LockBusy:
            if attempt == 3: raise
            print("LOCK_BUSY_RETRY", file=sys.stderr, flush=True)
            time.sleep(.025*(attempt+1))'''
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            rs=list(pool.map(lambda i:sub(code,path,i),range(4)))
        self.assertTrue(all(r.returncode==0 for r in rs),[r.stderr for r in rs])
        with closing(sqlite3.connect(path)) as c:
            self.assertEqual(c.execute("select count(*) from hits").fetchone()[0],160)
            self.assertEqual(c.execute("pragma integrity_check").fetchall(),[("ok",)])
    def test_cache_crash_transaction_releases_lock(self):
        path=self.folder/n.CACHE;cfg={"webshare_enabled":"true","webshare_user":"fixture"}
        row={"name":"Test.mp4","source":"WebShare","url":"webshare://OLD"}
        n.reconcile(path,1,cfg,[row],[],100)
        code='''from resources.lib import news_db as n
import os,sys
old=n._accept
def stop(*a,**k):
    old(*a,**k)
    os._exit(93)
n._accept=stop
n.reconcile(sys.argv[1],1,{"webshare_enabled":"true","webshare_user":"fixture"},[{"name":"Test.mp4","source":"WebShare","url":"webshare://NEW"}],[],110)'''
        r=sub(code,path);self.assertEqual(r.returncode,93,r.stderr)
        rows=n.reconcile(path,1,cfg,[],["WebShare: timeout"],120)
        self.assertEqual([x["url"] for x in rows],["webshare://OLD"])
        with closing(sqlite3.connect(path)) as c:
            self.assertEqual(c.execute("pragma integrity_check").fetchall(),[("ok",)])
if __name__=="__main__":unittest.main(verbosity=2)
