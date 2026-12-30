"""One explicit refresh, separate from Kodi navigation and news updates."""
import sys
import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs
from resources.lib import kodi_index


def run(viewer, kind):
    root = xbmcvfs.translatePath(xbmcaddon.Addon("plugin.video.hlemistkino").getAddonInfo("profile"))
    monitor, player = xbmc.Monitor(), xbmc.Player()
    progress = None
    def stop():
        return monitor.abortRequested() or player.isPlaying()
    try:
        index = kodi_index.index_for(root, viewer, kind)
        if not xbmcgui.Dialog().yesno("A–Z · knihovna Kodi",
                "Načíst do tohoto profilu metadata celé dostupné knihovny Kodi? Knihovna Kodi může být společná více uživatelům."):
            return
        import os
        pause = index.path + ".pause"
        progress = xbmcgui.DialogProgressBG()
        progress.create("A–Z", "Načítám knihovnu Kodi")
        source_total = 0
        def update(n, total):
            nonlocal source_total
            source_total = total
            progress.update(int(95*n/total), "A–Z", "%d / %d" % (n, total))
        if os.path.exists(pause):
            os.remove(pause)
        count = kodi_index.refresh(root, viewer, kind, xbmc.executeJSONRPC,
                                   lambda: stop() or os.path.exists(pause), update)
        message = "Načteno %d, přeskočeno %d. Znovu otevřete A–Z." % (count, source_total - count)
    except kodi_index.CatalogIndexError as exc:
        message = str(exc)
    except Exception as exc:
        xbmc.log("HK A–Z import: " + type(exc).__name__, xbmc.LOGWARNING)
        message = "Obnova selhala. Zkontrolujte knihovnu Kodi a místo na disku."
    finally:
        if progress is not None:
            progress.close()
    if not monitor.abortRequested() and kodi_index.active(root, viewer):
        xbmcgui.Dialog().notification("A–Z", message)


if __name__ == "__main__" and len(sys.argv) == 3:
    run(*sys.argv[1:])
