import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

ROOT=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
from resources.lib.offline_store import OfflineError
from resources.lib.offline_library import OfflineLibrary,OfflineTracker,MAX_POSTER,TICKET_TTL

A='a'*32; B='b'*32; P='c'*32

def chunk(t,v):
    return struct.pack('>I',len(v))+t+v+struct.pack('>I',zlib.crc32(t+v)&0xffffffff)

def png(extra=b''):
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,8,2,0,0,0))+extra+chunk(b'IDAT',zlib.compress(b'\0\0\0\0'))+chunk(b'IEND',b'')

def seg(marker,v): return bytes((255,marker))+struct.pack('>H',2+len(v))+v

def jpeg():
    dc=b'\0\1'+b'\0'*15+b'\0'
    ac=b'\x10\1'+b'\0'*15+b'\0'
    return (b'\xff\xd8'+seg(0xfe,b'fixture https://example.invalid/private')+
            seg(0xdb,b'\0'+b'\1'*64)+seg(0xc0,b'\x08\0\1\0\1\1\1\x11\0')+
            seg(0xc4,dc+ac)+seg(0xda,b'\1\1\0\0\x3f\0')+b'\x3f\xff\xd9')

class Store:
    def __init__(self,root,ids):
        root.mkdir(parents=True,exist_ok=True)
        self.manifest_path=str(root/'offline-index.json')
        self.rows={}
        for id in ids:
            path=root/(id+'.mp4');path.write_bytes(b'local-fixture-not-a-network-video')
            self.rows[id]={'id':id,'path':str(path),'title':'Původní','available':True}
    def get(self,id):
        row=self.rows.get(id)
        if row:
            return dict(row,available=row['available'] and Path(row['path']).is_file())

