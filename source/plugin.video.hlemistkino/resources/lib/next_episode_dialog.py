# -*- coding: utf-8 -*-
"""Compact next-episode prompt for Kodi, positioned bottom-right (1280x720 UI)."""
import xbmcgui
import xbmcaddon
import os

class NextEpisodeDialog(xbmcgui.WindowDialog):
    def __init__(self, episode_name, question="Přehrát další epizodu?", yes_label="Ano", no_label="Ne"):
        super().__init__()
        self.accepted = False
        self._closed = False
        # Kodi Python window coordinates use a 1280x720 reference canvas.
        x, y, w, h = 852, 532, 404, 162
        panel = os.path.join(xbmcaddon.Addon().getAddonInfo("path"), "resources", "media", "dialog_panel.png")
        self.addControl(xbmcgui.ControlImage(x, y, w, h, panel))
        self.addControl(xbmcgui.ControlLabel(x+14, y+8, w-28, 26, "HLEMIST.KINO", font="font13", textColor="FF42C9ED"))
        self.addControl(xbmcgui.ControlLabel(x+14, y+34, w-28, 23, question, font="font12", textColor="FFFFFFFF"))
        self.addControl(xbmcgui.ControlLabel(x+14, y+56, w-28, 22, str(episode_name or "Následující epizoda")[:52], font="font12", textColor="FFCCCCCC"))
        self.yes = xbmcgui.ControlButton(x+14, y+87, 176, 62, yes_label)
        self.no = xbmcgui.ControlButton(x+214, y+87, 176, 62, no_label)
        self.addControl(self.yes)
        self.addControl(self.no)
        self.yes_id = self.yes.getId()
        self.no_id = self.no.getId()
        self.yes.controlRight(self.no)
        self.no.controlLeft(self.yes)
        self.yes.controlLeft(self.no)
        self.no.controlRight(self.yes)
        self.setFocus(self.no)

    @property
    def closed(self):
        return self._closed

    def cancel(self):
        self._choose(False)

    def _choose(self, accepted):
        if self._closed:
            return
        self.accepted = bool(accepted)
        self._closed = True
        self.close()

    def onClick(self, control_id):
        if control_id == self.yes_id:
            self._choose(True)
        elif control_id == self.no_id:
            self._choose(False)

    def onControl(self, control):
        # Kodi can supply another Python wrapper for the same control.
        self.onClick(control.getId())

    def onAction(self, action):
        action_id = action.getId()
        if action_id == 7:  # Kodi SELECT; mouse/touch goes through the clicked control
            focused = self.getFocusId()
            if focused == self.yes_id:
                self._choose(True)
            elif focused == self.no_id:
                self._choose(False)
        elif action_id in (9, 10, 13, 92):
            self._choose(False)


def ask_next_episode(episode_name):
    dialog = NextEpisodeDialog(episode_name)
    try:
        dialog.doModal()
        return dialog.accepted
    finally:
        del dialog
