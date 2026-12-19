import os, sys, zipfile, re, io, pathlib, json
base, output = sys.argv[1:3]
prefix = 'plugin.video.hlemistkino/'
with zipfile.ZipFile(base) as src:
    files = {i.filename: src.read(i) for i in src.infolist() if not i.is_dir()}
xml = files[prefix+'addon.xml'].decode()
xml = xml.replace('version="0.4.4.52"', 'version="0.4.5"', 1)
xml = re.sub(r'<news>.*?</news>', '<news>0.4.5 – Volitelné pozastavení provozu pomocí veřejného nastavení údržby.</news>', xml, flags=re.S)
files[prefix+'addon.xml'] = xml.encode()
files[prefix+'resources/lib/version_lifetime.py'] = files[prefix+'resources/lib/version_lifetime.py'].replace(b'date(2026, 12, 19)', b'date(2026, 12, 19)')
files[prefix+'resources/lib/maintenance.py'] = b'''"""Public maintenance status. Network errors leave the add-on available."""
import json
import urllib.request

URL = "https://hlemistcz.github.io/Hlemist.kino/hlemist-status.json"

def is_paused():
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "Hlemist.kino/0.4.5", "Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=3) as response:
            data = json.loads(response.read(4096).decode("utf-8"))
        return isinstance(data, dict) and data.get("paused") is True
    except (OSError, ValueError, UnicodeError):
        return False
'''
p = prefix+'default.py'
s = files[p].decode()
needle = '    main()\n'
assert s.endswith(needle)
s = s[:-len(needle)] + '''    from resources.lib.maintenance import is_paused
    if is_paused():
        xbmcgui.Dialog().ok("Hlemist.kino", "Provoz doplňku je dočasně pozastaven. Zkuste to později.")
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
    else:
        main()
'''
files[p] = s.encode()
pathlib.Path(output).parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as out:
    for name, data in files.items():
        out.writestr(name, data)
with zipfile.ZipFile(output) as out:
    assert out.testzip() is None
