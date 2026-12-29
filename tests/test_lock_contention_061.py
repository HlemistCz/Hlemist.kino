"""Deterministic pre-write contention and recovery, synthetic data only."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, closing
from pathlib import Path
from threading import Event
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(sys.argv.pop(1)).resolve() if __name__ == '__main__' and len(sys.argv)>1 and not sys.argv[1].startswith('-') else Path(__file__).resolve().parents[1]/'source/plugin.video.hlemistkino'
sys.path.insert(0,str(ROOT))
from resources.lib import news_lock, news_db, profile_rows

class LockContention(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.root=Path(tmp.name)
        self.cfg={'webshare_enabled':'true','webshare_user':'fixture'}
        self.row={'name':'Fixture.mp4','source':'WebShare','url':'webshare://SYNTH'}

    def test_cache_timeout_before_operation_no_loss(self):
        p=self.root/news_db.CACHE
        news_db.reconcile(p,1,self.cfg,[self.row],[],10)
        with news_lock.locked(str(p)+'.maintenance') as held:
            self.assertTrue(held)
            with patch.object(news_lock.time,'monotonic',side_effect=[0,2]):
                with self.assertRaisesRegex(news_lock.LockBusy,'News cache busy'):
                    news_db.reconcile(p,2,self.cfg,[self.row],[],11)
        with closing(sqlite3.connect(p)) as c:
            self.assertEqual(c.execute('select count(*) from hits').fetchone()[0],1)
        news_db.reconcile(p,2,self.cfg,[self.row],[],12)
        with closing(sqlite3.connect(p)) as c:
            self.assertEqual(c.execute('select count(*) from hits').fetchone()[0],2)
            self.assertEqual(c.execute('pragma integrity_check').fetchone()[0],'ok')

    def test_profile_timeout_before_callback_no_loss(self):
        p=self.root/'mylist.json'; profile_rows.edit(p,lambda rows:[{'id':1}]); called=[]
        def change(rows):
            called.append(True); return rows+[{'id':2}]
        with news_lock.locked(str(p)+'.rows') as held:
            self.assertTrue(held)
            with patch.object(profile_rows.time,'monotonic',side_effect=[0,5]):
                with self.assertRaises(news_lock.LockBusy): profile_rows.edit(p,change)
        self.assertEqual(called,[])
        self.assertEqual(profile_rows.read(p),[{'id':1}])
        self.assertTrue(profile_rows.edit(p,change))
        self.assertEqual(profile_rows.read(p),[{'id':1},{'id':2}])

    def test_news_reserved_waiter_precedes_burst_writer(self):
        lock=str(self.root/'fixture.maintenance'); waiting=Event(); sequence=[]; real=news_lock.locked
        @contextmanager
        def observe(name):
            with real(name) as acquired:
                if name==lock and not acquired: waiting.set()
                yield acquired
        def write(i):
            with news_lock.queued_lock(lock,3,'busy'): sequence.append(i)
        with patch.object(news_lock,'locked',observe), ThreadPoolExecutor(1) as pool:
            with news_lock.queued_lock(lock,3,'busy'):
                other=pool.submit(write,1); self.assertTrue(waiting.wait(2))
            write(2); other.result(timeout=4)
        self.assertEqual(sequence,[1,2])

if __name__=='__main__': unittest.main(verbosity=2)
