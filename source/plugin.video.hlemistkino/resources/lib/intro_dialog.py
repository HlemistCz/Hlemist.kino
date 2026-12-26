# -*- coding: utf-8 -*-
"""Small, non-blocking intro action above Kodi's playback controls."""
import os
import xbmc
import xbmcaddon
import xbmcgui


class IntroDialog(xbmcgui.WindowDialog):
    def __init__(self, label="Přeskočit intro  »"):
        super().__init__()
        self.accepted = False
        self._closed = False
        # 1280x720 Kodi Python coordinates; avoid the bottom seek bar.
        x, y, w, h = 947, 503, 309, 64
        panel = os.path.join(xbmcaddon.Addon("plugin.video.hlemistkino").getAddonInfo("path"),
                             "resources", "media", "dialog_panel.png")
        self.addControl(xbmcgui.ControlImage(x, y, w, h, panel))
        texture = os.path.join(os.path.dirname(panel), "transparent_button.png")
        self.skip = xbmcgui.ControlButton(x+5, y+5, w-10, h-10,
                                          label,
                                          focusTexture=texture, noFocusTexture=texture,
                                          textColor="FFFFD54A",
                                          focusedColor="FFFFD54A")
        self.addControl(self.skip)
        self.skip_id = self.skip.getId()
        self.setFocus(self.skip)

    @property
    def closed(self):
        return self._closed

    def _choose(self, accepted):
        if self._closed:
            return
        self.accepted = bool(accepted)
        self._closed = True
        self.close()

    def cancel(self):
        self._choose(False)

    def onClick(self, control_id):
        if control_id == self.skip_id:
            self._choose(True)

    def onControl(self, control):
        self.onClick(control.getId())

    def onAction(self, action):
        action_id = action.getId()
        if action_id == 7 and self.getFocusId() == self.skip_id:
            self._choose(True)
        elif action_id == 13:
            self._choose(False)
            xbmc.Player().stop()
        elif action_id in (9, 10, 92):
            # Back closes the offer; does not seek.
            self._choose(False)
        elif action_id == 12:
            xbmc.Player().pause()
