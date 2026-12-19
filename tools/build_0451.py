import sys, zipfile, re, xml.etree.ElementTree as ET
base, dest = sys.argv[1:3]
p = 'plugin.video.hlemistkino/'
with zipfile.ZipFile(base) as z:
    files = {i.filename:z.read(i) for i in z.infolist() if not i.is_dir()}
xml = files[p+'addon.xml'].decode().replace('version="0.4.5"', 'version="0.4.5.1"', 1)
xml = re.sub(r'<news>.*?</news>', '<news>0.4.5.1 – QR kód Ko-fi v nastavení doplňku.</news>', xml, flags=re.S)
files[p+'addon.xml'] = xml.encode()
path = p+'resources/settings.xml'
settings = files[path].decode()
addition = '''    <category id="support" label="Podpora vývoje">
      <group id="90" label="Ko-fi">
        <setting id="show_kofi_qr" type="action" label="Zobrazit QR kód Ko-fi">
          <level>0</level>
          <data>RunScript($CWD/support_qr.py)</data>
          <control type="button" format="action"><close>true</close></control>
        </setting>
      </group>
    </category>
'''
assert '</section>' in settings
settings = settings.replace('</section>', addition+'</section>')
ET.fromstring(settings)
files[path] = settings.encode()
files[p+'support_qr.py'] = '''# -*- coding: utf-8 -*-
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
'''.encode()
assert p+'resources/kofi.png' in files
with zipfile.ZipFile(dest, 'w', zipfile.ZIP_DEFLATED) as z:
    for name, data in files.items():
        z.writestr(name, data)
with zipfile.ZipFile(dest) as z:
    assert z.testzip() is None
