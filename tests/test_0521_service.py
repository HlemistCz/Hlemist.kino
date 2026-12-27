"""Integration checks of the service worker and local playback adapter, no Kodi."""
from pathlib import Path
import tempfile
import threading
import time
import sys
import types
import unittest
from unittest.mock import Mock,patch

ROOT=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
from resources.lib.offline_service import OfflineRuntime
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

    def test_only_native_kodi_dependency(self):
        import xml.etree.ElementTree as ET
        root=ET.parse(ROOT/"addon.xml").getroot()
        self.assertEqual(root.get("version"),"0.5.2.9")
        self.assertEqual([x.get("addon") for x in root.findall("./requires/import")],["xbmc.python"])

    def test_service_run_defers_repository_refresh_during_transfer(self):
        import ast
        import types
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
            with patch.dict(sys.modules,{"news_service":news}),                  patch("resources.lib.offline_service.OfflineRuntime",return_value=runtime),                  patch("resources.lib.startup_update.StartupUpdate",return_value=updater):
                exec(compile(ast.Module(body=[node],type_ignores=[]),"<fixture>","exec"),ns)
                ns["run"]()
            runtime.start.assert_called_once()
            runtime.tick.assert_called_once()
            runtime.close.assert_called_once()
            if busy: updater.tick.assert_not_called()
            else: updater.tick.assert_called_once()


if __name__=="__main__":unittest.main(verbosity=2)
