# -*- coding: utf-8 -*-
"""One dismissible update receipt on the first foreground visit to HK."""
import os
import xbmc
import xbmcgui
from . import lifecycle
from .version_lifetime import EXPIRY_DATE, VALID_DAYS, remaining_days

SUPPORT_URL = "https://ko-fi.com/hlemist"
COMMUNITY_URL = "https://hlemist.cz"
COMMUNITY_TEXT = "Více informací na Discordu: hlemist.cz"


def validity_text(today=None):
    until = EXPIRY_DATE.strftime("%d. %m. %Y")
    if remaining_days(today) == 0:
        return "Platnost skončila %s. Zkontroluj aktualizace." % until
    return "Platnost %d dní od vydání, do %s." % (VALID_DAYS, until)


class UpdateDialog(xbmcgui.WindowDialog):
    def __init__(self, version, root):
        super().__init__()
        self.dismissed = False
        resources = os.path.join(root, "resources")
        # Kodi's default 1280 x 720 canvas. Preserve the white QR quiet zone.
        self.addControl(xbmcgui.ControlImage(112, 104, 1056, 512,
                                           os.path.join(resources, "media", "dialog_panel.png")))
        self.addControl(xbmcgui.ControlImage(158, 143, 84, 84, os.path.join(root, "icon.png")))
        def line(x, y, width, height, text, font="font13", color="FFFFFFFF"):
            self.addControl(xbmcgui.ControlLabel(x, y, width, height, text,
                                                 font=font, textColor=color))
        line(263, 156, 480, 40, "Hlemist.kino   /   " + version, "font16", "FF54D4FF")
        line(158, 246, 594, 48, "Aktualizace proběhla úspěšně", "font16")
        line(158, 299, 600, 42, validity_text(), "font13", "FFBFE8F8")
        line(158, 342, 610, 34, COMMUNITY_TEXT, "font13", "FF54D4FF")
        line(158, 382, 594, 32, "Líbí se ti Hlemist.kino?", "font13", "FFFFC26B")
        line(158, 417, 594, 32, "Přes QR kód můžeš podpořit vývoj na Ko-fi.")
        line(158, 452, 594, 32, "Příspěvek je dobrovolný. Děkuju!", "font13", "FFCDDDE6")
        self.addControl(xbmcgui.ControlImage(786, 165, 330, 330, os.path.join(resources, "kofi.png")))
        line(786, 514, 330, 42, "ko-fi.com/hlemist", "font13", "FF54D4FF")
        self.done = xbmcgui.ControlButton(
            158, 511, 350, 64, "[B]Pokračovat do kina[/B]",
            focusTexture=os.path.join(resources, "media", "transparent_button.png"),
            noFocusTexture=os.path.join(resources, "media", "transparent_button.png"),
            font="font16", textColor="FFFFD700", focusedColor="FFFFD700")
        self.addControl(self.done)
        self.setFocus(self.done)

    def dismiss(self):
        if not self.dismissed:
            self.dismissed = True
            self.close()

    def onControl(self, control):
        self.onClick(control.getId())

    def onClick(self, control_id):
        if control_id == self.done.getId():
            self.dismiss()

    def onAction(self, action):
        if action.getId() in (7, 9, 10, 13, 92):
            self.dismiss()


def show_pending(profile, version, root):
    if not lifecycle.notice_pending(profile, version):
        return
    if not xbmc.getCondVisibility("Window.IsActive(videos)") or xbmc.Player().isPlayingVideo():
        return
    try:
        if not os.path.isfile(os.path.join(root, "resources", "kofi.png")):
            raise OSError("QR missing")
        dialog = UpdateDialog(version, root)
        dialog.doModal()
    except Exception:
        xbmc.log("Hlemist.kino: using text update notice", xbmc.LOGWARNING)
        xbmcgui.Dialog().ok("Hlemist.kino " + version,
                            "Aktualizace proběhla úspěšně.\n" + validity_text() +
                            "\nVíce informací na Discordu: " + COMMUNITY_URL +
                            "\nVývoj můžeš dobrovolně podpořit na " + SUPPORT_URL)
    lifecycle.acknowledge_notice(profile, version)
