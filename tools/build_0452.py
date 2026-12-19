import sys, zipfile, re, struct, zlib
base, dest = sys.argv[1:3]
p = 'plugin.video.hlemistkino/'
with zipfile.ZipFile(base) as z:
    files = {i.filename:z.read(i) for i in z.infolist() if not i.is_dir()}
xml = files[p+'addon.xml'].decode().replace('version="0.4.5.1"', 'version="0.4.5.2"', 1)
xml = re.sub(r'<news>.*?</news>', '<news>0.4.5.2 – Žlutý tučný text pokračování bez rámečku v aktualizačním okně.</news>', xml, flags=re.S)
files[p+'addon.xml'] = xml.encode()
path = p+'resources/lib/update_dialog.py'
s = files[path].decode()
old = 'self.done = xbmcgui.ControlButton(158, 511, 350, 64, "Pokračovat do kina")'
new = '''texture = os.path.join(resources, "media", "transparent.png")
        self.done = xbmcgui.ControlButton(
            158, 511, 350, 64, "[B]Pokračovat do kina[/B]",
            focusTexture=texture, noFocusTexture=texture, font="font16",
            textColor="FFFFD54F", focusedColor="FFFFD54F", shadowColor="00000000")'''
assert old in s
files[path] = s.replace(old, new).encode()
def chunk(kind, data):
    return struct.pack('!I',len(data))+kind+data+struct.pack('!I',zlib.crc32(kind+data)&0xffffffff)
files[p+'resources/media/transparent.png'] = (b'\x89PNG\r\n\x1a\n'
    +chunk(b'IHDR',struct.pack('!2I5B',1,1,8,6,0,0,0))
    +chunk(b'IDAT',zlib.compress(b'\x00\x00\x00\x00\x00'))+chunk(b'IEND',b''))
with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
    for name,data in files.items(): z.writestr(name,data)
with zipfile.ZipFile(dest) as z: assert z.testzip() is None
