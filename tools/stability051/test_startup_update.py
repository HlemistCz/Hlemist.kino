import unittest
from startup_update import StartupUpdate

class Kodi:
    LOGWARNING = 2
    playing = False
    def __init__(self):
        self.calls = []
    def Player(self):
        return self
    def isPlaying(self):
        return self.playing
    def executebuiltin(self, command):
        self.calls.append(command)
    def log(self, *args):
        pass

class StartupTest(unittest.TestCase):
    def test_delay_playback_and_once(self):
        kodi = Kodi()
        now = [0]
        update = StartupUpdate(kodi, clock=lambda: now[0])
        self.assertFalse(update.tick())
        now[0] = 20
        kodi.playing = True
        self.assertFalse(update.tick())
        kodi.playing = False
        self.assertTrue(update.tick())
        self.assertFalse(update.tick())
        self.assertEqual(kodi.calls, ["UpdateAddonRepos"])

    def test_failure_does_not_repeat(self):
        kodi = Kodi()
        def fail(command):
            raise RuntimeError("offline")
        kodi.executebuiltin = fail
        update = StartupUpdate(kodi, delay=0)
        self.assertFalse(update.tick())
        self.assertTrue(update.done)
        self.assertFalse(update.tick())

if __name__ == "__main__":
    unittest.main()
