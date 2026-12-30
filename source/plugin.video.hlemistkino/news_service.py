"""Low-frequency background catalogue updates, independent of playback tracking."""
import xbmc
import xbmcaddon
import time


def run():
    import default as catalogue
    monitor = xbmc.Monitor()
    player = xbmc.Player()
    def cancelled():
        return monitor.abortRequested() or player.isPlaying() or xbmcaddon.Addon().getSetting("background_news") != "true"
    if monitor.waitForAbort(60):
        return
    while not monitor.abortRequested():
        if not cancelled():
            for section in ("movies", "series"):
                if cancelled():
                    break
                try:
                    if catalogue.language_scan_due(section):
                        catalogue.scan_language_news(section, background=True, cancelled=cancelled)
                    if not cancelled():
                        catalogue.recheck_news(section, cancelled)
                except Exception:
                    xbmc.log("Hlemist.kino: background news update failed", xbmc.LOGWARNING)
        if monitor.waitForAbort(30 if cancelled() else 900):
            break

if __name__ == "__main__":
    run()
