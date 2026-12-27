"""Persistent queue regression checks; only synthetic bytes and mocked/loopback HTTP."""
import contextlib
import io
import json
import os
import pathlib
import tempfile
import threading
import unittest
from email.message import Message
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
import sys
import urllib.error

if len(sys.argv)>1 and not sys.argv[1].startswith("-") and pathlib.Path(sys.argv[1]).is_dir():
    sys.path.insert(0,sys.argv.pop(1))
try:
    from resources.lib import offline_store as core, offline_queue as mod
except ImportError:
    import offline_store as core
    import offline_queue as mod

VIDEO=b"\x00\x00\x00\x18ftypisom"+b"A"*1024
OTHER=b"\x00\x00\x00\x18ftypisom"+b"B"*1024
URL="https://example.invalid/owned.mp4"
MODIFIED="Wed, 21 Oct 2015 07:28:00 GMT"


class Response(io.BytesIO):
    def __init__(self,data=VIDEO,status=200,etag='"a"',range_header=None,size=None,modified=None,mime="video/mp4"):
        super().__init__(data)
        self.headers=Message()
        self.headers["Content-Type"]=mime
        if size is not False:
            self.headers["Content-Length"]=str(len(data) if size is None else size)
        if etag is not None:
            self.headers["ETag"]=etag
        if modified is not None:
            self.headers["Last-Modified"]=modified
        if range_header is not None:
            self.headers["Content-Range"]=range_header
        self.status=status
    def getcode(self): return self.status
    def geturl(self): return URL


