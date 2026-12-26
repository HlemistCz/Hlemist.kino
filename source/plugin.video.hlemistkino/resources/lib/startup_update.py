"""Ask Kodi to refresh enabled repositories once, without installing directly."""
import json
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
        try:
            if self.kodi.Player().isPlaying():
                return False
            # 0 = automatic, 1 = notify only, 2 = never (Kodi Omega).
            result = json.loads(self.kodi.executeJSONRPC(json.dumps({
                "jsonrpc": "2.0", "id": 1, "method": "Settings.GetSettingValue",
                "params": {"setting": "general.addonupdates"}
            })))
            mode = result.get("result", {}).get("value")
            self.done = True
            if type(mode) is not int or mode not in (0, 1):
                return False
            # Kodi handles origin, signature/checksum and per-addon policy.
            self.kodi.executebuiltin("UpdateAddonRepos")
            self.kodi.log("Hlemist.kino: native repository refresh requested", self.kodi.LOGINFO)
            return True
        except Exception as exc:
            self.done = True
            self.kodi.log("Hlemist.kino repository refresh: " + type(exc).__name__, self.kodi.LOGWARNING)
            return False
