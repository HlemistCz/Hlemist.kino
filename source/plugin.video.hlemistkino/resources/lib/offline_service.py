"""Nonblocking Kodi service adapter, isolated from the existing provider player."""
import os
import threading
import time
from . import profiles
from .auto_export import AutoExport
from .offline_store import OfflineStore
from .offline_queue import OfflineQueue
from .offline_library import OfflineLibrary, OfflineTracker


class OfflineRuntime:
    """One bounded worker and one foreground tick for local playback progress."""

    def __init__(self, root, player, monitor, kodi):
        self.root, self.player, self.monitor, self.kodi = root, player, monitor, kodi
        self.stop_event = threading.Event()
        self.busy_event = threading.Event()
        self.auto_export = AutoExport()
        self.thread = None
        self.tracker = None
        self.viewer = None
        self.library = None
        self.library_retry_at = 0.0
        self.last_path = ""
        self.last_start = getattr(player, "offline_start_seq", 0)
        self.last_end = getattr(player, "offline_end_seq", 0)
        self.claim_until = 0.0
        self.last_video = 0.0
        self.last_error = 0.0

    def _active(self):
        try:
            state = profiles.load(self.root)
            viewer = state["active"]
            if profiles.is_child(state,viewer):
                return None
            return viewer
        except (OSError,ValueError,KeyError):
            return None

    def _paths(self,viewer):
        return profiles.directory(self.root,viewer)

    def _store(self,viewer):
        directory=self._paths(viewer)
        return OfflineStore(os.path.join(directory,"offline-index.json"),self.root)

    def _queue(self,viewer):
        store=self._store(viewer)
        return OfflineQueue(os.path.join(os.path.dirname(store.manifest_path),"offline-queue.json"),store)

    def _library(self,viewer):
        store=self._store(viewer)
        return OfflineLibrary(os.path.join(os.path.dirname(store.manifest_path),"offline-library.json"),store,profile_id=viewer)

    def _aborting(self):
        return self.stop_event.is_set() or self.monitor.abortRequested()

    def _defer(self,viewer):
        # Never contend with local or online playback for storage/network.
        try:
            return self._aborting() or self._active()!=viewer or self.player.isPlaying()
        except Exception:
            return True

    def _worker(self):
        while not self._aborting():
            try:
                viewer=self._active()
                if not viewer or self._defer(viewer):
                    self.stop_event.wait(1.0)
                    continue
                queue=self._queue(viewer)
                self.busy_event.set()
                processed=queue.work_once(should_pause=lambda:self._defer(viewer))
                if not processed and not self._defer(viewer):
                    self.auto_export.run(self, viewer, queue.store)
                self.busy_event.clear()
                self.stop_event.wait(0.5 if processed else 2.0)
            except Exception as exc:
                self.busy_event.clear()
                now=time.monotonic()
                if now-self.last_error>30 or self.last_error==0:
                    self.kodi.log("Hlemist.kino offline worker: "+type(exc).__name__,self.kodi.LOGWARNING)
                    self.last_error=now
                self.stop_event.wait(5.0)
        self.busy_event.clear()

    def start(self):
        if self.thread is None:
            self.thread=threading.Thread(target=self._worker,name="HlemistOfflineDownloads",daemon=True)
            self.thread.start()

    def is_busy(self):
        return self.busy_event.is_set()

    def _finish(self,viewer,ended=False):
        if self.tracker is not None:
            try:
                self.tracker.finish(viewer,ended=ended)
            finally:
                self.tracker=None

    def tick(self):
        viewer=self._active()
        if viewer!=self.viewer:
            if self.tracker is not None:
                self.tracker.abandon()
                self.tracker=None
            self.viewer=viewer
            self.library=None
            self.library_retry_at=0.0
            self.last_path=""
            self.claim_until=0.0
            self.last_video=0.0
        now=time.monotonic()
        if viewer and self.library is None and now>=self.library_retry_at:
            try:
                self.library=self._library(viewer)
            except Exception as exc:
                self.library_retry_at=now+5.0
                self.kodi.log("Hlemist.kino offline library retry: "+type(exc).__name__,self.kodi.LOGWARNING)
        end_seq=getattr(self.player,"offline_end_seq",0)
        if end_seq!=self.last_end:
            self.last_end=end_seq
            self._finish(viewer,ended=bool(getattr(self.player,"offline_ended",False)))
            self.last_path=""
            self.claim_until=0.0
        start_seq=getattr(self.player,"offline_start_seq",0)
        if start_seq!=self.last_start:
            self.last_start=start_seq
            self._finish(viewer)
            self.last_path=""
            self.claim_until=now+12.0
        if not viewer or self.library is None:
            return
        try:
            playing=bool(self.player.isPlayingVideo())
            if not playing:
                # A stop event normally supplies ended/stopped exactly. Allow
                # a short interval for it before conservatively saving position.
                if self.tracker is not None and self.last_video and now-self.last_video>3:
                    self._finish(viewer)
                self.last_path=""
                return
            path=self.player.getPlayingFile()
            pos,total=float(self.player.getTime()),float(self.player.getTotalTime())
        except (RuntimeError,ValueError,TypeError):
            return
        if not path or total<=0:
            return
        self.last_video=now
        if path!=self.last_path:
            self._finish(viewer)
            self.last_path=path
            self.claim_until=now+12.0
        if self.tracker is None and now<=self.claim_until:
            # Ticket is bound to the exact local file and current profile.
            ticket=self.library.claim_play(path,viewer)
            if ticket is not None:
                self.tracker=OfflineTracker(self.library,ticket)
                self.claim_until=0.0
        if self.tracker is not None:
            offset=self.tracker.sample(path,viewer,pos,total,playing=True)
            if not self.tracker.active:
                self.tracker=None
            if offset is not None and self._active()==viewer:
                try:
                    self.player.seekTime(offset)
                except RuntimeError:
                    pass

    def close(self):
        self.stop_event.set()
        try:
            self._finish(self._active())
        finally:
            if self.thread is not None:
                # Reads are bounded by the queue's timeout. On forcible Kodi
                # shutdown the durable journal is recovered on next startup.
                self.thread.join(timeout=3)