class Opener:
    def __init__(self,responses):
        self.responses=list(responses)
        self.requests=[]
    def open(self,request,timeout=None):
        self.requests.append({k.lower():v for k,v in request.header_items()})
        item=self.responses.pop(0)
        if isinstance(item,Exception):
            raise item
        return item


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=pathlib.Path(self.temp.name)
        self.storage=self.root/"storage";self.storage.mkdir()
        self.manifest=self.root/"profile"/"offline.json"
        self.path=self.root/"profile"/"queue.json"
        self.source=self.root/"owned.mp4";self.source.write_bytes(VIDEO)
        self.store=core.OfflineStore(self.manifest,self.storage)
        self.queue=mod.OfflineQueue(self.path,self.store)
        self.addCleanup(patch.stopall)
        patch.object(core,"_disk_free",return_value=2**40).start()
        patch.object(core,"CHUNK_BYTES",64).start()

    def enqueue(self,source=None,kind="movies",**kw):
        return self.queue.enqueue(str(self.source) if source is None else source,"Test",kind,**kw)

    def state(self):
        return self.queue.jobs()[0]

    def part(self,j):
        return self.storage/"Hlemist.kino-offline"/self.store.profile_dir/("queue-"+j["id"]+".part")

    def complete(self,j,expected=VIDEO):
        self.assertEqual(self.state()["state"],"completed",self.state())
        item=self.store.get(j["id"])
        self.assertIsNotNone(item)
        self.assertTrue(item["available"])
        self.assertEqual(pathlib.Path(item["path"]).read_bytes(),expected)
        self.assertFalse(self.part(j).exists())
        self.assertEqual(self.state()["percent"],100)
        self.assertEqual(self.state()["eta"],0)

    def pause_after_first(self,j,action="pause"):
        real=self.queue._patch
        fired=[]
        def update(identifier,**kw):
            result=real(identifier,**kw)
            if kw.get("done",0)>0 and not fired:
                fired.append(True)
                self.assertTrue(getattr(self.queue,action)(j["id"]))
            return result
        with patch.object(self.queue,"_patch",side_effect=update):
            self.assertTrue(self.queue.work_once())
        return self.state()["done"]

    def test_local_work_once_finalizes_and_hides_source(self):
        j=self.enqueue(kind="series",series_title="Vlastní seriál",season=1,episode=2)
        self.assertEqual(j["state"],"queued")
        self.assertNotIn("source",j)
        self.assertNotIn(str(self.source),json.dumps(j))
        self.assertEqual(self.store.entries(),[])
        self.assertTrue(self.queue.work_once())
        self.complete(j)
        self.assertEqual((self.store.get(j["id"])["series_title"],self.store.get(j["id"])["season"],self.store.get(j["id"])["episode"]),("Vlastní seriál",1,2))
        self.assertNotIn(str(self.source),self.path.read_text())

    def test_dedup_active_and_completed_and_removed(self):
        j=self.enqueue()
        self.assertEqual(self.enqueue()["id"],j["id"])
        self.queue.work_once()
        self.assertEqual(self.enqueue()["id"],j["id"])
        self.assertTrue(self.store.remove(j["id"]))
        self.assertNotEqual(self.enqueue()["id"],j["id"])

    def test_pause_resume_before_start(self):
        j=self.enqueue()
        self.assertTrue(self.queue.pause(j["id"]))
        self.assertFalse(self.queue.work_once())
        self.assertTrue(self.queue.resume(j["id"]))
        self.assertTrue(self.queue.work_once())
        self.complete(j)

    def test_local_pause_restart_resume_preserves_part(self):
        j=self.enqueue()
        n=self.pause_after_first(j)
        self.assertEqual(n,64)
        self.assertEqual(self.part(j).read_bytes(),VIDEO[:n])
        self.assertEqual(self.state()["state"],"paused")
        self.queue=mod.OfflineQueue(self.path,self.store)
        self.assertTrue(self.queue.resume(j["id"]))
        original=mod._open_local
        with patch.object(mod,"_open_local",wraps=original) as opened:
            self.queue.work_once()
            self.assertEqual(opened.call_args.args[1],n)
        self.complete(j)

    def test_system_pause_queues_without_destroying_part(self):
        j=self.enqueue()
        self.assertFalse(self.queue.work_once(lambda:True))
        self.assertTrue(self.queue.work_once(lambda:self.state()["done"]>0))
        self.assertEqual(self.state()["state"],"queued")
        self.assertGreater(self.state()["done"],0)
        self.assertTrue(self.part(j).exists())
        self.queue.work_once()
        self.complete(j)

    def test_cancel_during_transfer_cleans(self):
        j=self.enqueue()
        self.pause_after_first(j,action="cancel")
        self.assertEqual(self.state()["state"],"cancelled")
        self.assertFalse(self.part(j).exists())
        self.assertEqual(self.store.entries(),[])
        self.assertFalse(self.queue.resume(j["id"]))
        self.assertNotIn(str(self.source),self.path.read_text())

    def test_cancel_queued(self):
        j=self.enqueue()
        self.assertTrue(self.queue.cancel(j["id"]))
        self.assertFalse(self.queue.work_once())
        self.assertEqual(self.state()["state"],"cancelled")
        self.assertNotEqual(self.enqueue()["id"],j["id"])

    def test_local_changed_source_restarts_instead_of_append(self):
        j=self.enqueue()
        self.pause_after_first(j)
        self.source.rename(self.root/"original")
        self.source.write_bytes(OTHER)
        self.assertTrue(self.queue.resume(j["id"]))
        self.queue.work_once()
        self.complete(j,OTHER)

    def test_stale_running_recovery_and_uncommitted_suffix(self):
        j=self.enqueue()
        n=self.pause_after_first(j)
        with self.part(j).open("ab") as f:f.write(b"uncommitted")
        with self.queue._guard():
            data=self.queue._read();data["jobs"][0]["state"]="running";self.queue._save(data)
        self.queue=mod.OfflineQueue(self.path,self.store)
        self.assertTrue(self.queue.work_once())
        self.complete(j)
        self.assertGreater(n,0)

    def test_remote_range_206_resumes_with_strong_validator(self):
        j=self.enqueue(URL)
        http=Opener([Response()])
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            n=self.pause_after_first(j)
        self.assertEqual(n,64)
        self.queue=mod.OfflineQueue(self.path,self.store)
        self.queue.resume(j["id"])
        http.responses.append(Response(VIDEO[n:],status=206,range_header=f"bytes {n}-{len(VIDEO)-1}/{len(VIDEO)}"))
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            self.queue.work_once()
        self.assertEqual(http.requests[-1]["range"],f"bytes={n}-")
        self.assertEqual(http.requests[-1]["if-range"],'"a"')
        self.complete(j)

    def test_range_200_restarts_from_zero(self):
        j=self.enqueue(URL)
        http=Opener([Response()])
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            self.pause_after_first(j)
        self.queue.resume(j["id"])
        http.responses.append(Response(OTHER,etag='"b"'))
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            self.queue.work_once()
        self.assertIn("range",http.requests[-1])
        self.complete(j,OTHER)

    def bad_range_then_full(self, mode):
        j=self.enqueue(URL)
        http=Opener([Response()])
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            n=self.pause_after_first(j)
        self.queue.resume(j["id"])
        args=dict(data=VIDEO[n:],status=206,range_header=f"bytes {n}-{len(VIDEO)-1}/{len(VIDEO)}")
        if mode=="start":
            args["range_header"]=f"bytes 0-{len(VIDEO)-1}/{len(VIDEO)}"
        elif mode=="etag":
            args["etag"]='"changed"'
        elif mode=="missing-length":
            args["size"]=False
        elif mode=="mime":
            args["mime"]="text/html"
        http.responses.extend([Response(**args),Response(OTHER,etag='"b"')])
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            self.queue.work_once()
        self.assertIn("range",http.requests[-2])
        self.assertNotIn("range",http.requests[-1])
        self.complete(j,OTHER)

    def test_bad_content_range_restarts(self):
        self.bad_range_then_full("start")

    def test_bad_range_validator_restarts(self):
        self.bad_range_then_full("etag")

    def test_bad_range_missing_length_restarts(self):
        self.bad_range_then_full("missing-length")

    def test_bad_range_mime_restarts(self):
        self.bad_range_then_full("mime")

    def test_weak_etag_restarts_without_range(self):
        j=self.enqueue(URL)
        http=Opener([Response(etag='W/"a"')])
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            self.pause_after_first(j)
        self.queue.resume(j["id"])
        http.responses.append(Response(OTHER,etag='W/"b"'))
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            self.queue.work_once()
        self.assertNotIn("range",http.requests[-1])
        self.complete(j,OTHER)

    def test_last_modified_resume(self):
        j=self.enqueue(URL)
        http=Opener([Response(etag=None,modified=MODIFIED)])
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            n=self.pause_after_first(j)
        self.queue.resume(j["id"])
        http.responses.append(Response(VIDEO[n:],status=206,etag=None,modified=MODIFIED,
                                       range_header=f"bytes {n}-{len(VIDEO)-1}/{len(VIDEO)}"))
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            self.queue.work_once()
        self.assertEqual(http.requests[-1]["if-range"],MODIFIED)
        self.complete(j)

    def test_network_failure_retry_preserves_committed_part(self):
        class Broken(Response):
            def read(self,n=-1):
                if self.tell()>=64:raise OSError("sensitive URL https://secret.invalid/x")
                return super().read(n)
        j=self.enqueue(URL)
        http=Opener([Broken()])
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            self.queue.work_once()
        self.assertEqual(self.state()["state"],"retry")
        self.assertEqual(self.state()["done"],64)
        self.assertNotIn("secret",json.dumps(self.state()))
        self.assertEqual(self.part(j).read_bytes(),VIDEO[:64])
        self.assertFalse(self.queue.work_once())
        self.assertTrue(self.queue.retry(j["id"]))
        http.responses.append(Response(VIDEO[64:],status=206,range_header=f"bytes 64-{len(VIDEO)-1}/{len(VIDEO)}"))
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            self.queue.work_once()
        self.complete(j)

    def test_six_interruptions_with_progress(self):
        job = self.enqueue(URL)
        http = Opener([Response(data=VIDEO[:128],size=len(VIDEO))])
        for offset in range(128,768,128):
            http.responses.append(Response(VIDEO[offset:offset+128],status=206,size=len(VIDEO)-offset,
                range_header=f"bytes {offset}-{len(VIDEO)-1}/{len(VIDEO)}"))
        http.responses.append(Response(VIDEO[768:],status=206,range_header=f"bytes 768-{len(VIDEO)-1}/{len(VIDEO)}"))
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            for attempt in range(7):
                with patch.object(mod.time,"time",return_value=2000000000+attempt*600):
                    self.queue.work_once()
                if attempt < 6:
                    self.assertEqual(self.state()["state"],"retry")
                    self.assertEqual(self.state()["done"],128*(attempt+1))
        self.complete(job)

    def test_range_ignored_never_resets_retry_budget(self):
        job = self.enqueue(URL)
        http = Opener([Response(data=VIDEO[:128+i*64],size=len(VIDEO)) for i in range(6)])
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            for attempt in range(6):
                with patch.object(mod.time,"time",return_value=2000000000+attempt*600):
                    self.queue.work_once()
        self.assertEqual(self.state()["state"],"failed")
        self.assertTrue(all("range" in req for req in http.requests[1:]))
        self.assertEqual(self.part(job).read_bytes(),VIDEO[:448])
        self.assertTrue(self.queue.retry(job["id"]))
        http.responses.append(Response())
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            self.queue.work_once()
        self.complete(job)

    def test_nonresumable_stalls_stop(self):
        self.enqueue(URL)
        http = Opener([Response(data=VIDEO[:128],size=len(VIDEO),etag=None) for _ in range(5)])
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            for attempt in range(5):
                with patch.object(mod.time,"time",return_value=2000000000+attempt*600):
                    self.queue.work_once()
                self.assertTrue(self.state()["restart_only"])
        self.assertEqual(self.state()["state"],"failed")

    def test_truncated_response_retry(self):
        j=self.enqueue(URL)
        http=Opener([Response(data=VIDEO[:128],size=len(VIDEO))])
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            self.queue.work_once()
        self.assertEqual(self.state()["state"],"retry")
        self.assertEqual(self.state()["done"],128)
        self.assertEqual(self.store.entries(),[])
        self.assertTrue(self.part(j).exists())

    def test_no_space_retry_then_success(self):
        j=self.enqueue()
        with patch.object(core,"_disk_free",return_value=core.RESERVE_BYTES):
            self.queue.work_once()
        self.assertEqual(self.state()["state"],"retry")
        self.assertEqual(self.state()["done"],0)
        self.queue.retry(j["id"])
        self.queue.work_once()
        self.complete(j)

    def test_space_lost_mid_transfer(self):
        j=self.enqueue()
        with patch.object(core,"_disk_free",side_effect=[2**40,2**40,0]):
            self.queue.work_once()
        self.assertEqual(self.state()["state"],"retry")
        self.assertEqual(self.state()["done"],64)
        self.assertEqual(self.part(j).read_bytes(),VIDEO[:64])

    def test_usb_detach_and_reconnect(self):
        j=self.enqueue()
        n=self.pause_after_first(j)
        detached=self.root/"usb-off"
        self.storage.rename(detached)
        self.queue.resume(j["id"])
        self.queue.work_once()
        self.assertEqual(self.state()["state"],"retry")
        self.assertFalse(self.storage.exists())
        detached.rename(self.storage)
        self.assertEqual(self.part(j).stat().st_size,n)
        self.queue.retry(j["id"])
        self.queue.work_once()
        self.complete(j)

    def test_cancel_detached_volume_cleans_on_return(self):
        j=self.enqueue()
        self.pause_after_first(j)
        detached=self.root/"unplugged"
        self.storage.rename(detached)
        self.assertTrue(self.queue.cancel(j["id"]))
        self.assertFalse(self.storage.exists())
        detached.rename(self.storage)
        self.queue.work_once()
        self.assertFalse(self.part(j).exists())

    def test_replacement_mount_never_written(self):
        j=self.enqueue()
        self.pause_after_first(j)
        self.storage.rename(self.root/"off")
        self.storage.mkdir()
        self.queue.resume(j["id"])
        self.queue.work_once()
        self.assertEqual(self.state()["state"],"retry")
        self.assertEqual(list(self.storage.iterdir()),[])

    def test_corrupt_manifest_preserved(self):
        self.path.parent.mkdir()
        self.path.write_bytes(b"broken")
        with self.assertRaises(core.OfflineError):
            self.enqueue()
        self.assertEqual(self.path.read_bytes(),b"broken")

    def test_worker_lock_prevents_concurrent_worker(self):
        self.enqueue()
        with self.queue._worker._locked():
            self.assertFalse(self.queue.work_once())
        self.assertEqual(self.state()["state"],"queued")

    def test_symlink_part_refused(self):
        if os.name=="nt":self.skipTest("symlink privilege")
        j=self.enqueue()
        self.pause_after_first(j)
        self.part(j).unlink()
        self.part(j).symlink_to(self.source)
        self.queue.resume(j["id"])
        self.queue.work_once()
        self.assertEqual(self.state()["state"],"failed")
        self.assertTrue(self.part(j).is_symlink())
        self.assertEqual(self.source.read_bytes(),VIDEO)

    def test_bad_content_overrun_not_committed_as_complete(self):
        j=self.enqueue(URL)
        http=Opener([Response(data=VIDEO+b"extra",size=len(VIDEO))])
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            self.queue.work_once()
        self.assertEqual(self.state()["state"],"failed")
        self.assertLess(self.state()["done"],self.state()["total"])
        self.assertEqual(self.store.entries(),[])
        self.queue.retry(j["id"])
        http.responses.append(Response())
        with patch.object(mod.urllib.request,"build_opener",return_value=http):
            self.queue.work_once()
        self.complete(j)

    def test_recovery_after_rename_before_manifest(self):
        j=self.enqueue()
        self.queue.work_once(lambda:self.state()["total"]>0 and self.state()["done"]==self.state()["total"])
        self.assertEqual(self.state()["state"],"queued")
        self.assertTrue(self.part(j).exists())
        target=self.part(j).parent/(j["id"]+".mp4")
        self.part(j).rename(target)
        self.queue=mod.OfflineQueue(self.path,self.store)
        self.queue.work_once()
        self.complete(j)

    def test_cancel_after_unregistered_rename_cleans(self):
        j=self.enqueue()
        self.queue.work_once(lambda:self.state()["total"]>0 and self.state()["done"]==self.state()["total"])
        target=self.part(j).parent/(j["id"]+".mp4")
        self.part(j).rename(target)
        self.assertTrue(self.queue.cancel(j["id"]))
        self.assertFalse(target.exists())

    def test_recovery_after_registered_manifest_before_queue_ack(self):
        j=self.enqueue()
        save=self.queue._save
        fired=[]
        def fail_once(data):
            if data["jobs"][0]["state"]=="completed" and not fired:
                fired.append(True)
                raise core.OfflineError("test")
            return save(data)
        with patch.object(self.queue,"_save",side_effect=fail_once):
            self.queue.work_once()
        self.assertEqual(self.state()["state"],"retry")
        self.assertTrue(self.store.get(j["id"])["available"])
        self.queue.retry(j["id"])
        self.queue.work_once()
        self.complete(j)
        self.assertEqual(len(self.store.entries()),1)

    def test_url_credentials_query_playlist_rejected(self):
        for url in (URL+"?token=secret",URL+"#a","https://user:pass@example.invalid/x.mp4","https://example.invalid/a.m3u8","plugin://example/x.mp4"):
            with self.subTest(url=url),self.assertRaises(core.OfflineError):
                self.enqueue(url)
        self.assertEqual(self.queue.jobs(),[])

    def test_loopback_real_http_resume(self):
        received=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def do_GET(self):
                range_h=self.headers.get("Range")
                received.append((range_h,self.headers.get("If-Range")))
                start=int(range_h.removeprefix("bytes=").removesuffix("-")) if range_h else 0
                body=VIDEO[start:]
                self.send_response(206 if range_h else 200)
                self.send_header("Content-Type","video/mp4")
                self.send_header("Content-Length",str(len(body)))
                self.send_header("ETag",'"owned"')
                if range_h:self.send_header("Content-Range",f"bytes {start}-{len(VIDEO)-1}/{len(VIDEO)}")
                self.end_headers();self.wfile.write(body)
        try:
            server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        except OSError:
            self.skipTest("loopback není v tomto sandboxu dostupný")
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        j=self.enqueue(f"http://127.0.0.1:{server.server_port}/own.mp4")
        n=self.pause_after_first(j)
        self.assertGreater(n,0)
        self.queue.resume(j["id"]);self.queue.work_once()
        self.assertEqual(received[-1],(f"bytes={n}-",'"owned"'))
        self.complete(j)


if __name__=="__main__":
    unittest.main(verbosity=2)
