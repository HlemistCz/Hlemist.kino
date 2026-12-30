"""Repeat only on natural completion, without changing Kodi playlist settings."""
import sys
import time
import xbmc
import xbmcaddon
import xbmcvfs
import xbmcgui
from resources.lib import profiles
from resources.lib.ambient import SCENES, TIMES


class ScenePlayer(xbmc.Player):
    finished = cancelled = False

    def onPlayBackEnded(self):
        self.finished = True

    def onPlayBackStopped(self):
        self.cancelled = True

    def onPlayBackError(self):
        self.cancelled = True


def run(key, minutes, viewer, mode="online"):
    if key not in SCENES or minutes not in TIMES:
        return
    root = xbmcvfs.translatePath(xbmcaddon.Addon("plugin.video.hlemistkino").getAddonInfo("profile"))
    def active():
        try:
            state = profiles.load(root)
            return state["active"] == viewer and not profiles.is_child(state, viewer)
        except (OSError,ValueError):
            return False
    name, path, _ = SCENES[key]
    if mode == "local":
        from resources.lib.ambient import saved_scene
        path = saved_scene(root,viewer,key)
        if not path:
            xbmcgui.Dialog().notification("Relax","Stažená scéna není dostupná.")
            return
    monitor = xbmc.Monitor()
    player = ScenePlayer()
    until = time.monotonic()+60*int(minutes) if minutes!="0" else float("inf")
    while active() and not monitor.abortRequested() and time.monotonic()<until:
        if player.isPlaying() or player.cancelled:
            return
        player.finished = False
        player.play(path, xbmcgui.ListItem(label=name,path=path))
        started = False
        limit = time.monotonic()+25
        while not monitor.waitForAbort(0.5):
            if player.cancelled:
                return
            if player.finished:
                if not started:
                    return
                break
            if player.isPlaying():
                try:
                    if player.getPlayingFile() != path:
                        return
                except RuntimeError:
                    return
                started = True
                if time.monotonic()>=until or not active():
                    if player.isPlaying() and player.getPlayingFile()==path:
                        player.stop()
                    return
            elif not started and time.monotonic()>limit:
                xbmcgui.Dialog().notification("Relax","Video se nepodařilo spustit.")
                return
            elif started:
                if monitor.waitForAbort(0.5) or not player.finished:
                    return
                break
        else:
            return


if __name__ == "__main__" and len(sys.argv) in (4,5):
    run(*sys.argv[1:])
