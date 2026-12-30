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
    next_calendar = 0
    while not monitor.abortRequested():
        if not cancelled():
            if time.monotonic() >= next_calendar:
                next_calendar = time.monotonic() + 86400
                try:
                    from resources.lib import event_calendar
                    event_calendar.refresh(catalogue._profile_root())
                except Exception:
                    xbmc.log("HK: OKTAGON calendar unavailable", xbmc.LOGWARNING)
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
