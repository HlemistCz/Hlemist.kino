"""Integration checks of the service worker and local playback adapter, no Kodi."""
from pathlib import Path
import tempfile
import json
import threading
import time
import sys
import types
import unittest
from unittest.mock import Mock,patch

ROOT=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
from resources.lib.offline_service import OfflineRuntime
from resources.lib import auto_export
from resources.lib.offline_store import OfflineStore
from resources.lib.offline_queue import OfflineQueue

class Player:
    def __init__(self):
        self.playing=False;self.video=False;self.path="";self.pos=0;self.total=120
        self.offline_start_seq=0;self.offline_end_seq=0;self.offline_ended=False
        self.seekTime=Mock()
    def isPlaying(self):return self.playing
    def isPlayingVideo(self):return self.video
    def getPlayingFile(self):return self.path
    def getTime(self):return self.pos
    def getTotalTime(self):return self.total

class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.player=Player()
        self.monitor=Mock(abortRequested=lambda:False)
        self.kodi=Mock(LOGWARNING=2)
        self.runtime=OfflineRuntime(str(self.root),self.player,self.monitor,self.kodi)
        self.addCleanup(self.runtime.close)

    def test_worker_does_not_transfer_during_playback_and_returns_to_idle(self):
        fixture=self.root/"owned.mp4";fixture.write_bytes(b"\0\0\0\x18ftypisom"+b"0"*2048)
        store=OfflineStore(self.root/"offline-index.json",self.root)
        queue=OfflineQueue(self.root/"offline-queue.json",store)
        job=queue.enqueue(str(fixture),"Vlastní video","movies")
        self.player.playing=True
        self.runtime.start()
        time.sleep(0.25)
        self.assertEqual(queue.jobs()[0]["state"],"queued")
        self.player.playing=False
        end=time.monotonic()+7
        while time.monotonic()<end and queue.jobs()[0]["state"] not in ("completed","failed"):
            time.sleep(0.08)
        self.assertEqual(queue.jobs()[0]["state"],"completed")
        row=store.get(job["id"])
        self.assertEqual(Path(row["path"]).read_bytes(),fixture.read_bytes())
        self.runtime.close()
        self.assertFalse(self.runtime.thread.is_alive())

    def test_worker_defer_on_profile_change_and_shutdown(self):
        self.assertFalse(self.runtime._defer("main"))
        self.player.playing=True
        self.assertTrue(self.runtime._defer("main"))
        self.player.playing=False
        with patch.object(self.runtime,"_active",return_value="a"*32):
            self.assertTrue(self.runtime._defer("main"))
        self.runtime.stop_event.set()
        self.assertTrue(self.runtime._defer("main"))

    def test_actual_library_ticket_position_and_end_hooks(self):
        fixture=self.root/"owned.mp4";fixture.write_bytes(b"\0\0\0\x18ftypisom"+b"0"*2048)
        store=OfflineStore(self.root/"offline-index.json",self.root)
        entry=store.download(str(fixture),"Vlastní video","movies")
        library=self.runtime._library("main")
        library.save_position(entry["id"],40,120);library.arm(entry["id"],True)
        self.player.path=entry["path"];self.player.video=True;self.player.playing=True
        self.player.offline_start_seq+=1
        self.runtime.tick()
        self.player.seekTime.assert_called_once_with(40)
        self.player.pos=45
        self.runtime.tick()
        self.player.pos=61;self.runtime.tick()
        self.player.video=False;self.player.playing=False;self.player.offline_end_seq+=1;self.player.offline_ended=False
        self.runtime.tick()
        self.assertEqual(library.position(entry["id"]),(61,120))
        library.arm(entry["id"],True)
        self.player.video=True;self.player.playing=True;self.player.offline_start_seq+=1;self.player.pos=61
        self.runtime.tick()
        self.player.seekTime.assert_called_once()
        self.player.pos=119;self.runtime.tick()
        self.player.video=False;self.player.playing=False;self.player.offline_end_seq+=1;self.player.offline_ended=True
        self.runtime.tick()
        self.assertEqual(library.position(entry["id"]),(0,0))

    def test_foreign_online_and_child_playback_do_not_seek(self):
        self.player.path="https://example.invalid/foreign.mp4";self.player.video=True;self.player.playing=True
        self.player.offline_start_seq+=1;self.runtime.tick()
        self.player.seekTime.assert_not_called()
        with patch.object(self.runtime,"_active",return_value=None):
            self.runtime.tick()
        self.player.seekTime.assert_not_called()

    def test_library_retry_recovers_transient_initialisation_failure(self):
        ready=Mock()
        self.runtime._library=Mock(side_effect=[RuntimeError("fixture"),ready])
        with patch("resources.lib.offline_service.time.monotonic",return_value=100):
            self.runtime.tick()
            self.assertIsNone(self.runtime.library)
            self.runtime.tick()
            self.assertEqual(self.runtime._library.call_count,1)
        with patch("resources.lib.offline_service.time.monotonic",return_value=106):
            self.runtime.tick()
            self.assertIs(self.runtime.library,ready)

    def setup_auto(self):
        self.fixture=self.root/"owned.mp4"
        self.fixture.write_bytes(b"\0\0\0\x18ftypisom"+b"0"*2048)
        self.store=self.runtime._store("main")
        self.store.download(str(self.fixture),"Test","movies")
        self.sources=["special://profile/HK-main/Filmy/","special://profile/HK-main/Serialy/"]
        self.scans=[]
        self.indexed=True
        snapshot={}
        def rpc(raw):
            req=json.loads(raw)
            if req["method"]=="Files.GetSources":
                return json.dumps({"result":{"sources":[{"file":s} for s in self.sources]}})
            if req["method"] in ("VideoLibrary.GetMovies","VideoLibrary.GetEpisodes"):
                movies=req["method"].endswith("Movies")
                key="movies" if movies else "episodes"
                paths=snapshot.get("Filmy" if movies else "Serialy", [])
                files=[dict(file=str(p)) for p in paths] if self.indexed and self.scans else []
                return json.dumps({"result":{key:files}})
            self.assertEqual(req["method"],"VideoLibrary.Scan")
            self.assertFalse(req["params"]["showdialogs"])
            self.scans.append(req["params"]["directory"])
            name=self.scans[-1].rstrip("/").split("/")[-1]
            snapshot[name]=list((self.root/"HK-main"/name).rglob("*.strm"))
            return '{"result":"OK"}'
        self.kodi.executeJSONRPC.side_effect=rpc
        self.kodi.getCondVisibility.return_value=False

    def sync(self):
        vfs=types.SimpleNamespace(translatePath=lambda p:p.replace("special://profile/",str(self.root)+"/"))
        with patch.dict(sys.modules,{"xbmcvfs":vfs}):
            self.runtime.auto_export.next_check=0
            self.runtime.auto_export.run(self.runtime,"main",self.store)

    def test_worker_exports_completed_queue(self):
        self.setup_auto()
        queue=OfflineQueue(self.root/"offline-queue.json",self.store)
        job=queue.enqueue(str(self.fixture),"Další film","movies")
        auto_export.toggle(self.root)
        vfs=types.SimpleNamespace(translatePath=lambda p:p.replace("special://profile/",str(self.root)+"/"))
        with patch.dict(sys.modules,{"xbmcvfs":vfs}):
            self.runtime.start()
            try:
                end=time.monotonic()+7
                while not self.scans and time.monotonic()<end:
                    time.sleep(0.08)
            finally:
                self.runtime.close()
        self.assertEqual(self.scans,self.sources[:1])
        self.assertTrue((self.root/"HK-main"/"Filmy"/(job["id"]+".strm")).exists())

    def test_cleaned_library(self):
        import os
        self.setup_auto()
        auto_export.toggle(self.root)
        with patch.object(auto_export.time,"monotonic",return_value=100):
            self.sync()
        with patch.object(auto_export.time,"monotonic",return_value=131):
            self.sync()
        self.assertTrue(list(self.root.glob("*.verified-v2.stamp")))
        self.indexed = False
        self.sync()
        self.assertEqual(len(self.scans), 1)
        for marker in self.root.glob("*.verified-v2.stamp"):
            os.utime(marker, (1, 1))
        self.sync()
        self.assertEqual(len(self.scans), 2)

    def test_accepted_scan_is_not_completion(self):
        self.setup_auto()
        self.indexed=False
        auto_export.toggle(self.root)
        (self.root/"auto-export-movies.stamp").write_bytes(b"old")
        with patch.object(auto_export.time,"monotonic",return_value=100):
            self.sync()
            self.sync()
            self.assertEqual(len(self.scans),1)
            self.assertFalse(list(self.root.glob("*.verified-v2.stamp")))
        with patch.object(auto_export.time,"monotonic",return_value=131):
            self.sync()
            self.assertEqual(len(self.scans),2)
        self.indexed=True
        with patch.object(auto_export.time,"monotonic",return_value=192):
            self.sync()
            self.assertTrue(list(self.root.glob("*.verified-v2.stamp")))
            self.assertEqual(len(self.scans),2)

    def test_interrupted_scan_survives_restart(self):
        self.setup_auto()
        self.indexed=False
        auto_export.toggle(self.root)
        self.sync()
        self.runtime.auto_export=auto_export.AutoExport()
        self.sync()
        self.assertEqual(len(self.scans),2)

    def test_partial_library_and_pagination(self):
        self.setup_auto()
        self.store.download(str(self.fixture),"Druhý film","movies")
        group=self.store.entries()
        paths=[dict(file="/local/"+r["id"]+".strm") for r in group]
        vfs=types.SimpleNamespace(translatePath=lambda p:p)
        with patch.dict(sys.modules,{"xbmcvfs":vfs}), patch.object(auto_export,"_rpc") as rpc:
            rpc.return_value={"movies":[paths[0],dict(file="/other/"+group[1]["id"]+".strm")]}
            self.assertFalse(auto_export._indexed(self.kodi,group,"/local/",lambda:True))
            rpc.side_effect=[{"movies":paths[:1],"limits":{"end":1,"total":2}},{"movies":paths[1:]}]
            self.assertTrue(auto_export._indexed(self.kodi,group,"/local/",lambda:True))

    def test_auto_opt_in_and_disable(self):
        self.setup_auto()
        self.sync()
        self.kodi.executeJSONRPC.assert_not_called()
        self.assertTrue(auto_export.toggle(self.root))
        self.sync()
        self.assertFalse(auto_export.toggle(self.root))
        self.store.download(str(self.fixture),"Test 2","movies")
        self.sync()
        self.assertEqual(self.scans,self.sources[:1])
        self.assertEqual(len(list(self.root.rglob("*.strm"))),1)

    def test_auto_idle_increment_and_restart(self):
        self.setup_auto()
        auto_export.toggle(self.root)
        self.sync()
        self.runtime.auto_export=auto_export.AutoExport()
        self.sync()
        self.assertEqual(self.scans,self.sources[:1])
        self.store.download(str(self.fixture),"Test 2","movies")
        self.sync()
        self.assertEqual(self.scans,self.sources[:1]*2)
        self.assertEqual(len(list(self.root.rglob("*.strm"))),2)

    def test_auto_no_foreign_scan(self):
        self.setup_auto()
        auto_export.toggle(self.root)
        self.sources=["special://profile/HK-other/Filmy/","/video/",""]
        self.sync()
        self.assertFalse(self.scans)
        self.assertFalse(list(self.root.rglob("*.strm")))

    def test_auto_respects_activity(self):
        self.setup_auto()
        auto_export.toggle(self.root)
        self.player.playing=True
        self.sync()
        self.player.playing=False
        with patch.object(self.runtime,"_active",return_value=None):
            self.sync()
        self.kodi.getCondVisibility.return_value=True
        self.sync()
        self.kodi.executeJSONRPC.assert_not_called()

    def test_auto_queues_two_sources(self):
        self.setup_auto()
        self.store.download(str(self.fixture),"Díl","series",series_title="Test",season=2,episode=3)
        auto_export.toggle(self.root)
        self.sync()
        self.assertEqual(self.scans,self.sources[:1])
        self.sync()
        self.assertEqual(self.scans,self.sources)
        self.assertTrue(list(self.root.rglob("S02E03*.strm")))

    def test_auto_retries_after_rpc_failure(self):
        self.setup_auto()
        auto_export.toggle(self.root)
        rpc=self.kodi.executeJSONRPC.side_effect
        self.kodi.executeJSONRPC.side_effect=lambda raw: '{"error":{}}' if 'VideoLibrary.Scan' in raw else rpc(raw)
        with self.assertRaises(auto_export.OfflineError):
            self.sync()
        self.kodi.executeJSONRPC.side_effect=rpc
        self.sync()
        self.assertEqual(self.scans,self.sources[:1])

    def test_bad_library_response_never_requests_scan(self):
        """Malformed responses do not trigger a scan or mark files indexed."""
        self.setup_auto()
        auto_export.toggle(self.root)
        rpc=self.kodi.executeJSONRPC.side_effect
        for broken in ("{", "null", '{"result":null}', '{"result":{"movies":[null]}}',
                       '{"result":{"limits":{"end":0,"total":2}}}'):
            self.kodi.executeJSONRPC.side_effect=lambda raw: broken if "VideoLibrary.GetMovies" in raw else rpc(raw)
            with self.assertRaises(auto_export.OfflineError):
                self.sync()
            self.assertFalse(self.scans)
            self.assertFalse(list(self.root.glob("*.verified-v2.stamp")))
        self.kodi.executeJSONRPC.side_effect=rpc
        self.sync()
        self.assertEqual(self.scans,self.sources[:1])

    def test_only_native_kodi_dependency(self):
        import xml.etree.ElementTree as ET
        root=ET.parse(ROOT/"addon.xml").getroot()
        self.assertEqual(root.get("version"),"0.5.2.25")
        self.assertEqual([x.get("addon") for x in root.findall("./requires/import")],["xbmc.python"])

    def test_service_run_defers_repository_refresh_during_transfer(self):
        import ast
        import types
        # Import before patch.dict restores sys.modules on older Python.
        from resources.lib import startup_update
        service=ast.parse((ROOT/"service.py").read_text())
        node=next(n for n in service.body if isinstance(n,ast.FunctionDef) and n.name=="run")
        player=Mock();player.isPlaying.return_value=False
        monitor=Mock();monitor.abortRequested.return_value=False;monitor.waitForAbort.return_value=True
        kodi=Mock(Monitor=lambda:monitor)
        news=types.ModuleType("news_service");news.run=lambda:None
        for busy in (True,False):
            runtime=Mock();runtime.is_busy.return_value=busy
            updater=Mock()
            ns={"Player":lambda:player,"xbmc":kodi,"PROFILE":str(self.root)}
            with patch.dict(sys.modules,{"news_service":news}),                  patch("resources.lib.offline_service.OfflineRuntime",return_value=runtime),                  patch.object(startup_update,"StartupUpdate",return_value=updater):
                exec(compile(ast.Module(body=[node],type_ignores=[]),"<fixture>","exec"),ns)
                ns["run"]()
            runtime.start.assert_called_once()
            runtime.tick.assert_called_once()
            runtime.close.assert_called_once()
            if busy: updater.tick.assert_not_called()
            else: updater.tick.assert_called_once()


if __name__=="__main__":unittest.main(verbosity=2)
