"""Public Titulky.com search and manual subtitle import."""
import re
import html
import urllib.parse
import urllib.request
import os
import hashlib
from resources.lib.subtitles import normalize_srt, SubtitleError, MAX_BYTES, ADDON, xbmcvfs

BASE = "https://www.titulky.com/"

def parse_results(page):
    rows = []
    seen = set()
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>', page, re.S | re.I):
        match = re.search(r'href="([^"/?]+-(\d+)\.htm)"', tr)
        lang = re.search(r'<img[^>]+alt="(CZ|SK)"', tr, re.I)
        if not match or not lang or match[2] in seen:
            continue
        seen.add(match[2])
        cells = re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S | re.I)
        title = html.unescape(re.sub(r'<[^>]+>', ' ', cells[0])).strip() if cells else match[1]
        rows.append((lang[1].upper(), title, BASE + match[1]))
    return rows

def search(title):
    req = urllib.request.Request(BASE + '?' + urllib.parse.urlencode({'Fulltext': title}), headers={'User-Agent':'HlemistKino/0.4.4.52'})
    with urllib.request.urlopen(req, timeout=8) as response:
        raw = response.read(2*1024*1024+1)
    if len(raw)>2*1024*1024:
        raise SubtitleError('Příliš velká odpověď Titulky.com')
    try:
        page = raw.decode('utf-8-sig')
    except UnicodeError:
        page = raw.decode('cp1250', errors='replace')
    return parse_results(page)

def import_srt(path):
    with xbmcvfs.File(path) as stream:
        raw = bytes(stream.readBytes(MAX_BYTES+1))
    if len(raw)>MAX_BYTES:
        raise SubtitleError('Příliš velký soubor titulků')
    data = normalize_srt(raw)
    folder = xbmcvfs.translatePath(ADDON.getAddonInfo('profile'))
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, 'manual_'+hashlib.sha256(data).hexdigest()[:20]+'.srt')
    with open(target,'wb') as stream:
        stream.write(data)
    return target
