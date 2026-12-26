"""Optional Czech episode metadata. TMDb remains authoritative."""
import json
import os
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

BASE = 'https://api.serialzone.cz/xbmc/'
TTL = 7 * 86400

def _url(url):
    p = urllib.parse.urlsplit(url)
    if p.hostname != 'api.serialzone.cz' or not p.path.startswith('/xbmc/') or p.username or p.password or p.port:
        raise ValueError('Unexpected SerialZone URL')
    return urllib.parse.urlunsplit(('https', p.hostname, p.path, p.query, ''))

def _fetch(url):
    req = urllib.request.Request(_url(url), headers={'User-Agent': 'HlemistKino/0.4.4.52'})
    with urllib.request.urlopen(req, timeout=4) as response:
        _url(response.geturl())
        data = response.read(2000001)
    if len(data) > 2000000 or b'<!DOCTYPE' in data.upper():
        raise ValueError('Invalid XML')
    return ET.fromstring(data)

def _norm(s):
    return re.sub(r'[^\w]+', '', (s or '').casefold())

def _imdb(s):
    value = str(s or '').strip().lower()
    return value[2:] if value.startswith('tt') else value

def lookup(show, imdb, fetch=_fetch):
    imdb = _imdb(imdb)
    if not imdb.isdigit():
        return {}
    names = [show.get('name'), show.get('original_name')]
    year = str(show.get('first_air_date') or '')[:4]
    seen = set()
    for name in dict.fromkeys(n for n in names if n):
        root = fetch(BASE + '?co=' + urllib.parse.quote(name))
        for item in root.iter('tvshow'):
            if year and (item.findtext('years') or '')[:4] != year:
                continue
            url = item.findtext('url')
            if not url or url in seen:
                continue
            seen.add(url)
            if len(seen) > 4:
                return {}
            detail = fetch(url)
            # Match IMDb ID exactly, independent of XML field spelling.
            if not any(re.fullmatch(r'tt\d+', (e.text or '').strip()) and _imdb(e.text) == imdb for e in detail.iter()):
                continue
            episodes_url = next(((e.text or '').strip() for e in detail.iter() if '/epizody/' in (e.text or '') and (e.text or '').strip().endswith('/epizody/')), '')
            if not episodes_url:
                return {}
            result = {}
            for e in fetch(episodes_url).iter():
                fields = [(c.text or '').strip() for c in e]
                # SerialZone episode records contain season, episode, Czech and original titles, URL.
                if len(fields) == 5 and fields[0].isdigit() and fields[1].isdigit() and fields[2] and '/epizody/' in fields[4]:
                    key = '%d:%d' % (int(fields[0]), int(fields[1]))
                    if key in result and result[key] != fields[2]:
                        return {}
                    result[key] = fields[2]
            return result
    return {}

def episode_titles(show, imdb, profile, fetch=_fetch):
    imdb = _imdb(imdb)
    if not imdb.isdigit():
        return {}
    path = os.path.join(profile, 'serialzone_' + imdb + '.json')
    try:
        with open(path, encoding='utf-8') as f:
            cached = json.load(f)
        if time.time() - cached['time'] < TTL and isinstance(cached['titles'], dict):
            return cached['titles']
    except Exception:
        pass
    try:
        titles = lookup(show, imdb, fetch)
        if titles:
            os.makedirs(profile, exist_ok=True)
            with open(path, 'w', encoding='utf-8') as f:
                json.dump({'time': time.time(), 'titles': titles}, f, ensure_ascii=False)
        return titles
    except Exception:
        return {}
