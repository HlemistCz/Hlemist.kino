"""Regression checks for playback/abort during a streaming body."""
import io
import pathlib
import tempfile
import threading
import time
import unittest
from email.message import Message
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from unittest.mock import patch
import sys
if len(sys.argv)>1 and not sys.argv[1].startswith("-") and pathlib.Path(sys.argv[1]).is_dir():
    sys.path.insert(0,sys.argv.pop(1))
try:
    from resources.lib import offline_store as core, offline_queue as mod
except ImportError:
    import offline_store as core
    import offline_queue as mod

VIDEO=b"\x00\x00\x00\x18ftypisom"+b"A"*1024
URL="https://example.invalid/owned.mp4"

class Response:
    """Emulates a network wrapper; regular read() must never be used."""
    def __init__(self,data=VIDEO,status=200,offset=0,slow=False,fragment=0):
        self.body=io.BytesIO(data);self.headers=Message();self.status=status
        self.headers["Content-Type"]="video/mp4"
        self.headers["Content-Length"]=str(len(data))
        self.headers["ETag"]='"owned"'
        if status==206:
            self.headers["Content-Range"]=f"bytes {offset}-{len(VIDEO)-1}/{len(VIDEO)}"
        self.slow=slow;self.fragment=fragment;self.reads=0
    def getcode(self):return self.status
    def geturl(self):return URL
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def close(self):self.body.close()
    def read(self,n):raise AssertionError("blocking read() was used")
    def read1(self,n):
        self.reads+=1
        if self.slow and self.reads>1:
            time.sleep(.025)
            n=min(n,1)
        elif self.fragment:
            n=min(n,self.fragment)
        return self.body.read(n)

class Opener:
    def __init__(self,*responses):self.responses=list(responses);self.requests=[];self.timeouts=[]
    def open(self,request,timeout=None):
        self.requests.append({k.lower():v for k,v in request.header_items()})
        self.timeouts.append(timeout)
        return self.responses.pop(0)

class ReadTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=pathlib.Path(self.temp.name);self.storage=self.root/"storage";self.storage.mkdir()
        self.store=core.OfflineStore(self.root/"profile"/"offline.json",self.storage)
        self.queue=mod.OfflineQueue(self.root/"profile"/"queue.json",self.store)
        patch.object(core,"_disk_free",return_value=2**40).start()
        patch.object(core,"CHUNK_BYTES",64).start()
        self.addCleanup(patch.stopall)
    def state(self):return self.queue.jobs()[0]
    def bytes(self,j):return pathlib.Path(self.store.get(j["id"])["path"]).read_bytes()

    def test_fragmented_header_retains_magic_and_length(self):
        job=self.queue.enqueue(URL,"Own","movies")
        opener=Opener(Response(fragment=3))
        with patch.object(mod.urllib.request,"build_opener",return_value=opener):
            self.assertTrue(self.queue.work_once())
        self.assertEqual(self.state()["state"],"completed",self.state())
        self.assertEqual(self.bytes(job),VIDEO)
        self.assertLessEqual(opener.timeouts[0],3)

    def test_trickle_interrupted_between_reads_resume_206(self):
        first=Response(slow=True);opener=Opener(first)
        job=self.queue.enqueue(URL,"Own","movies")
        start=time.monotonic()
        with patch.object(mod.urllib.request,"build_opener",return_value=opener):
            self.assertTrue(self.queue.work_once(lambda:first.reads>=5))
        self.assertLess(time.monotonic()-start,1.0)
        state=self.state();self.assertEqual(state["state"],"queued",state)
        n=state["done"];self.assertEqual(n,64)
        self.assertEqual(self.store.entries(),[])
        opener.responses.append(Response(VIDEO[n:],status=206,offset=n,fragment=3))
        with patch.object(mod.urllib.request,"build_opener",return_value=opener):
            self.assertTrue(self.queue.work_once())
        self.assertEqual(self.state()["state"],"completed",self.state())
        self.assertEqual(self.bytes(job),VIDEO)
        self.assertEqual(opener.requests[-1]["range"],f"bytes={n}-")
        self.assertEqual(opener.requests[-1]["if-range"],'"owned"')

    def test_pause_before_first_checkpoint(self):
        first = Response(slow=True)
        self.queue.enqueue(URL, "Own", "movies")
        with patch.object(mod.urllib.request, "build_opener", return_value=Opener(first)):
            self.assertTrue(self.queue.work_once(lambda: first.reads >= 1))
        self.assertEqual(self.state()["state"], "queued")
        self.assertEqual(self.state()["done"], 0)
        self.assertEqual(self.store.entries(), [])

    def test_actual_loopback_trickle_is_cooperative(self):
        ready = threading.Event()
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def do_GET(self):
                self.send_response(200);self.send_header("Content-Type","video/mp4")
                self.send_header("Content-Length",str(len(VIDEO)));self.send_header("ETag",'"own"');self.end_headers()
                try:
                    self.wfile.write(VIDEO[:64]);self.wfile.flush()
                    if not ready.wait(5): return
                    for byte in VIDEO[64:]:
                        time.sleep(.02);self.wfile.write(bytes((byte,)));self.wfile.flush()
                except OSError:pass
        try:server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        except OSError:self.skipTest("loopback socket unavailable")
        server.daemon_threads=True
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        job=self.queue.enqueue(f"http://127.0.0.1:{server.server_port}/own.mp4","Own","movies")
        # Time the interruption from the first durable checkpoint, excluding
        # server startup, connection setup and the initial disk flush.
        checkpoint = self.queue._patch
        started = []
        def observe(identifier, **changes):
            result = checkpoint(identifier, **changes)
            if changes.get("done") == 64 and not started:
                started.append(time.monotonic())
                ready.set()
            return result
        with patch.object(self.queue, "_patch", side_effect=observe):
            self.assertTrue(self.queue.work_once(lambda: bool(started) and time.monotonic()-started[0]>.20))
        self.assertTrue(ready.is_set())
        self.assertLess(time.monotonic()-started[0],1.2)
        self.assertEqual(self.state()["state"],"queued")
        self.assertEqual(self.state()["done"],64)
        self.assertEqual(self.store.entries(),[])

if __name__=="__main__":
    unittest.main(verbosity=2)
