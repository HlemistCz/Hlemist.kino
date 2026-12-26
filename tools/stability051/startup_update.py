"""Request a native Kodi repository refresh once per service session."""
import time

class StartupUpdate:
    def __init__(self, kodi, delay=20, clock=time.monotonic):
        self.kodi = kodi
        self.clock = clock
        self.ready = clock() + delay
        self.done = False

    def tick(self):
        if self.done or self.clock() < self.ready:
            return False
        if self.kodi.Player().isPlaying():
            return False
        self.done = True
        try:
            self.kodi.executebuiltin("UpdateAddonRepos")
            return True
        except Exception as exc:
            self.kodi.log("Hlemist.kino repository refresh: " + type(exc).__name__, self.kodi.LOGWARNING)
            return False
