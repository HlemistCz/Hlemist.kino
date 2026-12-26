# -*- coding: utf-8 -*-
import os
import xbmcaddon
import xbmcgui
class SupportWindow(xbmcgui.WindowDialog):
    def __init__(self):
        super().__init__()
        self.addControl(xbmcgui.ControlImage(300, 45, 680, 630, os.path.join(xbmcaddon.Addon().getAddonInfo("path"), "resources", "media", "dialog_panel.png")))
        self.addControl(xbmcgui.ControlLabel(340, 70, 650, 50, "Podpořte vývoj Hlemist.kino"))
        path = os.path.join(xbmcaddon.Addon().getAddonInfo("path"), "resources", "kofi.png")
        self.addControl(xbmcgui.ControlImage(460, 145, 360, 360, path))
        self.addControl(xbmcgui.ControlLabel(340, 535, 650, 40, "ko-fi.com/hlemist  •  Podpora je dobrovolná"))
        self.done = xbmcgui.ControlButton(460, 595, 360, 55, "Zavřít")
        self.addControl(self.done)
        self.setFocus(self.done)
    def onAction(self, action):
        if action.getId() in (7, 9, 10, 13, 92):
            self.close()
window = SupportWindow()
window.doModal()
del window