class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve();self.now=1000.0
        self.store=Store(self.root/'one',[A]);self.other=Store(self.root/'two',[B])
        self.path=self.root/'one'/'offline-library.json'
        self.lib=OfflineLibrary(str(self.path),self.store,'main',lambda:self.now)
        self.otherlib=OfflineLibrary(str(self.root/'two'/'offline-library.json'),self.other,P,lambda:self.now)
    def video(self,id=A): return self.store.get(id)['path']
    def poster(self,name='local.png',data=None):
        p=self.root/name;p.write_bytes(png() if data is None else data);return str(p)

    def test_metadata_defaults_set_and_reopen(self):
        self.assertEqual(self.lib.metadata(A),{'title':'Původní','year':'','plot':'','poster':''})
        self.assertEqual(self.lib.position(A),(0,0))
        self.lib.set_metadata(A,title='Vlastní název',year='2024',plot='Vlastní popis\nDruhý řádek')
        new=OfflineLibrary(str(self.path),self.store,'main')
        self.assertEqual(new.metadata(A)['title'],'Vlastní název')
        self.assertEqual(new.metadata(A)['year'],'2024')
        self.lib.set_metadata(A,title='',year='',plot='')
        self.assertEqual(self.lib.metadata(A)['title'],'Původní')

    def test_cross_profile_and_mismatched_store_path(self):
        with self.assertRaises(OfflineError): self.lib.metadata(B)
        with self.assertRaises(OfflineError): self.otherlib.position(A)
        with self.assertRaises(OfflineError): self.otherlib.set_metadata(A,title='Ne')
        with self.assertRaises(OfflineError): OfflineLibrary(str(self.path),self.other,P)

    def test_png_copied_sanitized_and_replaced(self):
        source=self.poster(data=png(chunk(b'tEXt',b'fixture\0https://example.invalid/private')))
        dest=self.lib.set_metadata(A,poster_path=source)['poster']
        self.assertNotEqual(source,dest);self.assertEqual(Path(dest).parent.name,'offline-posters')
        self.assertNotIn(b'example.invalid',Path(dest).read_bytes())
        self.assertNotIn(source,self.path.read_text())
        self.assertNotIn('https://',self.path.read_text())
        second=self.poster('second.png')
        dest2=self.lib.set_metadata(A,poster_path=second)['poster']
        self.assertNotEqual(dest,dest2);self.assertFalse(Path(dest).exists());self.assertTrue(Path(source).exists())
        self.lib.set_metadata(A,poster_path='');self.assertFalse(Path(dest2).exists())

    def test_jpeg_and_metadata_strip(self):
        source=self.poster('local.jpg',jpeg())
        saved=Path(self.lib.set_metadata(A,poster_path=source)['poster']).read_bytes()
        self.assertTrue(saved.startswith(b'\xff\xd8'));self.assertTrue(saved.endswith(b'\xff\xd9'))
        self.assertNotIn(b'example.invalid',saved)

    def test_reject_invalid_oversized_and_traversal(self):
        for name,data in [('bad.png',b'\x89PNG\r\n\x1a\n'),('bad.jpg',b'\xff\xd8\xff\xd9'),('large.png',b'A'*(MAX_POSTER+1)),('bad.txt',png()),('crc.png',png()[:-1]+b'0')]:
            with self.subTest(name=name):
                with self.assertRaises(OfflineError): self.lib.set_metadata(A,poster_path=self.poster(name,data))
        with self.assertRaises(OfflineError): self.lib.set_metadata(A,poster_path='https://example.invalid/a.png')
        self.poster(); path=str(self.root/'one'/'..'/'local.png')
        with self.assertRaises(OfflineError): self.lib.set_metadata(A,poster_path=path)
        self.assertEqual(self.lib.metadata(A)['poster'],'')

    def test_source_poster_symlink_and_managed_directory_symlink(self):
        source=self.poster(); link=self.root/'bad.png'
        try:link.symlink_to(source)
        except (OSError,NotImplementedError):self.skipTest('No symlink support')
        with self.assertRaises(OfflineError):self.lib.set_metadata(A,poster_path=str(link))
        outside=self.root/'outside';outside.mkdir();(Path(self.lib.root)/'offline-posters').symlink_to(outside,target_is_directory=True)
        with self.assertRaises(OfflineError):self.lib.set_metadata(A,poster_path=source)
        self.assertEqual(list(outside.iterdir()),[])

    def test_reject_tampered_poster_and_corrupt_index(self):
        poster=self.lib.set_metadata(A,poster_path=self.poster())['poster']
        Path(poster).write_bytes(b'tampered');self.assertEqual(self.lib.metadata(A)['poster'],'')
        self.path.write_text('{bad')
        with self.assertRaises(OfflineError):self.lib.set_metadata(A,title='New')
        self.assertEqual(self.path.read_text(),'{bad')

    def test_manifest_symlink_and_lock_symlink(self):
        outside=self.root/'outside.json';outside.write_text('untouched')
        try:self.path.symlink_to(outside)
        except (OSError,NotImplementedError):self.skipTest('No symlink support')
        with self.assertRaises(OfflineError):self.lib.set_metadata(A,title='No')
        self.assertEqual(outside.read_text(),'untouched');self.path.unlink()
        lock=Path(str(self.path)+'.lock');lock.unlink(missing_ok=True);lock.symlink_to(outside)
        with self.assertRaises(OfflineError):self.lib.save_position(A,10,100)
        self.assertEqual(outside.read_text(),'untouched')

    def test_reject_text_url_and_invalid_times(self):
        with self.assertRaises(OfflineError):self.lib.set_metadata(A,plot='https://example.invalid/test')
        with self.assertRaises(OfflineError):self.lib.set_metadata(A,year='abc')
        for pos,total in [(-1,20),(90,20),(float('nan'),20),(1,float('inf')),(True,20),(10**1000,20)]:
            with self.subTest(pos=type(pos)):
                with self.assertRaises(OfflineError):self.lib.save_position(A,pos,total)
        self.assertEqual(self.lib.position(A),(0,0))

    def test_position_persist_clear_and_remove_after_store_remove(self):
        poster=self.lib.set_metadata(A,title='Title',poster_path=self.poster())['poster']
        self.lib.save_position(A,30,120)
        self.assertEqual(OfflineLibrary(str(self.path),self.store,'main').position(A),(30,120))
        self.lib.clear(A);self.assertEqual(self.lib.position(A),(0,0));self.assertEqual(self.lib.metadata(A)['title'],'Title')
        del self.store.rows[A];self.assertTrue(self.lib.remove(A));self.assertFalse(Path(poster).exists())
        self.assertFalse(self.lib.remove(B))
        with self.assertRaises(OfflineError):self.lib.metadata(A)

    def test_tickets_match_path_profile_and_are_single_use(self):
        self.lib.save_position(A,30,120)
        self.assertEqual(self.lib.request_play(A,'main',True),30)
        self.assertIsNone(self.lib.claim_play(self.video(),'c'*32))
        self.assertIsNone(self.lib.claim_play('/not-this-file.mp4','main'))
        self.assertIsNone(self.lib.claim_play('https://example.invalid/a.mp4','main'))
        ticket=self.lib.claim_play(self.video(),'main')
        self.assertEqual(ticket,{'id':A,'path':self.video(),'profile':'main','offset':30.0})
        self.assertIsNone(self.lib.claim_play(self.video(),'main'))
        self.assertEqual(self.lib.position(A),(30,120))

    def test_stale_ticket_and_restart_only_resets_on_claim(self):
        self.lib.save_position(A,30,120);self.assertEqual(self.lib.request_play(A,'main',False),0)
        self.assertEqual(self.lib.position(A),(30,120))
        self.now+=TICKET_TTL+1
        self.assertIsNone(self.lib.claim_play(self.video(),'main'));self.assertEqual(self.lib.position(A),(30,120))
        self.lib.arm(A,False);self.lib.take_ticket(self.video());self.assertEqual(self.lib.position(A),(0,0))

    def test_tracker_no_online_manifest_read(self):
        tracker=OfflineTracker(self.lib,'main',clock=lambda:self.now)
        with patch.object(self.lib,'_read',side_effect=AssertionError('online should not read offline index')):
            self.assertIsNone(tracker.sample('https://example.invalid/online.mp4','main',10,100))
        self.assertFalse(tracker.active)

    def test_tracker_resume_seek_once_then_stop_and_end(self):
        self.lib.save_position(A,40,120);self.lib.arm(A,True)
        tracker=OfflineTracker(self.lib,'main',clock=lambda:self.now)
        self.assertEqual(tracker.sample(self.video(),'main',0,120),40)
        self.assertIsNone(tracker.sample(self.video(),'main',0,120))
        self.now+=12;tracker.sample(self.video(),'main',55,120)
        self.assertEqual(self.lib.position(A),(55,120))
        tracker.sample(self.video(),'main',61,120);tracker.finish('main',False)
        self.assertEqual(self.lib.position(A),(61,120));self.assertFalse(tracker.active)
        self.lib.arm(A,True)
        self.assertIsNone(tracker.sample(self.video(),'main',61,120))
        tracker.sample(self.video(),'main',119,120);tracker.finish('main',True)
        self.assertEqual(self.lib.position(A),(0,0))
        self.assertTrue(self.lib.finished(A))

    def test_tracker_quick_stop_before_seek_does_not_overwrite_resume(self):
        self.lib.save_position(A,40,120);self.lib.arm(A,True)
        tracker=OfflineTracker(self.lib,'main',clock=lambda:self.now)
        self.assertEqual(tracker.sample(self.video(),'main',0,120),40)
        self.assertIsNone(tracker.sample(self.video(),'main',0,120))
        tracker.finish('main',False)
        self.assertEqual(self.lib.position(A),(40,120))

    def test_tracker_abandons_profile_and_foreign_playback(self):
        self.lib.save_position(A,40,120);self.lib.arm(A,True)
        tracker=OfflineTracker(self.lib,'main',clock=lambda:self.now)
        tracker.sample(self.video(),'main',40,120)
        tracker.sample(self.video(),P,99,120);self.assertFalse(tracker.active)
        tracker.finish(P,True);self.assertEqual(self.lib.position(A),(40,120))
        self.lib.arm(A,True);tracker.sample(self.video(),'main',40,120)
        tracker.sample('https://example.invalid/online.mp4','main',99,120)
        self.assertFalse(tracker.active);tracker.finish('main',True)
        self.assertEqual(self.lib.position(A),(40,120))

if __name__=='__main__': unittest.main(verbosity=2)
